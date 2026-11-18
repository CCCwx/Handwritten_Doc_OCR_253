"""Version 1 contract: grayscale HxW or RGB HxWx3, float32 in [0, 1]."""

from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray

Image = NDArray[np.float32]


def validate_image(image: np.ndarray) -> Image:
    """Validate without silently converting BGR, byte ranges, NaNs or alpha."""
    array = np.asarray(image)
    if array.ndim != 2 and not (array.ndim == 3 and array.shape[2] == 3):
        raise ValueError("Expected grayscale HxW or RGB HxWx3 image")
    if min(array.shape[:2]) < 3:
        raise ValueError("Image height and width must both be at least 3")
    if not np.issubdtype(array.dtype, np.floating):
        raise ValueError("Expected floating point image in [0, 1]; convert uint8 / 255 first")
    if not np.isfinite(array).all() or array.min() < 0 or array.max() > 1:
        raise ValueError("Image must contain finite values in [0, 1]")
    return np.ascontiguousarray(array, dtype=np.float32)


@dataclass
class RestorationResult:
    image: Image
    module: str
    method: str
    elapsed_ms: float
    diagnostics: dict[str, Any] = field(default_factory=dict)


class RestorationModule(Protocol):
    """Modules implement run; geometry may change image size and report its map."""

    def run(self, image: Image) -> RestorationResult: ...
