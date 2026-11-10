from dataclasses import asdict, dataclass, replace
import json
from pathlib import Path
import time

import numpy as np

from framework.contracts import RestorationResult, validate_image
from .docres import run_docres
from .estimation import estimate_gaussian_blur, estimate_motion_blur
from .psf import gaussian_psf, motion_psf, validate_psf
from .solvers import solve


@dataclass(frozen=True)
class DeblurConfig:
    method: str = "adaptive_rl"
    psf_kind: str = "gaussian"
    sigma: float | None = None
    motion_length: float = 7.0
    motion_angle: float = 0.0
    auto_motion: bool = False
    motion_threshold: float = 0.3
    sigma_scale: float = 1.0
    sigma_offset: float = 0.0
    tile_size: int | None = None
    tile_overlap: int = 64
    iterations: int = 30
    balance: float = 0.01
    tv_weight: float = 0.005
    tolerance: float = 0.001
    patience: int = 3
    min_iterations: int = 5
    iteration_table: str | None = None
    docres_repo: str | None = None
    docres_python: str | None = None
    docres_weights: str | None = None
    docres_timeout: float = 300.0

    def __post_init__(self):
        if self.method not in {"rl", "wiener", "adaptive_rl", "rl_tv", "docres"}:
            raise ValueError(f"Unknown method: {self.method}")
        if self.psf_kind not in {"gaussian", "motion", "auto"}:
            raise ValueError("psf_kind must be gaussian, motion or auto")
        if self.psf_kind == 'auto' and self.method != 'adaptive_rl':
            raise ValueError("auto PSF selection is available for adaptive_rl")
        if not np.isfinite(self.motion_threshold) or not 0 <= self.motion_threshold <= 1:
            raise ValueError("motion_threshold must be in [0,1]")
        if not np.isfinite(self.sigma_scale) or self.sigma_scale <= 0 or not np.isfinite(self.sigma_offset):
            raise ValueError("sigma calibration must be finite with positive scale")
        if self.tile_size is not None:
            if not isinstance(self.tile_size, int) or self.tile_size < 64:
                raise ValueError("tile_size must be an integer >=64")
            if not isinstance(self.tile_overlap, int) or not 0 <= self.tile_overlap < self.tile_size/2:
                raise ValueError("tile_overlap must be an integer in [0,tile_size/2)")
        for name in ("iterations", "patience", "min_iterations"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        if self.min_iterations > self.iterations:
            raise ValueError("min_iterations cannot exceed iterations")
        for name in ("balance", "docres_timeout", "motion_length"):
            value = getattr(self, name)
            if not np.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be positive and finite")
        if self.motion_length < 1 or not np.isfinite(self.motion_angle):
            raise ValueError("motion_length must be >=1 and motion_angle finite")
        if self.sigma is not None and (not np.isfinite(self.sigma) or self.sigma <= 0):
            raise ValueError("sigma must be positive and finite")
        if not np.isfinite(self.tv_weight) or not 0 <= self.tv_weight <= 0.1:
            raise ValueError("tv_weight must be in [0, 0.1]")
        if not np.isfinite(self.tolerance) or not 0 <= self.tolerance < 1:
            raise ValueError("tolerance must be in [0, 1)")


class DeblurModule:
    def __init__(self, config: DeblurConfig | None = None, *, psf: np.ndarray | None = None):
        self.config = config or DeblurConfig()
        self.psf = None if psf is None else validate_psf(psf).copy()
        if self.config.method == "docres" and psf is not None:
            raise ValueError("DocRes does not accept a classical PSF")

    def run(self, image: np.ndarray) -> RestorationResult:
        start = time.perf_counter()
        image = validate_image(image)
        config = self.config
        if config.tile_size is not None:
            return self._run_tiled(image, start)
        diagnostics = {"config": asdict(config), "warnings": []}
        if config.method == "docres":
            out, metadata = run_docres(image, repo=config.docres_repo, python=config.docres_python,
                                      weights=config.docres_weights, timeout=config.docres_timeout)
            diagnostics.update(metadata)
        else:
            analysis = estimate_gaussian_blur(image)
            diagnostics["analysis"] = analysis
            kind = config.psf_kind
            motion = None
            if kind == 'auto' or (kind == 'motion' and config.auto_motion):
                motion = estimate_motion_blur(image)
                diagnostics['motion_analysis'] = motion
                if kind == 'auto':
                    kind = 'motion' if motion['spectral_score'] >= config.motion_threshold else 'gaussian'
            diagnostics['selected_psf_kind'] = kind
            sigma = None
            if self.psf is not None:
                psf = self.psf
                source = "provided_kernel"
            elif kind == "motion":
                length = motion['length'] if motion else config.motion_length
                angle = motion['angle'] if motion else config.motion_angle
                psf = motion_psf(length, angle)
                source = "spectral_motion_estimate" if motion else "manual_motion_parameters"
                diagnostics.update(motion_length=length,motion_angle=angle)
            else:
                sigma = config.sigma
                if sigma is None:
                    if config.method != "adaptive_rl":
                        raise ValueError("Fixed classical methods require sigma, motion parameters or an explicit PSF")
                    sigma = float(np.clip(analysis["sigma"]*config.sigma_scale+config.sigma_offset,.35,4.0))
                    source = "gaussian_edge_heuristic_with_configured_calibration"
                    diagnostics["warnings"].extend(analysis["warnings"])
                else:
                    source = "manual_gaussian_parameters"
                psf = gaussian_psf(sigma)
            iterations = config.iterations
            if config.method == "adaptive_rl" and config.iteration_table and kind == 'gaussian':
                if self.psf is not None:
                    raise ValueError("Gaussian iteration tables require a scalar Gaussian sigma, not an arbitrary PSF")
                iterations = _lookup_iterations(config.iteration_table, sigma, config)
                if iterations < config.min_iterations:
                    raise ValueError("Iteration table entry is smaller than min_iterations")
            elif config.method == "adaptive_rl":
                diagnostics["warnings"].append("No tuned iteration table: using configured iteration cap and residual stopping")
            tv = config.tv_weight if config.method in {"adaptive_rl", "rl_tv"} else 0.0
            result = solve(image, psf, method=config.method, iterations=iterations,
                           balance=config.balance, tv_weight=tv,
                           tolerance=config.tolerance if config.method == "adaptive_rl" else 0,
                           patience=config.patience if config.method == "adaptive_rl" else iterations + 1,
                           min_iterations=config.min_iterations)
            out = result.image
            diagnostics.update(psf_source=source, sigma=sigma, psf=psf.tolist(), iterations_run=result.iterations,
                               iteration_cap=iterations, selected_iteration=result.selected_iteration,
                               residual_mse=result.residuals, stop_reason=result.stop_reason, tv_weight_used=tv,
                               boundary="reflect-pad, FFT on padded canvas, crop", clipping="final [0,1]")
        return RestorationResult(validate_image(out), "deblurring", config.method,
                                 (time.perf_counter() - start) * 1000, diagnostics)

    def _run_tiled(self, image: np.ndarray, start: float) -> RestorationResult:
        config=self.config
        def starts(length):
            if length <= config.tile_size:
                return [0]
            positions=list(range(0,length-config.tile_size+1,config.tile_size-config.tile_overlap))
            if positions[-1] != length-config.tile_size:
                positions.append(length-config.tile_size)
            return positions
        output=np.zeros_like(image,dtype=np.float64)
        weights=np.zeros(image.shape[:2],dtype=np.float64)
        module=DeblurModule(replace(config,tile_size=None),psf=self.psf)
        tiles=[]
        for y in starts(image.shape[0]):
            for x in starts(image.shape[1]):
                patch=image[y:y+config.tile_size,x:x+config.tile_size]
                result=module.run(patch)
                window=np.maximum(np.outer(np.hanning(patch.shape[0]),np.hanning(patch.shape[1])),.05)
                output[y:y+patch.shape[0],x:x+patch.shape[1]] += result.image*(window if image.ndim==2 else window[...,None])
                weights[y:y+patch.shape[0],x:x+patch.shape[1]] += window
                tiles.append({'x':x,'y':y,'diagnostics':result.diagnostics})
        restored=output/(weights if image.ndim==2 else weights[...,None])
        return RestorationResult(validate_image(np.clip(restored,0,1)), 'deblurring',config.method,
                                 (time.perf_counter()-start)*1000,
                                 {'config':asdict(config),'strategy':'overlap-weighted independent PSF tiles',
                                  'tile_size':config.tile_size,'tile_overlap':config.tile_overlap,'tiles':tiles})


def _lookup_iterations(path: str, sigma: float, config: DeblurConfig) -> int:
    table = json.loads(Path(path).read_text(encoding="utf-8"))
    if table.get("split") != "tuning" or table.get("psf_kind") != "gaussian":
        raise ValueError("Iteration table must be explicitly marked split=tuning, psf_kind=gaussian")
    calibration_config = table.get("config", {})
    for name in ("tv_weight", "tolerance", "patience", "min_iterations"):
        if name in calibration_config and calibration_config[name] != getattr(config, name):
            raise ValueError(f"Iteration table was tuned with different {name}; use matching settings or recalibrate")
    bins = table.get("bins", [])
    if not bins:
        raise ValueError("Iteration table has no bins")
    last = -np.inf
    for item in bins:
        bound, count = item["sigma_max"], item["iterations"]
        if not np.isfinite(bound) or bound <= last or isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise ValueError("Invalid iteration table: bounds must increase and iterations be positive integers")
        last = bound
    for item in bins:
        if sigma <= item["sigma_max"]:
            return item["iterations"]
    return bins[-1]["iterations"]


def restore(image: np.ndarray, config: DeblurConfig | None = None, *, psf: np.ndarray | None = None) -> np.ndarray:
    """Convenience image -> image interface. Use DeblurModule.run for diagnostics."""
    return DeblurModule(config, psf=psf).run(image).image
