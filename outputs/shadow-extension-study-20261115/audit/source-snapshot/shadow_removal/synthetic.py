"""Deterministic multiplicative shadows with independent coverage/depth/softness."""

from dataclasses import asdict, dataclass

import numpy as np
from scipy.ndimage import gaussian_filter

from framework.contracts import validate_image


@dataclass(frozen=True)
class ShadowSpec:
    coverage: float = .5
    darkness: float = .5
    softness: float = .025
    angle: float = 25.0
    gradient: float = .05
    noise_std: float = 0.0
    seed: int = 253

    def __post_init__(self):
        if not all(np.isfinite(v) for k, v in asdict(self).items()):
            raise ValueError("Shadow parameters must be finite")
        if not 0 < self.coverage < 1 or not 0 <= self.darkness < 1:
            raise ValueError("coverage in (0,1), darkness in [0,1)")
        if not 0 <= self.softness <= .3 or not 0 <= self.gradient <= .5 or not 0 <= self.noise_std <= .1:
            raise ValueError("Invalid softness, gradient or noise")
        if not isinstance(self.seed, int) or self.seed < 0:
            raise ValueError("seed must be nonnegative integer")


def synthesize(image, spec=None):
    image = validate_image(image)
    spec = spec or ShadowSpec()
    y, x = np.mgrid[:image.shape[0], :image.shape[1]].astype(np.float32)
    theta = np.deg2rad(spec.angle)
    projection = (x / max(image.shape[1] - 1, 1)) * np.cos(theta) + (y / max(image.shape[0] - 1, 1)) * np.sin(theta)
    mask = (projection <= np.quantile(projection, spec.coverage)).astype(np.float32)
    if spec.softness:
        mask = gaussian_filter(mask, spec.softness * min(image.shape[:2]), mode="nearest")
    illumination = (1 - spec.darkness * mask) * (1 - spec.gradient * y / max(image.shape[0] - 1, 1))
    result = image * (illumination[..., None] if image.ndim == 3 else illumination)
    if spec.noise_std:
        result = result + np.random.default_rng(spec.seed).normal(0, spec.noise_std, result.shape)
    return np.clip(result, 0, 1).astype(np.float32), mask, illumination.astype(np.float32)


def sweep_specs(seed=253):
    # A shared center avoids a redundant full Cartesian product.
    values = [("center", .5, .5, .025)]
    values += [(f"darkness-{d}", .5, d, .025) for d in (.25, .75)]
    values += [(f"coverage-{c}", c, .5, .025) for c in (.25, .75)]
    values += [(f"softness-{s}", .5, .5, s) for s in (0.0, .07)]
    return [(name, ShadowSpec(coverage=c, darkness=d, softness=s, seed=seed + i))
            for i, (name, c, d, s) in enumerate(values)]
