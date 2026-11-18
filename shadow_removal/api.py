"""Background normalization with independently switchable stroke-aware steps."""

from dataclasses import asdict, dataclass
import time

import numpy as np
from scipy import ndimage as ndi
from skimage.filters import threshold_sauvola
from skimage.morphology import skeletonize

from framework.contracts import RestorationResult, validate_image


def luminance(image):
    return image if image.ndim == 2 else image @ np.array([.2126, .7152, .0722], np.float32)


def odd_window(value, limit):
    value = min(max(3, int(round(value))), int(limit))
    return value if value % 2 else value - 1


@dataclass(frozen=True)
class ShadowConfig:
    method: str = "stroke_aware"
    window: int = 31
    smooth_sigma: float = 3.0
    adaptive_window: bool = True
    protect_text: bool = True
    per_channel: bool = True
    stroke_multiplier: float = 8.0
    sauvola_k: float = .15
    gamma: float = 1.0
    percentile: float = 95.0
    epsilon: float = 1e-4
    max_gain: float | None = 8.0

    def __post_init__(self):
        if self.method not in {"fixed", "stroke_aware"}:
            raise ValueError("method must be fixed or stroke_aware")
        if isinstance(self.window, bool) or not isinstance(self.window, int) or self.window < 3 or self.window % 2 == 0:
            raise ValueError("window must be an odd integer >= 3")
        for name in ("smooth_sigma", "stroke_multiplier", "sauvola_k", "gamma", "percentile", "epsilon"):
            if not np.isfinite(getattr(self, name)):
                raise ValueError(f"{name} must be finite")
        if self.smooth_sigma < 0 or self.stroke_multiplier <= 0 or not 0 <= self.sauvola_k <= 1:
            raise ValueError("Invalid smoothing, stroke multiplier or Sauvola k")
        if not .5 <= self.gamma <= 1.5 or not 50 <= self.percentile <= 100 or not 0 < self.epsilon <= .1:
            raise ValueError("Invalid gamma, percentile or epsilon")
        if self.max_gain is not None and (not np.isfinite(self.max_gain) or self.max_gain < 1):
            raise ValueError("max_gain must be None or finite >= 1")
        for name in ("adaptive_window", "protect_text", "per_channel"):
            if not isinstance(getattr(self, name), bool):
                raise ValueError(f"{name} must be boolean")


def stroke_evidence(gray, config):
    short = min(gray.shape)
    window = odd_window(max(15, short * .045), short)
    threshold = threshold_sauvola(gray, window_size=window, k=config.sauvola_k, r=.5)
    local_light = ndi.maximum_filter(gray, size=5, mode="reflect")
    mask = (gray < threshold) & (local_light - gray > .012)
    labels, count = ndi.label(mask)
    if count:
        sizes = np.bincount(labels.ravel())
        keep = (sizes >= 2) & (sizes <= max(12, gray.size * .02))
        keep[0] = False
        mask = keep[labels]
    fraction = float(mask.mean())
    skeleton = skeletonize(mask)
    widths = 2 * ndi.distance_transform_edt(mask)[skeleton]
    widths = widths[(widths >= 1) & (widths <= short * .05)]
    valid = widths.size >= 20 and .0002 <= fraction <= .35
    width = float(np.median(widths)) if valid else None
    return mask, width, {"stroke_width_px": width, "stroke_samples": int(widths.size),
                         "initial_mask_fraction": fraction, "stroke_evidence_valid": bool(valid)}


class ShadowModule:
    def __init__(self, config=None):
        self.config = config or ShadowConfig()

    def run(self, image):
        return self.run_with_artifacts(image)[0]

    def run_with_artifacts(self, image):
        image = validate_image(image)
        start = time.perf_counter()
        c = self.config
        gray = luminance(image)
        short = min(gray.shape)
        mask, width, info = stroke_evidence(gray, c)
        warnings = []
        adaptive = c.method == "stroke_aware" and c.adaptive_window
        if adaptive:
            raw_window = width * c.stroke_multiplier if width is not None else short * .04
            window = odd_window(np.clip(raw_window, max(3, short * .015), max(3, short * .15)), short)
            if width is None:
                warnings.append("Insufficient stroke evidence; window uses page scale")
        else:
            window = odd_window(c.window, short)
        protect = c.method == "stroke_aware" and c.protect_text
        if protect and info["stroke_evidence_valid"]:
            radius = max(1, min(5, int(round(width / 2))))
            mask = ndi.binary_dilation(mask, iterations=radius)
        if protect and (not info["stroke_evidence_valid"] or mask.mean() > .45):
            protect = False
            warnings.append("Text protection unavailable; using morphological background")
        per_channel = c.method == "stroke_aware" and c.per_channel and image.ndim == 3
        background_source = image if per_channel else gray
        filled = background_source.copy()
        if protect and mask.any():
            # Nearest valid paper interpolation, then closing and smoothing.
            indices = ndi.distance_transform_edt(mask, return_distances=False, return_indices=True)
            filled[mask] = background_source[tuple(indices[:, mask])]
        planes = [filled] if filled.ndim == 2 else [filled[..., i] for i in range(3)]
        backgrounds = []
        for plane in planes:
            closed = ndi.minimum_filter(ndi.maximum_filter(plane, size=window, mode="reflect"),
                                        size=window, mode="reflect")
            backgrounds.append(ndi.gaussian_filter(closed, c.smooth_sigma, mode="reflect"))
        background = backgrounds[0] if filled.ndim == 2 else np.stack(backgrounds, axis=-1)
        paper = ~mask
        if paper.mean() < .1:
            paper = np.ones(gray.shape, bool)
            warnings.append("Too little paper evidence; using full ROI for reference intensity")
        reference = np.percentile(background[paper], c.percentile, axis=0)
        gain = reference / (background + c.epsilon)
        uncapped_max = float(gain.max())
        if c.method == "stroke_aware" and c.max_gain is not None:
            gain = np.minimum(gain, c.max_gain)
        corrected = image * (gain[..., None] if image.ndim == 3 and gain.ndim == 2 else gain)
        clipped_fraction = float(np.mean((corrected < 0) | (corrected > 1)))
        gamma = c.gamma if c.method == "stroke_aware" else 1.0
        result = np.clip(corrected, 0, 1) ** gamma
        bg_gray = luminance(background)
        mean = float(bg_gray[paper].mean())
        if np.quantile(gray, .95) < .03:
            warnings.append("Very dark image; normalization cannot recover clipped information")
        info.update({"config": asdict(c), "window_px": window, "text_protection_used": protect,
                     "per_channel_used": per_channel, "mask_fraction": float(mask.mean()),
                     "paper_reference": np.asarray(reference).tolist(), "gamma_used": gamma,
                     "max_gain_before_cap": uncapped_max, "max_gain_used": float(gain.max()),
                     "clipped_fraction_before_output": clipped_fraction,
                     "u": float(bg_gray[paper].std() / mean) if mean > c.epsilon else None,
                     "u_region": "input ROI excluding candidate text; estimated background luminance",
                     "warnings": warnings, "interpolation": "nearest valid paper then closing and Gaussian"})
        restored = RestorationResult(validate_image(result), "shadow_removal", c.method,
                                     (time.perf_counter() - start) * 1000, info)
        artifacts = {"background": background, "text_mask": mask.astype(np.float32),
                     "gain": gain, "gain_preview": gain / max(float(gain.max()), 1e-6)}
        return restored, artifacts


def restore(image, config=None):
    return ShadowModule(config).run(image).image
