"""One-pass native-pixel sampling into a bounded body ROI; no line rectification."""

import numpy as np
from skimage.transform import ProjectiveTransform, warp

from framework.contracts import validate_image

MAX_DENSITY = 4.0
MAX_TILE_PIXELS = 12_000_000
MAX_TILE_SIDE = 8192
MAX_OUTPUT_BYTES = 192 * 1024**2


def _size_wh(value, name):
    size = np.asarray(value, dtype=float)
    if (size.shape != (2,) or not np.isfinite(size).all() or np.any(size < 3)
            or np.any(size != np.rint(size))):
        raise ValueError(f"{name} must contain integer width, height >= 3")
    return size


def native_to_prepared(native_wh, prepared_wh):
    """Map EXIF-oriented native pixel centers to the whole-frame prepared grid."""
    scale = _size_wh(prepared_wh, "prepared_wh") / _size_wh(native_wh, "native_wh")
    return np.array([[scale[0], 0, (scale[0] - 1) / 2],
                     [0, scale[1], (scale[1] - 1) / 2], [0, 0, 1.]])


def _project(points, matrix, name):
    homogeneous = np.column_stack([points, np.ones(len(points))]) @ matrix.T
    denominator = homogeneous[:, 2]
    maximum = np.max(np.abs(denominator))
    if (not np.isfinite(homogeneous).all() or maximum == 0
            or np.any(np.abs(denominator) <= maximum * 1e-10)
            or not (np.all(denominator > 0) or np.all(denominator < 0))):
        raise ValueError(f"{name} crosses or approaches the projective horizon")
    mapped = homogeneous[:, :2] / denominator[:, None]
    if not np.isfinite(mapped).all():
        raise ValueError(f"{name} has nonfinite mapped coordinates")
    return mapped, [float(denominator.min()), float(denominator.max())]


def sample_body(native_rgb, page_h_prepared, prepared_wh, guidepolys_prepared,
                density_mode="native"):
    """Return ``(body, local_guides, diagnostics, source_support_mask)``.

    Accept grayscale/RGB float images in [0,1], the frozen prepared-input page H,
    and corresponding fixed TL/TR/BR/BL guide quads. Native density uniformly
    scales the page grid by max(native_wh/prepared_wh), capped at four; samegrid
    density is one. Both use pixel-center offsets. Only the guide union plus one
    row-spacing margin is allocated. Padding may be outside source support and
    stays white; every complete guide must lie inside native pixel-center bounds.

    Cubic RGB/grayscale sampling occurs once through the composed inverse map.
    The separate nearest-neighbor support warp is not another image resampling.
    Samegrid decimation has no antialiasing prefilter. No line-specific transform,
    deskew, OCR, detector, paper aspect ratio, or transcript is used.
    """
    image = validate_image(native_rgb)
    native_wh = np.array([image.shape[1], image.shape[0]], dtype=float)
    prepared_wh = _size_wh(prepared_wh, "prepared_wh")
    source_to_prepared = native_to_prepared(native_wh, prepared_wh)
    page_h = np.asarray(page_h_prepared, dtype=float)
    if page_h.shape != (3, 3) or not np.isfinite(page_h).all() or not np.any(page_h):
        raise ValueError("page_h_prepared must be a finite invertible 3x3 matrix")
    # Normalize projective scale before inversion without changing the mapping.
    page_h = page_h / np.max(np.abs(page_h))
    try:
        page_inverse = np.linalg.inv(page_h)
    except np.linalg.LinAlgError as exc:
        raise ValueError("page_h_prepared must be invertible") from exc
    if not np.isfinite(page_inverse).all():
        raise ValueError("page_h_prepared has no finite inverse")
    guides = np.asarray(guidepolys_prepared, dtype=float)
    if (guides.ndim != 3 or guides.shape[1:] != (4, 2) or not len(guides)
            or not np.isfinite(guides).all()):
        raise ValueError("Expected nonempty finite Nx4x2 guide quadrilaterals")
    edges = np.roll(guides, -1, axis=1) - guides
    following = np.roll(edges, -1, axis=1)
    cross = edges[..., 0] * following[..., 1] - edges[..., 1] * following[..., 0]
    if np.any(~(np.all(cross > 1e-8, axis=1) | np.all(cross < -1e-8, axis=1))):
        raise ValueError("Guide quadrilaterals must be convex and nondegenerate")
    flat_guides = guides.reshape(-1, 2)
    native_guides, _ = _project(flat_guides, np.linalg.inv(source_to_prepared), "Native guides")
    if (np.any(native_guides < -1e-7)
            or np.any(native_guides > native_wh - 1 + 1e-7)):
        raise ValueError("Complete guide quadrilaterals must lie inside native source bounds")
    page_guides, guide_denominator = _project(flat_guides, page_h, "Guide union")
    page_guides = page_guides.reshape(guides.shape)
    if density_mode not in {"native", "samegrid"}:
        raise ValueError("density_mode must be 'native' or 'samegrid'")
    requested_density = float(np.max(native_wh / prepared_wh)) if density_mode == "native" else 1.
    density = min(requested_density, MAX_DENSITY)
    scale = np.array([[density, 0, (density - 1) / 2],
                      [0, density, (density - 1) / 2], [0, 0, 1.]])
    output_guides, _ = _project(flat_guides, scale @ page_h, "Scaled guide union")
    output_guides = output_guides.reshape(guides.shape)
    centers = page_guides.mean(axis=1)
    spacings = np.linalg.norm(np.diff(centers, axis=0), axis=1)
    spacings = spacings[spacings > 1e-8]
    guide_height = np.median((np.linalg.norm(page_guides[:, 3] - page_guides[:, 0], axis=1)
                              + np.linalg.norm(page_guides[:, 2] - page_guides[:, 1], axis=1)) / 2)
    row_spacing = float(np.median(spacings)) if len(spacings) else float(guide_height)
    # Eight output pixels also cover isolate_lines' fixed horizontal guide margin.
    padding = max(8., row_spacing * density)
    lower = np.floor(output_guides.min(axis=(0, 1)) - padding)
    upper = np.ceil(output_guides.max(axis=(0, 1)) + padding) + 1
    sides = upper - lower
    channels = 1 if image.ndim == 2 else 3
    pixels = float(np.prod(sides))
    output_bytes = pixels * 4 * (channels + 1)  # Float tile plus support mask.
    if (not np.isfinite(sides).all() or np.any(sides < 3)
            or np.any(sides > MAX_TILE_SIDE) or pixels > MAX_TILE_PIXELS
            or output_bytes > MAX_OUTPUT_BYTES):
        raise ValueError("Requested body ROI exceeds output pixel or memory limits")
    lower, upper, sides = lower.astype(int), upper.astype(int), sides.astype(int)
    roi_corners = np.array([[lower[0], lower[1]], [upper[0] - 1, lower[1]],
                            [upper[0] - 1, upper[1] - 1], [lower[0], upper[1] - 1]])
    _, roi_denominator = _project(roi_corners, np.linalg.inv(scale @ page_h), "Padded body ROI")
    translation = np.array([[1., 0, -lower[0]], [0, 1., -lower[1]], [0, 0, 1.]])
    prepared_to_tile = translation @ scale @ page_h
    native_to_tile = prepared_to_tile @ source_to_prepared
    tile_to_native = np.linalg.inv(native_to_tile)
    local_guides, _ = _project(flat_guides, prepared_to_tile, "Local guide union")
    roundtrip, _ = _project(local_guides, tile_to_native, "Guide inverse round trip")
    roundtrip_error = float(np.max(np.abs(roundtrip - native_guides)))
    unit_roundtrip_error = float(np.max(np.abs(tile_to_native @ native_to_tile - np.eye(3))))
    if roundtrip_error > 1e-5 or unit_roundtrip_error > 1e-7:
        raise ValueError("Composed sampling transform failed coordinate round-trip validation")
    inverse = ProjectiveTransform(matrix=tile_to_native)
    output_shape = (int(sides[1]), int(sides[0]))
    body = warp(image, inverse_map=inverse, output_shape=output_shape, order=3,
                mode="constant", cval=1., preserve_range=True, clip=False)
    body = np.clip(body, 0, 1).astype(np.float32)
    support = warp(np.ones(image.shape[:2], dtype=np.float32), inverse_map=inverse,
                   output_shape=output_shape, order=0, mode="constant", cval=0.,
                   preserve_range=True).astype(np.float32)
    diagnostics = {
        "policy": "native_one_pass_bounded_body_v1", "sampling_passes": 1,
        "density_mode": density_mode, "density_requested": requested_density,
        "density_used": density, "density_capped": bool(density < requested_density),
        "max_density": MAX_DENSITY, "native_size_wh": native_wh.astype(int).tolist(),
        "prepared_size_wh": prepared_wh.astype(int).tolist(),
        "native_to_prepared": source_to_prepared.tolist(),
        "H_prepared_to_tile": prepared_to_tile.tolist(),
        "M_native_to_tile": native_to_tile.tolist(), "H_native_to_tile": native_to_tile.tolist(),
        "H_tile_to_native": tile_to_native.tolist(), "roi_xyxy": [*lower.tolist(), *upper.tolist()],
        "tile_origin_output_xy": lower.tolist(), "tile_shape": list(body.shape),
        "tile_pixels": int(pixels), "estimated_output_bytes": int(output_bytes),
        "max_tile_pixels": MAX_TILE_PIXELS, "max_tile_side": MAX_TILE_SIDE,
        "max_output_bytes": MAX_OUTPUT_BYTES, "row_spacing_output_px": row_spacing * density,
        "padding_output_px": padding, "guide_source_supported": True,
        "guide_horizon_denominator_range": guide_denominator,
        "roi_inverse_horizon_denominator_range": roi_denominator,
        "roundtrip_max_error_native_px": roundtrip_error,
        "unit_roundtrip_max_error": unit_roundtrip_error,
        "source_support_fraction": float(np.mean(support)),
        "support_semantics": "Nearest-neighbor native pixel-center support; not cubic-kernel support",
        "interpolation": "One cubic image warp, white fill, [0,1] clip; no antialiasing prefilter",
        "geometry": "Frozen page H plus uniform center-correct density and ROI translation; no per-line transform",
    }
    return body, local_guides.reshape(guides.shape), diagnostics, support
