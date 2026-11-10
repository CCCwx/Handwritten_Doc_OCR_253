from collections.abc import Sequence

import numpy as np

from .contracts import RestorationModule, RestorationResult, validate_image


class Pipeline:
    """Execute exactly the supplied order; no hidden routing or OCR."""

    def __init__(self, modules: Sequence[RestorationModule]):
        self.modules = tuple(modules)

    def run(self, image: np.ndarray) -> tuple[np.ndarray, list[RestorationResult]]:
        current = validate_image(image).copy()
        results = []
        for module in self.modules:
            result = module.run(current)
            current = validate_image(result.image)
            results.append(result)
        return current, results
