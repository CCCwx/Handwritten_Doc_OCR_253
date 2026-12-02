"""Page hypotheses from seeded color-gradient regions; image evidence must validate them."""

import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import ConvexHull, QhullError
from skimage import color, draw, filters, measure, morphology, segmentation, transform


def _ordered(points):
    points = np.asarray(points, dtype=float)
    center = points.mean(axis=0)
    points = points[np.argsort(np.arctan2(points[:, 1] - center[1], points[:, 0] - center[0]))]
    return np.roll(points, -np.argmin(points.sum(axis=1)), axis=0)


def _fit_sides(corners, boundary, band):
    """Fit straight side interiors, so opening's rounded corners do not shrink the page."""
    lines = []
    for a, b in zip(corners, np.roll(corners, -1, axis=0)):
        unit = (b - a) / np.linalg.norm(b - a)
        normal = np.array([-unit[1], unit[0]])
        along = (boundary - a) @ unit
        across = np.abs((boundary - a) @ normal)
        points = boundary[(along > .12 * np.linalg.norm(b - a)) &
                          (along < .88 * np.linalg.norm(b - a)) & (across < band)]
        if len(points) < 12:
            return corners
        # The central straight portion dominates small residual stripe/texture branches.
        for _ in range(3):
            origin = points.mean(axis=0)
            _, _, vh = np.linalg.svd(points - origin, full_matrices=False)
            normal = vh[-1]
            residual = np.abs((points - origin) @ normal)
            keep = residual <= max(1.5, 2.5 * np.median(residual))
            if keep.sum() < 12:
                break
            points = points[keep]
        lines.append((normal, float(normal @ origin)))
    result = []
    for i in range(4):
        matrix = np.array([lines[i - 1][0], lines[i][0]])
        if abs(np.linalg.det(matrix)) < .15:
            return corners
        result.append(np.linalg.solve(matrix, [lines[i - 1][1], lines[i][1]]))
    result = np.array(result)
    if np.max(np.linalg.norm(result - corners, axis=1)) > 2 * band:
        return corners
    return result


def _refine_strong_sides(corners, gray):
    """Use a stronger broad paper step only when the current side already has one."""
    side = max(gray.shape)
    radius = .04 * side
    offsets = np.linspace(-radius, radius, 2 * round(radius) + 1)
    lines = []
    moved = False
    for a, b in zip(corners, np.roll(corners, -1, axis=0)):
        unit = (b - a) / np.linalg.norm(b - a)
        normal = np.array([-unit[1], unit[0]])
        points = a + np.linspace(.1, .9, 80)[:, None] * (b - a)
        def sample(positions):
            return ndi.map_coordinates(gray, [positions[..., 1], positions[..., 0]], order=1, mode="nearest")
        def bands(positions):
            return [np.median([sample(positions + sign * off * normal) for off in (3, 5, 8)], axis=0)
                    for sign in (1, -1)]
        original = bands(points)
        delta = original[0] - original[1]
        lines.append((normal, float(normal @ a)))
        if np.median(np.abs(delta)) < .10:
            continue
        polarity = 1 if np.median(delta) > 0 else -1
        positions = points[:, None, :] + offsets[None, :, None] * normal
        inside, outside = bands(positions)
        transition = polarity * (inside - outside)
        # Paper-side neighbors should vary less than the patterned surroundings.
        texture = np.abs(sample(positions + 6 * normal + 3 * unit) -
                         sample(positions + 6 * normal - 3 * unit))
        score = np.maximum(transition, 0) / (1 + 8 * texture)
        selected = np.argmax(score, axis=1)
        chosen = positions[np.arange(len(points)), selected]
        strength = transition[np.arange(len(points)), selected]
        good = strength >= .10
        if good.sum() < 40:
            continue
        model, inliers = measure.ransac(chosen[good], measure.LineModelND, min_samples=2,
                                       residual_threshold=1.5, max_trials=100, rng=253)
        if model is None or inliers.sum() < 40:
            continue
        origin, direction = model.params
        if abs(direction @ unit) < np.cos(np.deg2rad(7)):
            continue
        new_normal = np.array([-direction[1], direction[0]])
        if new_normal @ normal < 0:
            new_normal *= -1
        line_offset = float(new_normal @ origin)
        shift = (line_offset - points @ new_normal) / (normal @ new_normal)
        refined_points = points + shift[:, None] * normal
        refined_inside, refined_outside = bands(refined_points)
        refined_transition = polarity * (refined_inside - refined_outside)
        original_texture = np.abs(sample(points + 6 * normal + 3 * unit) -
                                  sample(points + 6 * normal - 3 * unit))
        refined_texture = np.abs(sample(refined_points + 6 * normal + 3 * unit) -
                                 sample(refined_points + 6 * normal - 3 * unit))
        original_quality = np.median(np.maximum(polarity * delta, 0) / (1 + 8 * original_texture))
        refined_quality = np.median(np.maximum(refined_transition, 0) / (1 + 8 * refined_texture))
        if (np.median(refined_transition) < 1.15 * np.median(polarity * delta) or
                refined_quality < 1.15 * original_quality or np.max(np.abs(shift)) > 1.2 * radius):
            continue
        lines[-1] = (new_normal, line_offset)
        moved = True
    if not moved:
        return corners
    result = []
    for i in range(4):
        matrix = np.array([lines[i-1][0], lines[i][0]])
        if abs(np.linalg.det(matrix)) < .15:
            return corners
        result.append(np.linalg.solve(matrix, [lines[i-1][1], lines[i][1]]))
    result = np.asarray(result)
    if np.max(np.linalg.norm(result - corners, axis=1)) > 1.5 * radius:
        return corners
    return result


def _compact_dark_components(gray, raw_region):
    """Find local dark marks enclosed by the unsmoothed proposal region."""
    size = max(5, 2 * round(max(gray.shape) / 100) + 1)
    residual = ndi.median_filter(gray, size=size) - gray
    dark = residual >= .08
    labels, _ = ndi.label(dark, structure=np.ones((3, 3)))
    interior = ndi.binary_erosion(raw_region, iterations=2)
    # Weak connecting texture reveals when a compact fragment belongs to an exterior stripe.
    weak_labels, _ = ndi.label(residual >= .04, structure=np.ones((3, 3)))
    exterior_labels = set(np.unique(weak_labels[~interior]))
    components = []
    for label, box in enumerate(ndi.find_objects(labels), 1):
        if box is None:
            continue
        local = labels[box] == label
        area = np.count_nonzero(local)
        height, width = local.shape
        if area < 3 or max(height, width) / min(height, width) > 12:
            continue
        # A stripe connected to the exterior is background, not an enclosed mark.
        if not np.all(interior[box][local]):
            continue
        yy, xx = np.nonzero(local)
        if weak_labels[yy[0] + box[0].start, xx[0] + box[1].start] in exterior_labels:
            continue
        components.append((yy + box[0].start, xx + box[1].start))
    return components


def text_boundary_witnesses(gray):
    """Find coherent compact-ink chains without a proposed paper mask/brightness floor."""
    gray = np.asarray(gray, dtype=float)
    if gray.ndim != 2 or not np.isfinite(gray).all() or gray.min() < 0 or gray.max() > 1:
        raise ValueError('Text-boundary evidence requires finite normalized grayscale')
    components = []
    for yy, xx in _compact_dark_components(gray, np.ones(gray.shape, bool)):
        height, width = int(np.ptp(yy)) + 1, int(np.ptp(xx)) + 1
        if (height < 3 or height > max(45, gray.shape[0] * .06) or
                width > gray.shape[1] * .25 or len(yy) / (height * width) > .75):
            continue
        components.append({'points': np.column_stack([xx, yy]),
                           'box': np.array([xx.min(), yy.min(), xx.max()+1, yy.max()+1]),
                           'height': height})
    parents = list(range(len(components)))
    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i
    # Connect nearby glyphs with substantial vertical overlap, rather than
    # treating every dark table/background fragment as a protected text row.
    # shortcut: pairwise matching is quadratic; spatially index glyphs for large, heavily textured detection grids.
    for i, first in enumerate(components):
        a, ah = first['box'], first['height']
        for j, second in enumerate(components[:i]):
            b, bh = second['box'], second['height']
            gap = max(0, max(a[0], b[0]) - min(a[2], b[2]))
            overlap = min(a[3], b[3]) - max(a[1], b[1])
            if (.4 <= ah / bh <= 2.5 and gap <= 2.5 * max(ah, bh)
                    and overlap >= .35 * min(ah, bh)
                    and abs((a[1]+a[3]-b[1]-b[3])/2) <= .75 * max(ah, bh)):
                parents[root(i)] = root(j)
    groups = {}
    for i, component in enumerate(components):
        groups.setdefault(root(i), []).append(component)
    chains = []
    for group in groups.values():
        typical = float(np.median([c['height'] for c in group]))
        box = np.array([min(c['box'][0] for c in group), min(c['box'][1] for c in group),
                        max(c['box'][2] for c in group), max(c['box'][3] for c in group)])
        if len(group) >= 4 and box[2] - box[0] >= max(20, 4 * typical):
            chains.append({'components': group, 'box': box, 'typical_height': typical})
    return {'chains': chains, 'component_count': len(components)}


def text_boundary_conflict(corners, witnesses, tolerance=2.67):
    """Veto a candidate crossing compact strokes in two independently found text chains.

    This is a conservative additional veto, not proof of complete text coverage:
    detached words, a single row or a cut falling entirely in whitespace may
    lack this evidence. Existing enclosed-mark protection remains necessary.
    """
    corners = np.asarray(corners, dtype=float)
    vectors = np.roll(corners, -1, axis=0) - corners
    normals = np.column_stack([-vectors[:, 1], vectors[:, 0]]) / np.linalg.norm(vectors, axis=1)[:, None]
    crossed = []
    for chain in witnesses['chains']:
        crossing_components = []
        for component in chain['components']:
            points = component['points']
            signed = np.min(np.sum((points[:, None, :] - corners) * normals, axis=2), axis=1)
            interior, exterior = int(np.count_nonzero(signed >= tolerance)), int(np.count_nonzero(signed < -tolerance))
            if interior >= 3 and exterior >= 3:
                crossing_components.append({'bbox_xyxy': component['box'].tolist(),
                                            'interior_pixels': interior, 'exterior_pixels': exterior})
        if crossing_components:
            crossed.append({'bbox_xyxy': chain['box'].tolist(), 'components': len(chain['components']),
                            'typical_height': chain['typical_height'],
                            'crossing_components': crossing_components})
    heights = [c['typical_height'] for c in crossed]
    centers = [(c['bbox_xyxy'][1]+c['bbox_xyxy'][3])/2 for c in crossed]
    separated = len(centers) >= 2 and max(centers)-min(centers) >= 1.5 * np.median(heights)
    return {'policy': 'independent_crossed_text_chains_v1', 'manual_inputs_used': False,
            'candidate_region_used_for_witnesses': False,
            'global_compact_component_count': witnesses['component_count'],
            'credible_text_chain_count': len(witnesses['chains']),
            'crossed_text_chain_count': len(crossed), 'crossed_text_chains': crossed,
            'minimum_chain_components': 4, 'minimum_chain_width_glyphs': 4,
            'minimum_crossed_chains': 2, 'minimum_vertical_span_glyphs': 1.5,
            'minimum_ink_pixels_each_side': 3, 'boundary_tolerance_detection_px': tolerance,
            'conflict': bool(separated),
            'scope': 'Multichain boundary-crossing ink veto, not complete foreground truth'}


def region_candidates(image):
    """Yield at most four quad dictionaries in input XY coordinates.

    A small central seed marks possible paper, and the frame marks background.
    This proposal prior assumes a single page near the image center. It is not
    proof of paper: downstream checks must require visible, complete boundaries.
    Private `_mark_points` supplies enclosed compact dark marks before opening;
    the caller must preserve them for candidates from every improved source.
    """
    image = np.asarray(image)
    if image.ndim not in (2, 3) or min(image.shape[:2]) < 32:
        return
    if image.ndim == 3 and image.shape[2] != 3:
        raise ValueError("Region proposals require grayscale or RGB")
    h, w = image.shape[:2]
    scale = min(1., 600 / max(h, w))
    shape = tuple(max(3, round(s * scale)) for s in (h, w))
    small = transform.resize(image, shape, anti_aliasing=True) if scale < 1 else image
    if np.issubdtype(small.dtype, np.integer):
        small = small.astype(float) / np.iinfo(small.dtype).max
    if not np.isfinite(small).all():
        return
    if small.ndim == 2:
        lab = ndi.median_filter(small, size=5)[:, :, None] * 100
    else:
        lab = color.rgb2lab(ndi.median_filter(small, size=(5, 5, 1)))
    # A flat input supplies no independent boundary evidence.
    if np.max(np.ptp(lab, axis=(0, 1))) < 1e-3:
        return
    gray = color.rgb2gray(small) if small.ndim == 3 else small
    sh, sw = shape
    side = max(shape)
    markers = np.zeros(shape, dtype=np.int32)
    markers[:2] = markers[-2:] = 1
    markers[:, :2] = markers[:, -2:] = 1
    radius = max(2, round(side / 60))
    cy, cx = sh // 2, sw // 2
    markers[cy-radius:cy+radius, cx-radius:cx+radius] = 2
    xy_scale = np.array([(w - 1) / (sw - 1), (h - 1) / (sh - 1)])
    seen = []
    for sigma in (side / 300, side / 120):
        smooth = ndi.gaussian_filter(lab, sigma=(sigma, sigma, 0))
        gradient = np.sqrt(sum(filters.scharr(smooth[:, :, i]) ** 2
                               for i in range(lab.shape[2])))
        raw_region = ndi.binary_fill_holes(segmentation.watershed(gradient, markers) == 2)
        compact_marks = _compact_dark_components(gray, raw_region)
        mark_points = (np.concatenate([np.column_stack([xx, yy]) for yy, xx in compact_marks])
                       if compact_marks else np.empty((0, 2))) * xy_scale
        for opening_radius in (side / 50, side / 30):
            # Narrow fabric stripes can join a real page; remove those protrusions.
            region = morphology.isotropic_opening(raw_region, radius=max(2, round(opening_radius)))
            labels, _ = ndi.label(region)
            component = labels[cy, cx]
            if component == 0:
                continue
            region = labels == component
            fraction = float(region.mean())
            if not .15 < fraction < .95:
                continue
            boundary = np.column_stack(np.nonzero(region ^ ndi.binary_erosion(region)))[:, ::-1]
            try:
                hull = boundary[ConvexHull(boundary).vertices]
            except QhullError:
                continue
            closed = np.vstack([hull, hull[0]])
            perimeter = np.linalg.norm(np.diff(closed, axis=0), axis=1).sum()
            for tolerance in (.01, .02, .035, .05):
                polygon = measure.approximate_polygon(closed, tolerance=tolerance * perimeter)
                if len(polygon) != 5:
                    continue
                corners = _ordered(polygon[:-1])
                corners = _fit_sides(corners, boundary, .04 * side)
                corners = _refine_strong_sides(corners, gray)
                if (np.any(corners < 3) or np.any(corners[:, 0] > sw - 4) or
                        np.any(corners[:, 1] > sh - 4)):
                    continue
                if any(np.mean(np.linalg.norm(corners - old, axis=1)) < 3 for old in seen):
                    continue
                quad_mask = np.zeros(shape, dtype=bool)
                rr, cc = draw.polygon(corners[:, 1], corners[:, 0], shape)
                quad_mask[rr, cc] = True
                union = np.count_nonzero(quad_mask | region)
                fit = np.count_nonzero(quad_mask & region) / max(union, 1)
                if fit < .85:
                    continue
                expanded = ndi.binary_dilation(quad_mask, iterations=2)
                outside_pixels = [int(np.count_nonzero(~expanded[yy, xx])) for yy, xx in compact_marks]
                seen.append(corners)
                yield {"corners": corners * xy_scale, "region_fit": float(fit),
                       "_mark_points": mark_points,
                       "region_compact_marks": len(compact_marks),
                       "region_marks_outside": sum(n > 0 for n in outside_pixels),
                       "region_mark_pixels_outside": sum(outside_pixels),
                       "region_area_fraction": fraction, "region_smoothing": float(sigma / side),
                       "region_opening": float(opening_radius / side),
                       "region_border_contact": bool(region[:3].any() or region[-3:].any() or
                                                      region[:, :3].any() or region[:, -3:].any())}
                break


def _self_check():
    page = np.full((240, 200, 3), .15)
    page[30:211, 35:166] = .85
    candidates = list(region_candidates(page))
    assert candidates and max(c["region_fit"] for c in candidates) > .95
    assert min(np.mean(np.linalg.norm(c["corners"] - [[35, 30], [165, 30], [165, 210], [35, 210]], axis=1))
               for c in candidates) < 3
    assert list(region_candidates(np.ones((100, 100, 3)))) == []
    for height in (35, 45, 55):
        bulged = np.full((340, 280, 3), .2)
        bulged[50:301, 40:241] = .9
        bulged[125:125 + height, 25:40] = .9
        bulged[135:145, 30:35] = .05
        proposals = list(region_candidates(bulged))
        assert proposals and all(c["region_marks_outside"] > 0 for c in proposals)
        assert all(c["_mark_points"].shape[1] == 2 for c in proposals)


if __name__ == "__main__":
    _self_check()
