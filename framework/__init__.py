"""Small shared contracts. Restoration algorithms live in their own packages."""

from .contracts import RestorationModule, RestorationResult, validate_image
from .pipeline import Pipeline

__all__ = ["RestorationModule", "RestorationResult", "Pipeline", "validate_image"]
