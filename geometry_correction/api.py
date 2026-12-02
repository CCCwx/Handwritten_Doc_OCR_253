"""Independent planar rectification behind the shared restoration contract."""

from dataclasses import asdict, dataclass
import time

import numpy as np

from framework.contracts import RestorationResult, validate_image
from .detection import detect
from .transforms import canvas_transform, image_corners, map_points, valid_mask, warp_image


@dataclass(frozen=True)
class GeometryConfig:
    method: str = "confidence_guided"
    aspect_ratio: float | None = None
    output_long_side: int = 1280
    detection_max_side: int = 800
    confidence_threshold: float = .78
    min_edge_support: float = .65
    min_area_fraction: float = .12
    fallback: bool = True
    on_failure: str = "skip"

    def __post_init__(self):
        if self.method not in {"none", "contour", "confidence_guided"}:
            raise ValueError("Unknown Geometry method")
        if self.on_failure not in {"skip", "raise"} or not isinstance(self.fallback, bool):
            raise ValueError("on_failure must be skip/raise; fallback must be boolean")
        for name in ("output_long_side", "detection_max_side"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or not 64 <= value <= 4096:
                raise ValueError(f"{name} must be an integer in [64, 4096]")
        for name in ("confidence_threshold", "min_edge_support", "min_area_fraction"):
            value = getattr(self, name)
            if isinstance(value, bool) or not np.isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f"{name} must be finite and in [0, 1]")
        if not 0 < self.min_area_fraction < .98:
            raise ValueError("min_area_fraction must be in (0, .98)")
        if self.aspect_ratio is not None and (isinstance(self.aspect_ratio, bool) or
                not np.isfinite(self.aspect_ratio) or not .1 <= self.aspect_ratio <= 10):
            raise ValueError("aspect_ratio is known page width/height in [0.1, 10]")


class GeometryModule:
    def __init__(self, config=None):
        self.config = config or GeometryConfig()

    def run(self, image):
        return self.run_with_artifacts(image)[0]

    def run_with_artifacts(self, image):
        image = validate_image(image)
        start = time.perf_counter()
        c = self.config
        info = {"config": asdict(c), "input_shape": list(image.shape),
                "coordinate_convention": "EXIF-oriented input; (x,y) pixel centers; cyclic TL,TR,BR,BL for upright pages",
                "warnings": []}
        edges = None
        corners = None
        if c.method != "none":
            corners, detection, edges = detect(image, c)
            info.update(detection)
            if corners is None and c.on_failure == "raise":
                raise ValueError(f"Page detection failed: {info['reason']}")
        if corners is None:
            output = image.copy()
            matrix = inverse = np.eye(3)
            mask = np.ones(image.shape[:2], np.float32)
            info["status"] = "identity" if c.method == "none" else "skipped"
            info["ratio_source"] = "not_applied"
            if c.method != "none":
                info["warnings"].append("Unreliable boundary: input preserved; this is not a successful rectification")
        else:
            matrix, inverse, shape = canvas_transform(corners, c.output_long_side, c.aspect_ratio)
            output = warp_image(image, matrix, shape)
            mask = valid_mask(image.shape, matrix, shape)
            info.update(status="rectified", ratio_source="known_paper_ratio" if c.aspect_ratio is not None else "approximate_opposite_edge_lengths")
            if c.aspect_ratio is None:
                info["warnings"].append("Output aspect ratio is a projection-based approximation, not recovered physical page geometry")
        info.update(H_input_to_output=matrix.tolist(), H_output_to_input=inverse.tolist(),
                    output_shape=list(output.shape), interpolation="bicubic; white border; final [0,1] clip",
                    valid_region={"input_bounds_mapped_xy": map_points(image_corners(image.shape), matrix).tolist(),
                                  "clip_to_output_bounds_xy": image_corners(output.shape).tolist(),
                                  "mask_semantics": "nearest-neighbor source pixel-center support"})
        overlay = np.repeat(image[..., None], 3, axis=2) if image.ndim == 2 else image.copy()
        if info.get("corners_input_xy") is not None:
            from skimage.draw import line
            points = np.rint(info["corners_input_xy"]).astype(int)
            for a, b in zip(points, np.roll(points, -1, axis=0)):
                rr, cc = line(a[1], a[0], b[1], b[0])
                visible = (rr >= 0) & (rr < overlay.shape[0]) & (cc >= 0) & (cc < overlay.shape[1])
                overlay[rr[visible], cc[visible]] = [1, 0, 0] if corners is not None else [1, .5, 0]
        artifacts = {"valid_mask": mask, "overlay": overlay}
        if edges is not None:
            artifacts["detection_edges"] = edges.astype(np.float32)
        result = RestorationResult(validate_image(output), "geometry_correction", c.method,
                                   (time.perf_counter() - start) * 1000, info)
        return result, artifacts


def restore(image, config=None):
    return GeometryModule(config).run(image).image
