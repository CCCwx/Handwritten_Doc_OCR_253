"""Independent document shadow removal; model dependencies are loaded lazily."""

from .api import ShadowConfig, ShadowModule, restore

__all__ = ["ShadowConfig", "ShadowModule", "restore"]
