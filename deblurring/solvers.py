from dataclasses import dataclass

import numpy as np
from scipy.signal import fftconvolve
from skimage.restoration import richardson_lucy, wiener

from .psf import validate_psf


@dataclass
class SolverResult:
    image: np.ndarray
    iterations: int
    residuals: list[float]
    stop_reason: str
    selected_iteration: int


def _tv_divergence(image: np.ndarray) -> np.ndarray:
    """div(grad(f)/sqrt(|grad(f)|²+eps²)), Neumann image boundary."""
    dy = np.zeros_like(image)
    dx = np.zeros_like(image)
    dy[:-1] = np.diff(image, axis=0)
    dx[:, :-1] = np.diff(image, axis=1)
    norm = np.sqrt(dx*dx + dy*dy + 1e-6)
    py, px = dy/norm, dx/norm
    div = py + px
    div[1:] -= py[:-1]
    div[:, 1:] -= px[:, :-1]
    return div


def solve(image: np.ndarray, psf: np.ndarray, *, method: str, iterations: int,
          balance: float, tv_weight: float, tolerance: float, patience: int,
          min_iterations: int) -> SolverResult:
    """All variants use identical reflected padding and final [0,1] clipping.

    FFT routines use zero extension outside the padded canvas. Padding mitigates,
    but does not constitute an exact reflective-adjoint boundary model.
    """
    psf = validate_psf(psf)
    margin = max(16, max(psf.shape) * 2)
    channels = image[..., None] if image.ndim == 2 else image
    work = np.pad(channels.astype(np.float64), ((margin, margin), (margin, margin), (0, 0)), mode="reflect")
    crop = (slice(margin, -margin), slice(margin, -margin))
    residuals = []
    used = selected = 0
    reason = "fixed_iterations"
    if method in ("rl", "wiener"):
        restored = []
        for c in range(work.shape[2]):
            if method == "rl":
                out = richardson_lucy(work[..., c], psf, num_iter=iterations, clip=False)
            else:
                out = wiener(work[..., c], psf, balance=balance, clip=False)
            restored.append(out)
        estimate = np.stack(restored, axis=-1)
        used = selected = iterations if method == "rl" else 0
        if method == "wiener":
            reason = "direct_filter"
    else:
        kernel = psf[..., None]
        mirrored = kernel[::-1, ::-1]
        # Match scikit-image RL's initialization so TV ablations isolate the TV term.
        estimate = np.full_like(work, 0.5)
        best = estimate.copy()
        best_residual = np.inf
        stall = 0
        reason = "max_iterations"
        previous = None
        for step in range(1, iterations + 1):
            prediction = fftconvolve(estimate, kernel, mode="same", axes=(0, 1)) + 1e-12
            correction = fftconvolve(work / prediction, mirrored, mode="same", axes=(0, 1))
            if tv_weight:
                divergence = np.stack([_tv_divergence(estimate[..., c]) for c in range(work.shape[2])], axis=-1)
                correction /= np.maximum(1 - tv_weight * divergence, 0.1)
            estimate = np.maximum(estimate * correction, 0)
            if not np.isfinite(estimate).all():
                raise FloatingPointError("RL diverged; check PSF, iterations and TV weight")
            reprojection = fftconvolve(estimate, kernel, mode="same", axes=(0, 1))
            residual = float(np.mean((reprojection[crop] - work[crop])**2))
            residuals.append(residual)
            used = step
            if residual < best_residual:
                best_residual, best, selected = residual, estimate.copy(), step
            if previous is not None:
                improvement = (previous - residual) / max(previous, 1e-12)
                stall = stall + 1 if improvement <= tolerance else 0
            previous = residual
            if step >= min_iterations and stall >= patience:
                reason = "residual_plateau"
                break
        estimate = best
    output = np.clip(estimate[crop], 0, 1).astype(np.float32)
    if image.ndim == 2:
        output = output[..., 0]
    return SolverResult(output, used, residuals, reason, selected)
