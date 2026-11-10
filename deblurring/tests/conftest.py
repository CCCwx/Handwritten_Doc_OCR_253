import numpy as np
import pytest


@pytest.fixture
def stroke_image():
    """Deterministic artificial strokes, not a handwriting dataset."""
    image = np.ones((96, 128), dtype=np.float32)
    image[20:70, 20:24] = 0.1
    image[20:24, 20:65] = 0.1
    image[45:49, 20:60] = 0.1
    image[20:70, 75:79] = 0.1
    image[66:70, 75:108] = 0.1
    return image
