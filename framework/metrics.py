"""Strict aligned-pair metrics, with a shared data_range=1 protocol."""

import numpy as np
from skimage.metrics import structural_similarity


def image_metrics(reference: np.ndarray, image: np.ndarray) -> dict:
    if reference.shape != image.shape:
        raise ValueError("Paired metrics require exactly aligned, equal-shaped images; no automatic resizing")
    mse = float(np.mean((reference.astype(np.float64) - image)**2))
    size = min(7, min(image.shape[:2]))
    size -= 1 - size % 2
    ssim = float(structural_similarity(reference, image, data_range=1.0, win_size=size,
                                      channel_axis=-1 if image.ndim == 3 else None))
    return {"psnr_db": None if mse == 0 else float(-10 * np.log10(mse)), "ssim": ssim, "exact_match": mse == 0}
