"""Nonnegative, centered, odd-sized PSFs. Angles: +x toward +y (image rows)."""

import numpy as np
from scipy.signal import fftconvolve


def validate_psf(psf: np.ndarray) -> np.ndarray:
    array = np.asarray(psf, dtype=np.float64)
    if array.ndim != 2 or any(s % 2 != 1 for s in array.shape):
        raise ValueError("PSF must be a 2-D odd-sized array")
    if not np.isfinite(array).all() or (array < 0).any() or array.sum() <= 0:
        raise ValueError("PSF must be finite, nonnegative, and have positive mass")
    return array / array.sum()


def gaussian_psf(sigma: float, truncate: float = 3.0) -> np.ndarray:
    if not np.isfinite(sigma) or sigma <= 0 or not np.isfinite(truncate) or truncate <= 0:
        raise ValueError("sigma and truncate must be positive finite values")
    radius = max(1, int(np.ceil(sigma * truncate)))
    axis = np.arange(-radius, radius + 1, dtype=np.float64)
    kernel = np.exp(-(axis[:, None] ** 2 + axis[None, :] ** 2) / (2 * sigma**2))
    return validate_psf(kernel)


def motion_psf(length: float, angle: float) -> np.ndarray:
    """Rasterize a centered segment by dense bilinear splatting (subpixel support)."""
    if not np.isfinite(length) or length < 1 or not np.isfinite(angle):
        raise ValueError("motion length must be >= 1; angle must be finite")
    radius = max(1, int(np.ceil(length / 2)))
    kernel = np.zeros((2 * radius + 1, 2 * radius + 1), dtype=np.float64)
    distance = np.linspace(-(length - 1) / 2, (length - 1) / 2, max(32, int(length * 32)))
    theta = np.deg2rad(angle % 180)
    x = radius + distance * np.cos(theta)
    y = radius + distance * np.sin(theta)
    ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
    dx, dy = x - ix, y - iy
    for ox, oy, weight in [(0, 0, (1-dx)*(1-dy)), (1, 0, dx*(1-dy)),
                           (0, 1, (1-dx)*dy), (1, 1, dx*dy)]:
        np.add.at(kernel, (iy + oy, ix + ox), weight)
    return validate_psf(kernel)


def blur_image(image: np.ndarray, psf: np.ndarray) -> np.ndarray:
    """Synthetic forward model with reflected boundary extension, no added noise."""
    psf = validate_psf(psf)
    ry, rx = psf.shape[0] // 2, psf.shape[1] // 2

    def one(channel):
        padded = np.pad(channel, ((ry, ry), (rx, rx)), mode="reflect")
        return fftconvolve(padded, psf, mode="valid")

    out = one(image) if image.ndim == 2 else np.stack([one(image[..., c]) for c in range(3)], axis=-1)
    return np.clip(out, 0, 1).astype(np.float32)
