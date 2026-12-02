"""Common one-pass RGB sampling for learned and analytic backward XY fields."""

import hashlib

import numpy as np
from scipy import ndimage as ndi
from skimage.draw import polygon

from framework.contracts import validate_image
from .line_sampling import (MAX_DENSITY, MAX_OUTPUT_BYTES, MAX_TILE_PIXELS,
                            MAX_TILE_SIDE, native_to_prepared)
from .transforms import map_points


CHUNK_PIXELS = 65536


def _grid(value):
    original = np.asarray(value)
    if (original.ndim != 3 or original.shape[2] != 2 or min(original.shape[:2]) < 3
            or not np.issubdtype(original.dtype, np.floating)):
        raise ValueError("Expected a floating HxWx2 backward XY grid with height/width >= 3")
    grid = original.astype(np.float64, copy=False)
    if not np.isfinite(grid).all(axis=-1).any():
        raise ValueError("Backward grid has no finite coordinate pairs")
    return grid, hashlib.sha256(str(original.shape).encode() + str(original.dtype).encode()
                               + np.ascontiguousarray(original).tobytes()).hexdigest()


def _jacobian(grid):
    with np.errstate(over="ignore", invalid="ignore"):
        xx_y, xx_x = np.gradient(grid[..., 0])
        yy_y, yy_x = np.gradient(grid[..., 1])
        determinant = xx_x * yy_y - xx_y * yy_x
    finite = determinant[np.isfinite(determinant)]
    return {"jacobian_method": "float64 central/edge finite differences on the supplied grid",
            "jacobian_min": float(finite.min()) if len(finite) else None,
            "jacobian_max": float(finite.max()) if len(finite) else None,
            "jacobian_nonfinite_fraction": float(np.mean(~np.isfinite(determinant))),
            "jacobian_negative_fraction": float(np.mean(finite < 0)) if len(finite) else None,
            "jacobian_nonpositive_fraction": float(np.mean(finite <= 0)) if len(finite) else None,
            "jacobian_nearzero_fraction": float(np.mean(abs(finite) <= 1e-6)) if len(finite) else None,
            "fold_policy": "Finite folds/degenerate mappings are sampled unchanged; Jacobian is diagnostic only"}


def _allocation(shape, channels):
    sides = np.asarray(shape, dtype=float)
    count = float(np.prod(sides))
    output_bytes = count * 4 * (channels + 1)
    if (not np.isfinite(sides).all() or np.any(sides < 3) or np.any(sides > MAX_TILE_SIDE)
            or count > MAX_TILE_PIXELS or output_bytes > MAX_OUTPUT_BYTES):
        raise ValueError("Requested dense body exceeds output pixel or memory limits")
    return int(count), int(output_bytes)


def _query(grid, qx, qy):
    """Bilinear coordinate lookup; a zero-weight invalid corner is not needed."""
    h, w = grid.shape[:2]
    domain = np.broadcast_to((qx >= 0) & (qx <= w - 1) & (qy >= 0) & (qy <= h - 1),
                             (qy.shape[0], qx.shape[1])).copy()
    x = np.clip(qx, 0, w - 1)
    y = np.clip(qy, 0, h - 1)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    dx, dy = x - x0, y - y0
    result = np.zeros((*domain.shape, 2), dtype=np.float64)
    finite = domain.copy()
    for xx, yy, weight in ((x0, y0, (1 - dx) * (1 - dy)),
                           (np.minimum(x0 + 1, w - 1), y0, dx * (1 - dy)),
                           (x0, np.minimum(y0 + 1, h - 1), (1 - dx) * dy),
                           (np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1), dx * dy)):
        values = grid[yy, xx]
        corner_finite = np.isfinite(values).all(axis=-1)
        finite &= corner_finite | (weight == 0)
        with np.errstate(over="ignore", invalid="ignore"):
            result += np.where(corner_finite[..., None], values, 0) * weight[..., None]
    finite &= np.isfinite(result).all(axis=-1)
    return result, domain, finite


def _sample(image, grid, xs, ys, source_scale):
    """One cubic source-image sample, sharing the exact backend in both APIs."""
    channels = 1 if image.ndim == 2 else 3
    shape = (len(ys), len(xs))
    count, output_bytes = _allocation(shape, channels)
    body = np.empty((*shape, channels), dtype=np.float32) if channels == 3 else np.empty(shape, np.float32)
    support = np.empty(shape, np.float32)
    rows_per_chunk = max(1, CHUNK_PIXELS // len(xs))
    invalid_domain = invalid_finite = invalid_source = 0
    for channel in range(channels):
        plane = image if channels == 1 else image[..., channel]
        coefficients = ndi.spline_filter(plane, order=3, output=np.float64, mode="constant")
        for start in range(0, len(ys), rows_per_chunk):
            stop = min(start + rows_per_chunk, len(ys))
            coordinates, domain, finite = _query(grid, xs[None, :], ys[start:stop, None])
            with np.errstate(over="ignore", invalid="ignore"):
                native = (coordinates + .5) * source_scale - .5
            in_source = (np.isfinite(native).all(axis=-1) & (native[..., 0] >= 0)
                         & (native[..., 0] <= image.shape[1] - 1) & (native[..., 1] >= 0)
                         & (native[..., 1] <= image.shape[0] - 1))
            valid = finite & in_source
            safe = np.where(valid[..., None], native, 0)
            sampled = ndi.map_coordinates(coefficients, [safe[..., 1], safe[..., 0]], output=np.float32,
                                           order=3, mode="constant", cval=1., prefilter=False)
            np.clip(sampled, 0, 1, out=sampled)
            sampled[~valid] = 1.
            if channels == 1:
                body[start:stop] = sampled
            else:
                body[start:stop, :, channel] = sampled
            if channel == 0:
                support[start:stop] = valid
                invalid_domain += int(np.sum(~domain))
                invalid_finite += int(np.sum(domain & ~finite))
                invalid_source += int(np.sum(finite & ~in_source))
        del coefficients
    return body, support, {"sampling_passes": 1, "tile_shape": list(body.shape), "tile_pixels": count,
                           "estimated_output_bytes": output_bytes,
                           "max_tile_pixels": MAX_TILE_PIXELS, "max_tile_side": MAX_TILE_SIDE,
                           "max_output_bytes": MAX_OUTPUT_BYTES, "coordinate_chunk_pixels": CHUNK_PIXELS,
                           "source_channel_coefficient_bytes": int(image.shape[0] * image.shape[1] * 8),
                           "invalid_field_domain_samples": invalid_domain,
                           "invalid_nonfinite_field_samples": invalid_finite,
                           "invalid_native_source_samples": invalid_source,
                           "source_support_fraction": float(support.mean()),
                           "coordinate_interpolation": "Bilinear XY lookup, strict output pixel-center domain; no extrapolation",
                           "rgb_interpolation": "SciPy cubic B-spline order3; one prefilter/source channel; white fill; [0,1] clip",
                           "support_semantics": "Finite coordinate query within field and native camera pixel-center bounds; folds are not removed"}


def _diagnostics(grid, digest):
    return {"mapping_kind": "backward_dense", "backward_grid_shape": list(grid.shape),
            "backward_grid_values_sha256": digest,
            "grid_finite_pair_fraction": float(np.isfinite(grid).all(axis=-1).mean()),
            "coordinate_convention": "Unmodified output-to-prepared-source pixel coordinates (x,y)",
            **_jacobian(grid)}


def render_dense(image, backward_grid):
    """Render a full prepared proposal image with the common cubic/white kernel.

    The field may have a different output shape from the source image. Finite
    folds are retained. Invalid/out-of-source queries are white with support0.
    No model normalization or /(W-1) correction is applied to field values.
    """
    image = validate_image(image)
    grid, digest = _grid(backward_grid)
    _allocation(grid.shape[:2], 1 if image.ndim == 2 else 3)
    body, support, info = _sample(image, grid, np.arange(grid.shape[1], dtype=float),
                                  np.arange(grid.shape[0], dtype=float), np.ones(2))
    return body, support, {**_diagnostics(grid, digest), **info, "policy": "common_dense_prepared_cubic_v1",
                           "source_size_wh": [image.shape[1], image.shape[0]], "density_used": 1.}


def sample_dense_body(native_rgb, backward_grid, prepared_wh, guide_quads_output, density_mode="native"):
    """Return body, output-local guides, diagnostics and camera-support mask.

    Bilinearly sample the supplied backward field on a uniform center-correct
    output grid, lift prepared source XY by `(xy+.5)*native/prepared-.5`, and
    sample original RGB once. This does not invert a field or fit a homography.
    Every guide is retained, including wholly unsupported guides. Partial invalid
    samples are white; all-nonfinite fields and malformed/oversized inputs fail.
    """
    image = validate_image(native_rgb)
    grid, digest = _grid(backward_grid)
    native_wh = np.array([image.shape[1], image.shape[0]], dtype=float)
    source_to_prepared = native_to_prepared(native_wh, prepared_wh)
    prepared_wh = np.asarray(prepared_wh, dtype=float)
    guides = np.asarray(guide_quads_output, dtype=float)
    if guides.ndim != 3 or guides.shape[1:] != (4, 2) or not len(guides) or not np.isfinite(guides).all():
        raise ValueError("Expected nonempty finite Nx4x2 output guide quadrilaterals")
    edges = np.roll(guides, -1, axis=1) - guides
    next_edges = np.roll(edges, -1, axis=1)
    cross = edges[..., 0] * next_edges[..., 1] - edges[..., 1] * next_edges[..., 0]
    if np.any(~(np.all(cross > 1e-8, axis=1) | np.all(cross < -1e-8, axis=1))):
        raise ValueError("Guide quadrilaterals must be convex and nondegenerate")
    if density_mode not in {"native", "samegrid"}:
        raise ValueError("density_mode must be native or samegrid")
    requested = float(np.max(native_wh / prepared_wh)) if density_mode == "native" else 1.
    density = min(requested, MAX_DENSITY)
    scale = np.array([[density, 0, (density - 1) / 2], [0, density, (density - 1) / 2], [0, 0, 1.]])
    output_guides = map_points(guides.reshape(-1, 2), scale).reshape(guides.shape)
    spacing = np.linalg.norm(np.diff(guides.mean(axis=1), axis=0), axis=1)
    spacing = spacing[spacing > 1e-8]
    height = np.median((np.linalg.norm(guides[:, 3] - guides[:, 0], axis=1)
                        + np.linalg.norm(guides[:, 2] - guides[:, 1], axis=1)) / 2)
    row_spacing = float(np.median(spacing)) if len(spacing) else float(height)
    padding = max(8., row_spacing * density)
    lower = np.floor(output_guides.min(axis=(0, 1)) - padding)
    upper = np.ceil(output_guides.max(axis=(0, 1)) + padding) + 1
    _allocation((upper - lower)[::-1], 1 if image.ndim == 2 else 3)
    if np.any(abs(lower) >= 2**62) or np.any(abs(upper) >= 2**62):
        raise ValueError("Dense body origin exceeds representable integer coordinates")
    lower, upper = lower.astype(np.int64), upper.astype(np.int64)
    xs = (np.arange(int(upper[0] - lower[0]), dtype=float) + lower[0] + .5) / density - .5
    ys = (np.arange(int(upper[1] - lower[1]), dtype=float) + lower[1] + .5) / density - .5
    body, support, info = _sample(image, grid, xs, ys, native_wh / prepared_wh)
    translation = np.array([[1., 0, -lower[0]], [0, 1., -lower[1]], [0, 0, 1.]])
    output_to_tile = translation @ scale
    local = map_points(guides.reshape(-1, 2), output_to_tile).reshape(guides.shape)
    guide_support = []
    for i, quad in enumerate(local):
        lo = np.maximum(np.floor(quad.min(axis=0)).astype(int), 0)
        hi = np.minimum(np.ceil(quad.max(axis=0)).astype(int) + 1, [body.shape[1], body.shape[0]])
        x0, y0 = lo
        x1, y1 = hi
        rr, cc = polygon(quad[:, 1] - y0, quad[:, 0] - x0, (y1 - y0, x1 - x0))
        supported = int(support[rr + y0, cc + x0].sum())
        guide_support.append({"line_index": i, "polygon_pixels": len(rr), "supported_pixels": supported,
                              "polygon_support_fraction": supported / len(rr) if len(rr) else 0.,
                              "bbox_support_fraction": float(support[y0:y1, x0:x1].mean())})
    info.update(_diagnostics(grid, digest), policy="native_dense_one_pass_body_v1", density_mode=density_mode,
                density_requested=requested, density_used=density, density_capped=bool(density < requested),
                max_density=MAX_DENSITY, native_size_wh=native_wh.astype(int).tolist(),
                prepared_size_wh=prepared_wh.astype(int).tolist(), native_to_prepared=source_to_prepared.tolist(),
                output_prepared_to_tile=output_to_tile.tolist(), tile_to_output_prepared=np.linalg.inv(output_to_tile).tolist(),
                roi_xyxy=[*lower.tolist(), *upper.tolist()], tile_origin_output_xy=lower.tolist(),
                row_spacing_output_px=row_spacing * density, padding_output_px=padding,
                native_lift="(prepared_source_xy + .5) * native_wh / prepared_wh - .5",
                guide_support=guide_support,
                unsupported_guide_indices=[d["line_index"] for d in guide_support if d["supported_pixels"] == 0])
    return body, local, info, support
