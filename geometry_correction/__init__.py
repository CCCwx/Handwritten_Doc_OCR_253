"""Planar document geometry; traditional methods require no model weights."""

from .api import GeometryConfig, GeometryModule, restore
from .transforms import map_points

__all__ = ["GeometryConfig", "GeometryModule", "restore", "map_points"]
