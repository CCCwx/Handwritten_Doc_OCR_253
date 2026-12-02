"""Pixel-center (x, y) geometry; homographies map input to output."""

import numpy as np
from scipy.spatial import ConvexHull, QhullError
from skimage.transform import ProjectiveTransform, warp

from framework.contracts import validate_image


def order_corners(points):
    points = np.asarray(points, dtype=np.float64)
    if points.shape != (4, 2) or not np.isfinite(points).all():
        raise ValueError("Expected four finite (x, y) corners")
    try:
        hull = ConvexHull(points)
    except QhullError as exc:
        raise ValueError("Corners must form a nondegenerate convex quadrilateral") from exc
    if len(hull.vertices) != 4 or hull.volume < 1:
        raise ValueError("Corners must form a nondegenerate convex quadrilateral")
    ordered = points[hull.vertices]
    ordered = np.roll(ordered, -int(np.argmin(ordered.sum(axis=1))), axis=0)
    # Positive signed area is clockwise on an image's downward-pointing y axis.
    a, b = ordered[1] - ordered[0], ordered[2] - ordered[1]
    if a[0] * b[1] - a[1] * b[0] < 0:
        ordered = ordered[[0, 3, 2, 1]]
    return ordered


def map_points(points, matrix):
    points = np.asarray(points, dtype=np.float64)
    matrix = np.asarray(matrix, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] != 2 or matrix.shape != (3, 3):
        raise ValueError("Expected Nx2 points and a 3x3 matrix")
    if not np.isfinite(points).all() or not np.isfinite(matrix).all():
        raise ValueError("Coordinates and matrix must be finite")
    homogeneous = np.column_stack([points, np.ones(len(points))]) @ matrix.T
    if np.any(np.abs(homogeneous[:, 2]) < 1e-10):
        raise ValueError("Point maps to the projective horizon")
    result = homogeneous[:, :2] / homogeneous[:, 2:]
    if not np.isfinite(result).all():
        raise ValueError("Invalid projective coordinates")
    return result


def image_corners(shape):
    h, w = shape[:2]
    return np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype=float)


def canvas_transform(corners, long_side=1280, aspect_ratio=None):
    corners = order_corners(corners)
    lengths = np.linalg.norm(np.roll(corners, -1, axis=0) - corners, axis=1)
    ratio = aspect_ratio if aspect_ratio is not None else float((lengths[0] + lengths[2]) / (lengths[1] + lengths[3]))
    if not np.isfinite(ratio) or not .1 <= ratio <= 10:
        raise ValueError("Page width/height must be in [0.1, 10]")
    width = long_side if ratio >= 1 else max(3, round(long_side * ratio))
    height = max(3, round(long_side / ratio)) if ratio >= 1 else long_side
    target = image_corners((height, width))
    transform = ProjectiveTransform()
    if not transform.estimate(corners, target) or not np.isfinite(transform.params).all():
        raise ValueError("Cannot estimate a finite page homography")
    inverse = np.linalg.inv(transform.params)
    return transform.params, inverse, (height, width)


def warp_image(image, matrix, output_shape, order=3, fill=1.0):
    image = validate_image(image)
    inverse = ProjectiveTransform(matrix=np.linalg.inv(matrix))
    result = warp(image, inverse_map=inverse, output_shape=output_shape, order=order,
                  mode="constant", cval=fill, preserve_range=True, clip=False)
    return np.clip(result, 0, 1).astype(np.float32)


def valid_mask(input_shape, matrix, output_shape):
    # Nearest-neighbor mask marks source pixel-center support, not cubic-kernel support.
    return warp_image(np.ones(input_shape[:2], np.float32), matrix, output_shape, order=0, fill=0)
