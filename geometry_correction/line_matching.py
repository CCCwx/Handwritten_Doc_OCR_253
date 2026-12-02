"""Post-freeze manual-guide agreement and OCR scores for automatic rows.

Geometry matching never consumes text. Joined-page OCR is primary and requires
no guide matching; the supplemental line score keeps every missed and extra row.
"""

import numpy as np

from framework.ocr import normalize_text, recognition_metrics


CRITERIA = {"min_horizontal_overlap": .25, "min_vertical_overlap": .25,
            "max_normalized_center_distance": .60, "gap_cost": 1.,
            "vertical_band_samples": 9, "zero_division": 0,
            "match_cost": "1-vertical_overlap + .5*normalized_center_distance + .25*(1-horizontal_overlap)",
            "polygon_iou": "Reported exactly; no IoU threshold because manual guides are loose"}


def _quads(value):
    quads = np.asarray(value, dtype=float)
    if quads.size == 0:
        if quads.shape in {(0,), (0, 4, 2)}:
            return np.empty((0, 4, 2), dtype=float)
        raise ValueError("Expected finite Nx4x2 TL/TR/BR/BL quadrilaterals")
    if quads.ndim != 3 or quads.shape[1:] != (4, 2) or not np.isfinite(quads).all():
        raise ValueError("Expected finite Nx4x2 TL/TR/BR/BL quadrilaterals")
    edges = np.roll(quads, -1, axis=1) - quads
    following = np.roll(edges, -1, axis=1)
    cross = edges[..., 0] * following[..., 1] - edges[..., 1] * following[..., 0]
    if (np.any(~(np.all(cross > 1e-9, axis=1) | np.all(cross < -1e-9, axis=1)))
            or np.any(quads[:, 1, 0] <= quads[:, 0, 0])
            or np.any(quads[:, 2, 0] <= quads[:, 3, 0])):
        raise ValueError("Guides must be nondegenerate convex left-to-right row quadrilaterals")
    return quads


def _signed_area(points):
    return float(np.sum(points[:, 0] * np.roll(points[:, 1], -1)
                        - points[:, 1] * np.roll(points[:, 0], -1)) / 2)


def _polygon_iou(first, second):
    clipped = first.copy()
    boundary = second if _signed_area(second) > 0 else second[::-1]
    for a, b in zip(boundary, np.roll(boundary, -1, axis=0)):
        if len(clipped) == 0:
            break
        direction = b - a
        def side(point):
            delta = point - a
            return direction[0] * delta[1] - direction[1] * delta[0]
        output = []
        start = clipped[-1]
        start_side = side(start)
        for end in clipped:
            end_side = side(end)
            if (start_side >= 0) != (end_side >= 0):
                output.append(start + (end - start) * start_side / (start_side - end_side))
            if end_side >= 0:
                output.append(end)
            start, start_side = end, end_side
        clipped = np.asarray(output).reshape(-1, 2)
    intersection = abs(_signed_area(clipped)) if len(clipped) >= 3 else 0.
    union = abs(_signed_area(first)) + abs(_signed_area(second)) - intersection
    return float(np.clip(intersection / union, 0, 1))


def _band(quad, xs):
    top, bottom = np.full(len(xs), np.inf), np.full(len(xs), -np.inf)
    for a, b in zip(quad, np.roll(quad, -1, axis=0)):
        if abs(b[0] - a[0]) < 1e-12:
            visible = abs(xs - a[0]) < 1e-12
            top[visible] = np.minimum(top[visible], min(a[1], b[1]))
            bottom[visible] = np.maximum(bottom[visible], max(a[1], b[1]))
        else:
            fraction = (xs - a[0]) / (b[0] - a[0])
            visible = (fraction >= 0) & (fraction <= 1)
            ys = a[1] + fraction * (b[1] - a[1])
            top[visible] = np.minimum(top[visible], ys[visible])
            bottom[visible] = np.maximum(bottom[visible], ys[visible])
    return top, bottom


def _pair(prediction, reference, spacing):
    p_left, p_right = prediction[:, 0].min(), prediction[:, 0].max()
    r_left, r_right = reference[:, 0].min(), reference[:, 0].max()
    left, right = max(p_left, r_left), min(p_right, r_right)
    horizontal, vertical, center = 0., 0., None
    reference_center_covered = prediction_center_covered = 0.
    if right > left and min(p_right - p_left, r_right - r_left) > 0:
        horizontal = float((right - left) / min(p_right - p_left, r_right - r_left))
        # Interior slices avoid zero-height polygon tips at span endpoints.
        xs = left + (right - left) * (np.arange(CRITERIA["vertical_band_samples"]) + .5) / CRITERIA["vertical_band_samples"]
        pt, pb = _band(prediction, xs)
        rt, rb = _band(reference, xs)
        overlap = np.maximum(0, np.minimum(pb, rb) - np.maximum(pt, rt))
        vertical = float(np.mean(overlap / np.maximum(np.minimum(pb - pt, rb - rt), 1e-9)))
        pc, rc = (pt + pb) / 2, (rt + rb) / 2
        center = float(np.mean(abs(pc - rc)) / spacing)
        reference_center_covered = float(np.mean((rc >= pt) & (rc <= pb)))
        prediction_center_covered = float(np.mean((pc >= rt) & (pc <= rb)))
    eligible = (horizontal >= CRITERIA["min_horizontal_overlap"]
                and vertical >= CRITERIA["min_vertical_overlap"]
                and center is not None and center <= CRITERIA["max_normalized_center_distance"])
    cost = 1 - vertical + .5 * center + .25 * (1 - horizontal) if eligible else None
    return {"horizontal_overlap": horizontal, "vertical_overlap": vertical,
            "normalized_center_distance": center, "polygon_iou": _polygon_iou(prediction, reference),
            "reference_center_covered_fraction": reference_center_covered,
            "prediction_center_covered_fraction": prediction_center_covered,
            "eligible": bool(eligible), "cost": float(cost) if cost is not None else None}


def match_lines(predicted_quads, reference_quads):
    """Monotonic one-to-one agreement in the supplied reading order.

    Inputs share one image coordinate frame. References enter only this scoring
    function after predicted crops are frozen. Loose/overlapping manual guides
    make these agreement metrics, not pixel-perfect line-detection accuracy.
    Merge/split candidates are geometric hints and can flag neighboring loose
    guides. Neither this function nor the text metrics reorder predictions.
    """
    predictions, references = _quads(predicted_quads), _quads(reference_quads)
    n, m = len(references), len(predictions)
    deltas = np.diff(references.mean(axis=1)[:, 1]) if n else np.array([])
    positive = deltas[deltas > 1e-9]
    fallback = references if n else predictions
    heights = abs((fallback[:, 2, 1] + fallback[:, 3, 1] - fallback[:, 0, 1] - fallback[:, 1, 1]) / 2)
    spacing = float(np.median(positive)) if len(positive) else float(np.median(heights)) if len(heights) else 1.
    spacing = max(spacing, 1e-9)
    pairs = [[_pair(p, r, spacing) for p in predictions] for r in references]
    costs = np.full((n + 1, m + 1), np.inf)
    operation = np.empty((n + 1, m + 1), dtype=object)
    costs[:, 0], costs[0, :] = np.arange(n + 1), np.arange(m + 1)
    operation[1:, 0], operation[0, 1:] = "missed_reference", "extra_prediction"
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            pair = pairs[i - 1][j - 1]
            choices = [(costs[i - 1, j] + 1, "missed_reference"),
                       (costs[i, j - 1] + 1, "extra_prediction")]
            if pair["eligible"]:
                choices.insert(0, (costs[i - 1, j - 1] + pair["cost"], "match"))
            costs[i, j], operation[i, j] = min(choices, key=lambda choice: choice[0])
    alignment, i, j = [], n, m
    while i or j:
        kind = operation[i, j]
        alignment.append({"operation": kind, "reference_index": i - 1 if kind != "extra_prediction" else None,
                          "prediction_index": j - 1 if kind != "missed_reference" else None})
        i -= kind != "extra_prediction"
        j -= kind != "missed_reference"
    alignment.reverse()
    matches = [{**entry, **pairs[entry["reference_index"]][entry["prediction_index"]]}
               for entry in alignment if entry["operation"] == "match"]
    missing = [entry["reference_index"] for entry in alignment if entry["operation"] == "missed_reference"]
    extra = [entry["prediction_index"] for entry in alignment if entry["operation"] == "extra_prediction"]
    merges, splits = [], []
    for p in range(m):
        related = [r for r in range(n) if pairs[r][p]["eligible"] and pairs[r][p]["reference_center_covered_fraction"] >= .5]
        if len(related) > 1:
            merges.append({"prediction_index": p, "reference_indices": related})
    for r in range(n):
        related = [p for p in range(m) if pairs[r][p]["eligible"] and pairs[r][p]["prediction_center_covered_fraction"] >= .5]
        if len(related) > 1:
            splits.append({"reference_index": r, "prediction_indices": related})
    tp = len(matches)
    precision, recall = tp / m if m else 0., tp / n if n else 0.
    return {"policy": "ordered_manual_guide_agreement_v1", "criteria": dict(CRITERIA),
            "reference_count": n, "prediction_count": m, "row_spacing_normalizer": spacing,
            "true_positives": tp, "false_positives": len(extra), "false_negatives": len(missing),
            "precision": precision, "recall": recall, "f1": 2 * tp / (n + m) if n + m else 0.,
            "count_error": m - n, "absolute_count_error": abs(m - n), "count_exact": m == n,
            "matches": matches, "alignment": alignment, "unmatched_reference_indices": missing,
            "unmatched_prediction_indices": extra, "merge_candidates": merges, "split_candidates": splits,
            "mean_matched_polygon_iou": float(np.mean([p["polygon_iou"] for p in matches])) if matches else None,
            "diagnostic_scope": "Manual-guide agreement; merge/split hypotheses can reflect loose overlapping annotations"}


def _texts(lines, name):
    if not isinstance(lines, (list, tuple)) or any(not isinstance(line, str) for line in lines):
        raise ValueError(f"{name} must be a list of text lines in reading order")
    return list(lines)


def page_metrics(reference_lines, predicted_lines):
    """Primary full-page score; all predictions, including extras, are joined."""
    references, predictions = _texts(reference_lines, "references"), _texts(predicted_lines, "predictions")
    if not references or not any(normalize_text(line) for line in references):
        raise ValueError("A nonempty page reference is required")
    return recognition_metrics([" ".join(references)], [" ".join(predictions)])


def matched_line_metrics(reference_lines, predicted_lines, matching):
    """Supplemental line score; missing rows delete and extra rows insert text."""
    references, predictions = _texts(reference_lines, "references"), _texts(predicted_lines, "predictions")
    if (matching["reference_count"] != len(references) or matching["prediction_count"] != len(predictions)
            or not references or not any(normalize_text(line) for line in references)):
        raise ValueError("Matching must correspond to the complete nonempty reference and prediction lists")
    aligned_refs, aligned_preds = [], []
    next_ref = next_pred = 0
    for entry in matching["alignment"]:
        r, p = entry["reference_index"], entry["prediction_index"]
        if (any(index is not None and (not isinstance(index, (int, np.integer)) or isinstance(index, (bool, np.bool_))) for index in (r, p))
                or (r is None and p is None) or (r is not None and r != next_ref) or (p is not None and p != next_pred)):
            raise ValueError("Alignment must retain each original line once in reading order")
        aligned_refs.append(references[r] if r is not None else "")
        aligned_preds.append(predictions[p] if p is not None else "")
        next_ref += r is not None
        next_pred += p is not None
    if next_ref != len(references) or next_pred != len(predictions):
        raise ValueError("Alignment discarded reference or predicted lines")
    return recognition_metrics(aligned_refs, aligned_preds)
