"""Contour candidates and a deterministic Hough/RANSAC boundary fallback."""

from itertools import combinations

import numpy as np
from scipy import ndimage as ndi
from skimage import color, feature, measure, transform

from .transforms import order_corners
from .regions import region_candidates, text_boundary_witnesses, text_boundary_conflict


def edge_map(image, max_side):
    gray = image if image.ndim == 2 else color.rgb2gray(image)
    scale = min(1.0, max_side / max(gray.shape))
    shape = tuple(max(3, round(size * scale)) for size in gray.shape)
    small = transform.resize(gray, shape, preserve_range=True, anti_aliasing=True) if scale < 1 else gray
    edges = feature.canny(small, sigma=1.2, low_threshold=.06, high_threshold=.16)
    return edges, np.array([(gray.shape[1] - 1) / (shape[1] - 1),
                            (gray.shape[0] - 1) / (shape[0] - 1)])


def score_quad(corners, edges, min_area, distances=None):
    corners = order_corners(corners)
    h, w = edges.shape
    # Border-touching candidates cannot establish that all page corners are visible.
    if np.any(corners < 2) or np.any(corners[:, 0] > w - 3) or np.any(corners[:, 1] > h - 3):
        raise ValueError("Candidate touches the image border")
    vectors = np.roll(corners, -1, axis=0) - corners
    lengths = np.linalg.norm(vectors, axis=1)
    area = abs(float(np.sum(corners[:, 0] * np.roll(corners[:, 1], -1) -
                            corners[:, 1] * np.roll(corners[:, 0], -1)))) / 2
    fraction = area / (h * w)
    if not min_area <= fraction <= .98 or lengths.min() < 12:
        raise ValueError("Candidate is too small or has a collapsed side")
    cosines = np.sum(-np.roll(vectors, 1, axis=0) * vectors, axis=1) / (np.roll(lengths, 1) * lengths)
    angles = np.degrees(np.arccos(np.clip(cosines, -1, 1)))
    if angles.min() < 15 or angles.max() > 165:
        raise ValueError("Candidate has an unstable corner angle")
    if distances is None:
        distances = ndi.distance_transform_edt(~edges)
    support = []
    for a, b in zip(corners, np.roll(corners, -1, axis=0)):
        points = a + (b - a) * np.linspace(.03, .97, max(20, int(np.linalg.norm(b - a))))[:, None]
        values = ndi.map_coordinates(distances, [points[:, 1], points[:, 0]], order=1, mode="nearest")
        support.append(float(np.mean(values <= 2.5)))
    # Broad plausible angles, rather than rewarding fronto-parallel right angles.
    angle_score = float(np.clip(min(angles.min() - 15, 165 - angles.max()) / 25, 0, 1))
    score = .7 * float(np.mean(support)) + .15 * min(fraction / .5, 1) + .15 * angle_score
    return {"corners": corners, "confidence": score, "area_fraction": fraction,
            "edge_support": support, "angle_score": angle_score}


def _band_difference(points, normal, gray):
    bands = []
    for sign in (1, -1):
        samples = []
        for offset in (3, 5, 8):
            positions = points + sign * offset * normal
            samples.append(ndi.map_coordinates(gray, [positions[:, 1], positions[:, 0]],
                                               order=1, mode="nearest"))
        bands.append(np.median(samples, axis=0))
    return bands


def boundary_evidence(corners, gray, distances):
    """Check a region boundary, rather than just a strong line through paper/background."""
    contrast, transition_support, weak_transition, interior_texture, exterior_texture = [], [], [], [], []
    starts, ends, before, after = [], [], [], []
    extension_before, extension_after = [], []
    for a, b in zip(corners, np.roll(corners, -1, axis=0)):
        length = np.linalg.norm(b - a)
        direction = (b - a) / length
        inward = np.array([-direction[1], direction[0]])
        points = a + (b - a) * np.linspace(.08, .92, 80)[:, None]
        bands = _band_difference(points, inward, gray)
        # A thin ruled/text line has similar paper on both sides of these bands.
        difference = np.abs(bands[0] - bands[1])
        contrast.append(float(np.median(difference)))
        transition_support.append(float(np.mean(difference >= .04)))
        weak_transition.append(float(np.mean(difference >= .008)))
        interior_texture.append(float(np.median(np.abs(np.diff(bands[0])))))
        exterior_texture.append(float(np.median(np.abs(np.diff(bands[1])))))
        span = min(30., .09 * length)
        for target, offsets in ((starts, np.linspace(2, span, 30)),
                                (ends, np.linspace(length - span, length - 2, 30)),
                                (before, np.linspace(-span, -3, 30)),
                                (after, np.linspace(length + 3, length + span, 30))):
            positions = a + offsets[:, None] * direction
            values = ndi.map_coordinates(distances, [positions[:, 1], positions[:, 0]],
                                         order=1, mode="constant", cval=10.)
            target.append(float(np.mean(values <= 2.5)))
        for target, offsets in ((extension_before, np.linspace(-span, -3, 30)),
                                (extension_after, np.linspace(length + 3, length + span, 30))):
            bands = _band_difference(a + offsets[:, None] * direction, inward, gray)
            target.append(float(np.median(np.abs(bands[0] - bands[1]))))
    # Curved/rounded paper may lose one junction; an exterior seam usually loses two.
    supported = sum(min(starts[i], ends[i - 1]) >= .25 for i in range(4))
    # Both adjacent page-side lines continuing beyond an edge indicate an interior cut.
    continuation = [min(after[i - 1], before[(i + 1) % 4]) for i in range(4)]
    extension_contrast = [min(extension_after[i - 1], extension_before[(i + 1) % 4]) for i in range(4)]
    # Cloth/desk texture can continue a true side outside the paper; uniform paper cannot.
    interior_cut = any(continuation[i] >= .8 and
                       exterior_texture[i] <= max(.025, 3 * interior_texture[i]) for i in range(4))
    return {"boundary_contrast": contrast, "boundary_transition_support": transition_support,
            "boundary_weak_transition_support": weak_transition,
            "supported_corners": supported,
            "interior_texture": interior_texture, "exterior_texture": exterior_texture,
            "side_continuation": continuation, "interior_cut": interior_cut,
            "extension_contrast": extension_contrast,
            "boundary_evidence_valid": (min(contrast) >= .06 and min(transition_support) >= .8 and
                                        supported >= 3 and
                                        max(interior_texture) <= .025 and not interior_cut)}


def contour_candidates(edges, baseline=False):
    # One-pixel thickening connects diagonal Canny gaps; scores use original edges.
    contours = measure.find_contours(ndi.binary_dilation(edges).astype(float), .5)
    contours = sorted(contours, key=lambda c: abs(np.sum(c[:, 1] * np.roll(c[:, 0], -1) -
                                                       c[:, 0] * np.roll(c[:, 1], -1))), reverse=True)
    seen = set()
    for contour in contours[:1 if baseline else 24]:
        if np.linalg.norm(contour[0] - contour[-1]) > 2:
            continue
        perimeter = np.linalg.norm(np.diff(contour, axis=0), axis=1).sum()
        for epsilon in ([.02] if baseline else [.01, .02, .035, .05]):
            polygon = measure.approximate_polygon(contour, tolerance=epsilon * perimeter)
            if len(polygon) > 1 and np.allclose(polygon[0], polygon[-1]):
                polygon = polygon[:-1]
            if polygon.shape != (4, 2):
                continue
            try:
                corners = order_corners(polygon[:, ::-1])
            except ValueError:
                continue
            key = tuple(np.round(corners).ravel())
            if key not in seen:
                seen.add(key)
                yield corners


def hough_candidates(edges):
    accumulator, theta, distance = transform.hough_line(edges)
    _, angles, offsets = transform.hough_line_peaks(accumulator, theta, distance, num_peaks=12,
                                                    min_distance=12, min_angle=12,
                                                    threshold=max(12, accumulator.max() * .2))
    normals = np.column_stack([np.cos(angles), np.sin(angles)])
    pairs = []
    for i, j in combinations(range(len(angles)), 2):
        separation = np.arccos(np.clip(abs(normals[i] @ normals[j]), 0, 1))
        if separation < np.deg2rad(35):
            pairs.append((i, j))
    for first, second in combinations(pairs, 2):
        if len(set(first + second)) != 4:
            continue
        intersections = []
        for i, j in [(first[0], second[0]), (first[0], second[1]),
                     (first[1], second[1]), (first[1], second[0])]:
            matrix = normals[[i, j]]
            if abs(np.linalg.det(matrix)) < .35:
                break
            intersections.append(np.linalg.solve(matrix, offsets[[i, j]]))
        if len(intersections) == 4:
            yield np.asarray(intersections)


def refine_lines(corners, edges):
    points = np.column_stack(np.nonzero(edges))[:, ::-1]
    lines = []
    for a, b in zip(corners, np.roll(corners, -1, axis=0)):
        direction = b - a
        length = np.linalg.norm(direction)
        unit = direction / length
        along = (points - a) @ unit
        across = np.abs((points - a) @ np.array([-unit[1], unit[0]]))
        selected = points[(across <= 3) & (along >= 0) & (along <= length)]
        if len(selected) < 12:
            return corners
        model, _ = measure.ransac(selected, measure.LineModelND, min_samples=2,
                                  residual_threshold=1.5, max_trials=60, rng=253)
        if model is None:
            return corners
        origin, vector = model.params
        normal = np.array([-vector[1], vector[0]])
        lines.append((normal, normal @ origin))
    intersections = []
    for i in range(4):
        matrix = np.array([lines[i - 1][0], lines[i][0]])
        if abs(np.linalg.det(matrix)) < .15:
            return corners
        intersections.append(np.linalg.solve(matrix, [lines[i - 1][1], lines[i][1]]))
    return np.asarray(intersections)


def detect(image, config):
    edges, scale_xy = edge_map(image, config.detection_max_side)
    strong_edges = edges
    baseline = config.method == "contour"
    gray = image if image.ndim == 2 else color.rgb2gray(image)
    if gray.shape != edges.shape:
        gray = transform.resize(gray, edges.shape, preserve_range=True, anti_aliasing=True)
    if not baseline:
        edges = feature.canny(gray, sigma=1.2, low_threshold=.01, high_threshold=.03)
    distances = ndi.distance_transform_edt(~edges)
    strong_distances = ndi.distance_transform_edt(~strong_edges) if not baseline else distances
    regions = []
    mark_points = np.empty((0, 2))
    mark_tolerance = 2 * max(1., max(edges.shape) / 600)
    text_witnesses = None
    if not baseline:
        text_witnesses = text_boundary_witnesses(gray)
        small = image if image.shape[:2] == edges.shape else transform.resize(
            image, edges.shape, preserve_range=True, anti_aliasing=True)
        regions = list(region_candidates(small))
        witnesses = [r["_mark_points"] for r in regions
                     if r["region_fit"] >= .94 and not r["region_border_contact"] and len(r["_mark_points"])]
        if witnesses:
            mark_points = np.unique(np.concatenate(witnesses), axis=0)
    candidates = []
    rejected = 0

    def evaluate(corners, source, region=None):
        legacy = source in {"contour", "hough", "hough_ransac"}
        scoring_edges = strong_edges if legacy else edges
        scoring_distances = strong_distances if legacy else distances
        candidate = dict(score_quad(corners, scoring_edges, config.min_area_fraction, scoring_distances), source=source)
        if not baseline:
            candidate.update(boundary_evidence(candidate["corners"], gray, scoring_distances))
            if region is not None:
                candidate.update({key: value for key, value in region.items()
                                  if key not in {"corners", "_mark_points"}})
                # Background texture can extend edge pixels; a paper continuation also
                # has an actual cross-line intensity step outside the proposed corner.
                region_cut = any(
                    c >= .8 and d >= .02 and outside <= max(.025, 3 * inside)
                    for c, d, outside, inside in zip(candidate["side_continuation"],
                        candidate["extension_contrast"], candidate["exterior_texture"], candidate["interior_texture"]))
                candidate["region_interior_cut"] = region_cut
                candidate["boundary_evidence_valid"] = (
                    region["region_fit"] >= .94 and not region["region_border_contact"] and
                    min(candidate["boundary_contrast"]) >= .008 and
                    min(candidate["boundary_weak_transition_support"]) >= .8 and
                    max(candidate["interior_texture"]) <= .025 and not region_cut)
                # Only an independently segmented region can support a curved side
                # whose straight chord misses Canny pixels. Legacy edges stay strict.
                candidate["effective_side_support"] = np.maximum(
                    candidate["edge_support"], candidate["boundary_weak_transition_support"]).tolist()
                candidate["confidence_edge_only"] = candidate["confidence"]
                candidate["confidence"] = (.7 * float(np.mean(candidate["effective_side_support"])) +
                                           .15 * min(candidate["area_fraction"] / .5, 1) +
                                           .15 * candidate["angle_score"])
            # Use the pre-opening mark witness for every improved source, including
            # Hough, so removing a small paper protrusion cannot erase its writing.
            vectors = np.roll(candidate["corners"], -1, axis=0) - candidate["corners"]
            normals = np.column_stack([-vectors[:, 1], vectors[:, 0]]) / np.linalg.norm(vectors, axis=1)[:, None]
            signed = np.sum((mark_points[:, None, :] - candidate["corners"]) * normals, axis=2)
            candidate["excluded_mark_pixels"] = int(np.count_nonzero(np.any(signed < -mark_tolerance, axis=1)))
            candidate["enclosed_mark_pixels"] = len(mark_points)
            candidate['global_text_boundary'] = text_boundary_conflict(candidate['corners'], text_witnesses, mark_tolerance)
        return candidate

    def reliable(candidate):
        return (candidate["confidence"] >= config.confidence_threshold and
                min(candidate.get("effective_side_support", candidate["edge_support"])) >= config.min_edge_support and
                candidate.get("excluded_mark_pixels", 0) == 0 and
                not candidate.get('global_text_boundary', {}).get('conflict', False) and
                candidate.get("boundary_evidence_valid", True))

    def choose_best():
        eligible = candidates if baseline else [c for c in candidates if reliable(c)]
        return max(eligible or candidates, key=lambda c: c["confidence"], default=None)

    for corners in contour_candidates(strong_edges, baseline):
        try:
            candidates.append(evaluate(corners, "contour"))
        except ValueError:
            rejected += 1
    if not baseline:
        for corners in contour_candidates(edges):
            try:
                candidates.append(evaluate(corners, "contour_weak"))
            except ValueError:
                rejected += 1
        for region in regions:
            try:
                candidates.append(evaluate(region["corners"], "region", region))
            except ValueError:
                rejected += 1
    best = choose_best()
    fallback_attempted = not baseline and config.fallback and (best is None or not reliable(best))
    if fallback_attempted:
        fallback_candidates = []
        for corners in hough_candidates(strong_edges):
            try:
                candidate = evaluate(corners, "hough")
                if (min(candidate["boundary_contrast"]) >= .06 and
                        min(candidate["boundary_transition_support"]) >= .8 and
                        max(candidate["interior_texture"]) <= .025):
                    fallback_candidates.append(candidate)
                else:
                    rejected += 1
            except ValueError:
                rejected += 1
        # Filter internal ruling before limiting refits; true rough junctions can improve.
        for candidate in sorted(fallback_candidates, key=lambda c: c["confidence"], reverse=True)[:3]:
            try:
                refined = evaluate(refine_lines(candidate["corners"], strong_edges), "hough_ransac")
                if (reliable(refined), refined["confidence"]) >= (reliable(candidate), candidate["confidence"]):
                    candidate = refined
            except ValueError:
                pass
            candidates.append(candidate)
        best = choose_best()
    accepted = best is not None and (baseline or reliable(best))
    info = {"candidate_count": len(candidates), "rejected_candidates": rejected,
            "fallback_attempted": fallback_attempted, "detection_shape": list(edges.shape),
            "confidence_kind": "uncalibrated boundary-support heuristic; not a probability"}
    if not baseline:
        info["edge_policy"] = {"canny_sigma": 1.2, "weak_thresholds": [.01, .03],
                               "strong_hough_thresholds": [.06, .16]}
        info["boundary_evidence_policy"] = {"gray_band_offsets": [3, 5, 8],
            "min_median_side_contrast": .06, "transition_contrast_floor": .04,
            "min_side_transition_support": .8, "min_corner_endpoint_support": .25,
            "min_supported_corners": 3, "max_side_continuation": .8,
            "max_interior_neighbor_variation": .025, "exterior_texture_ratio": 3,
            "region_min_fit": .94, "region_min_contrast": .008,
            "region_transition_floor": .008, "region_min_transition_support": .8,
            "region_max_interior_neighbor_variation": .025,
            "region_continuation_contrast": .02,
            "compact_mark_tolerance_detection_px": mark_tolerance,
            "compact_mark_scope": "enclosed compact dark marks, excluding boundary-touching marks and long thin ruling",
            "global_text_boundary_guard": "candidate-independent compact chains; veto crossed ink on multiple vertically separated chains",
            "region_prior": "single page covering image center, complete visible boundary"}
    if best is not None:
        info.update({key: value for key, value in best.items() if key != "corners"})
        info["corners_input_xy"] = (best["corners"] * scale_xy).tolist()
    info["reason"] = ("accepted" if accepted else "no_quad" if best is None else
                      "text_boundary_conflict" if best.get('global_text_boundary', {}).get('conflict', False) else
                      "enclosed_marks_outside" if best.get("excluded_mark_pixels", 0) else
                      "ambiguous_boundary" if not best.get("boundary_evidence_valid", True) else "low_confidence")
    return (best["corners"] * scale_xy if accepted else None), info, edges
