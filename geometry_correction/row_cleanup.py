"""Conservative clutter whitening and evidenced leading-gutter source slices."""
import hashlib

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from .connected_lines import _rle
from .paper_domain import candidate_mask

POLICY_NAME = 'paper_hole_whitening_with_weak_halo_protection_v4'


def _rgb_key(image):
    values = image if image.dtype == np.uint8 else np.rint(np.clip(image, 0, 1) * 255).astype(np.uint8)
    if values.ndim == 2:
        values = np.repeat(values[..., None], 3, axis=2)
    return hashlib.sha256(str(values.shape).encode() + values.tobytes()).hexdigest()


def _paper_union(shape, candidates):
    mask = np.zeros(shape, bool)
    for candidate in candidates:
        if 'raster_mask_rle' in candidate:
            mask |= candidate_mask(shape, candidate)
            continue
        canvas = Image.new('1', (shape[1], shape[0]))
        ImageDraw.Draw(canvas).polygon([tuple(p) for p in candidate['corners_xy']], fill=1)
        mask |= np.asarray(canvas, bool)
    return mask


def _text_bodies(shape, detector):
    scale = np.array([shape[1], shape[0]]) / np.asarray(detector['analysis_shape'])[::-1]
    bodies = []
    for row in detector['rows']:
        kept = [c for c in row['glyph_chain_support'] if c['kept']]
        if not kept:
            return None
        chain = max(kept, key=lambda c: c['ink_pixels'])
        quad = np.asarray(row['source_quad'])
        bodies.append([float((chain['x0'] + .5) * scale[0] - .5),
                       float(quad[:, 1].min()),
                       float((chain['x1'] + .5) * scale[0] - .5),
                       float(quad[:, 1].max())])
    return bodies


def _paper_removal(gray, detector, glyph, bodies):
    review = detector.get('background_row_review', {})
    active = bool(review.get('confident_page_support') and review.get('confident_row_agreement')
                  or review.get('fallback_row_agreement'))
    candidates = review.get('paper_candidates', [])
    pad = max(3, round(glyph * .15))
    # A weak detached prefix allowed by the new raster domain must not face a
    # narrower paper margin during whitening than it did during detection.
    pad = max([pad] + [c.get('safe_padding_source_px', 0) for c in candidates])
    audit = {'active': active and bool(candidates), 'padding_px': pad,
             'source_candidates': candidates,
             'candidate_row_agreement': review,
             'reason': 'independent_paper_and_row_agreement' if active and candidates else 'uncertain_paper_abstention',
             'protected_crossing_components': [], 'crossing_component_review': []}
    if not audit['active']:
        return np.zeros(gray.shape, bool), audit
    paper = _paper_union(gray.shape, candidates)
    outside = ndi.distance_transform_edt(~paper) > pad
    anchors = np.array([[x, y] for x0, y0, x1, y1 in bodies
                        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
    ax = np.rint(anchors[:, 0]).astype(int).clip(0, gray.shape[1] - 1)
    ay = np.rint(anchors[:, 1]).astype(int).clip(0, gray.shape[0] - 1)
    conflict = outside[ay, ax]
    audit.update(text_body_boxes_xyxy=bodies, text_body_corner_points_source_xy=anchors.tolist(),
                 conflicting_text_body_corners=int(conflict.sum()))
    # A bright part of a shadowed sheet can look like a complete paper region.
    # Finding some rows inside it is weaker evidence than safely deleting pixels.
    if conflict.any():
        audit.update(active=False, reason='paper_boundary_conflicts_with_supported_text_body')
        return np.zeros(gray.shape, bool), audit
    core = ndi.distance_transform_edt(paper) > pad
    contrast = np.maximum(ndi.grey_closing(gray, size=31) - gray, 0)
    ink = contrast > detector['contrast_threshold']
    labels, _ = ndi.label(ink, structure=np.ones((3, 3)))
    protection = np.zeros(gray.shape, bool)
    for candidate in candidates:
        if 'crossing_text_protection_rle' in candidate:
            protection |= candidate_mask(gray.shape, {
                'raster_mask_rle': candidate['crossing_text_protection_rle']})
    # The same weak-ink witness must veto later source slicing as well as whitening.
    for box in ndi.find_objects(ndi.label(protection, structure=np.ones((3, 3)))[0]):
        if box is not None:
            by, bx = box
            audit['protected_crossing_components'].append({
                'bbox_xyxy': [bx.start, by.start, bx.stop, by.stop],
                'reason': 'independent_raster_weak_text_witness', 'protected': True})
    body_mask = np.zeros(gray.shape, bool)
    margin = max(1, round(glyph * .08))
    for x0, y0, x1, y1 in bodies:
        a, b = max(0, int(np.floor(x0)) - margin), max(0, int(np.floor(y0)) - margin)
        c, d = min(gray.shape[1], int(np.ceil(x1)) + margin + 1), min(gray.shape[0], int(np.ceil(y1)) + margin + 1)
        body_mask[b:d, a:c] = True
    for label, box in enumerate(ndi.find_objects(labels), 1):
        if box is None:
            continue
        component = labels[box] == label
        if not (component & outside[box]).any():
            continue
        inside = int(np.count_nonzero(component & core[box]))
        by, bx = box
        body_support = int(np.count_nonzero(component & body_mask[box]))
        bounded = (by.stop - by.start <= max(4., glyph * 1.5)
                   and bx.stop - bx.start <= glyph * 12)
        protect = inside >= 3 and (body_support >= 3 or bounded)
        decision = {
            'label': label, 'bbox_xyxy': [bx.start, by.start, bx.stop, by.stop],
            'pixels': int(component.sum()), 'credible_interior_pixels': inside,
            'body_support_pixels': body_support, 'bounded_glyph_or_word': bool(bounded),
            'protected': bool(protect),
            'reason': 'credible_crossing_text_body_or_bounded_glyph' if protect else 'no_supported_text_body_or_glyph_crossing'}
        audit['crossing_component_review'].append(decision)
        if protect:
            protection[box] |= component
            audit['protected_crossing_components'].append(decision)
    halo = max(1, round(glyph * .08))
    protection = ndi.binary_dilation(protection, iterations=halo)
    audit.update(component_halo_px=halo, minimum_interior_ink_pixels=3,
                 minimum_body_support_pixels=3, text_body_mask_padding_px=margin,
                 maximum_bounded_glyph_height_px=max(4., glyph * 1.5),
                 maximum_bounded_glyph_width_px=glyph * 12,
                 foreground_threshold=detector['contrast_threshold'], background_closing_size=31)
    return outside & ~protection, audit


def _edge_distance(center, candidates, shape):
    x, y = center
    distances = []
    for candidate in candidates:
        if candidate.get('support_kind') == 'raster_domain':
            for edge in candidate.get('verified_margin_edges', []):
                a, b = np.asarray(edge['points_xy'])
                v = b-a
                t = np.clip(np.dot(np.array([x, y])-a, v)/np.dot(v, v), 0, 1)
                distances.append((float(np.linalg.norm(np.array([x, y])-(a+t*v))), edge['side']))
            continue
        p = np.asarray(candidate['corners_xy'])
        for side, (a, b) in enumerate(((p[0], p[3]), (p[1], p[2]))):
            v = b - a
            t = np.clip(np.dot(np.array([x, y]) - a, v) / np.dot(v, v), 0, 1)
            distances.append((float(np.linalg.norm(np.array([x, y]) - (a + t * v))), side))
    if not distances:
        if any(c.get('support_kind') == 'raster_domain' for c in candidates):
            return None
        distances = [(x, 0), (shape[1] - 1 - x, 1)]
    return min(distances)


def _hole_removal(gray, detector, bodies, glyph):
    paper_candidates = detector.get('background_row_review', {}).get('paper_candidates', [])
    closing = max(31, 2 * round(min(gray.shape) * .04) + 1)
    background = ndi.grey_closing(gray, size=closing)
    labels, _ = ndi.label(gray < background - .15, structure=np.ones((3, 3)))
    body = np.asarray(bodies)
    left, top, right, bottom = body[:, 0].min(), body[:, 1].min(), body[:, 2].max(), body[:, 3].max()
    guard = max(3., glyph * .3)
    candidates = []
    regions = ndi.find_objects(labels)
    for label, box in enumerate(regions, 1):
        if box is None:
            continue
        by, bx = box
        h, w = by.stop - by.start, bx.stop - bx.start
        area = int(np.count_nonzero(labels[box] == label))
        fill = area / (h * w)
        if h < max(6, glyph * .7) or not .65 < w / h < 1.55 or fill < .65:
            continue
        edge = _edge_distance(((bx.start + bx.stop - 1) / 2,
                              (by.start + by.stop - 1) / 2), paper_candidates, gray.shape)
        if edge is None:
            continue
        distance, side = edge
        outside = bx.stop < left - guard or bx.start > right + guard
        candidates.append({'label': label, 'bbox_xyxy': [bx.start, by.start, bx.stop, by.stop],
                           'height': h, 'width': w, 'pixels': area, 'fill': fill,
                           'side': side, 'edge_distance_in_sizes': distance / max(h, w),
                           'outside_text_body': bool(outside),
                           'beyond_text_vertical_span': bool(by.stop < top - guard or by.start > bottom + guard)})
    groups = []
    accepted = set()
    for candidate in candidates:
        group = [c for c in candidates if c['outside_text_body'] and c['side'] == candidate['side']
                 and c['edge_distance_in_sizes'] <= 2.5
                 and abs(c['edge_distance_in_sizes'] - candidate['edge_distance_in_sizes']) < .9
                 and .7 < c['height'] / candidate['height'] < 1.4]
        ys = sorted((c['bbox_xyxy'][1] + c['bbox_xyxy'][3]) / 2 for c in group)
        gaps = np.diff(ys)
        spacing = float(np.percentile(gaps, 25)) if len(gaps) else None
        regular = bool(spacing is not None and spacing > 0 and
                       np.all(abs(gaps / spacing - np.maximum(1, np.rint(gaps / spacing))) <= .3))
        continuation = sum(c['beyond_text_vertical_span'] for c in group)
        passed = len(group) >= 3 and continuation >= 2 and regular
        groups.append({'anchor_label': candidate['label'], 'labels': [c['label'] for c in group],
                       'spacing_px': spacing, 'regular_spacing': regular,
                       'continuation_outside_text_count': continuation, 'accepted': bool(passed)})
        if passed:
            accepted.update(c['label'] for c in group)
    halo = max(1, round(glyph * .08))
    core=np.isin(labels,list(accepted)) if accepted else np.zeros(gray.shape,bool)
    dilated=ndi.binary_dilation(core,iterations=halo) if accepted else core
    weak=np.maximum(ndi.grey_closing(gray,size=31)-gray,0)>=.04
    protected_halo=dilated & ~core & weak
    mask=core | (dilated & ~weak)
    return mask, {'policy': 'filled_margin_disks_with_off_text_column_continuation',
                  'source_candidates': candidates, 'groups': groups, 'accepted_labels': sorted(accepted),
                  'minimum_similar_disks': 3, 'minimum_off_text_disks': 2,
                  'minimum_height_glyph_ratio': .7, 'minimum_height_px': 6,
                  'aspect_ratio_open_interval': [.65, 1.55], 'minimum_fill': .65,
                  'maximum_edge_distance_sizes': 2.5, 'maximum_relative_edge_delta': .9,
                  'height_ratio_open_interval': [.7, 1.4], 'spacing_relative_tolerance': .3,
                  'text_guard_px': guard, 'text_bodies_xyxy': bodies,
                  'text_union_xyxy': [float(left), float(top), float(right), float(bottom)],
                  'background_closing_size': closing, 'dark_contrast_threshold': .15,
                  'halo_px': halo,'strong_component_pixels':int(core.sum()),
                  'weak_nonobject_halo_pixels_preserved':int(protected_halo.sum()),
                  'halo_foreground_threshold':.04,'halo_background_closing_size':31}


def _gutter_context(gray, detector, paper, holes, paper_info, hole_info, glyph):
    if not paper_info.get('active') or not (holes.any() or paper.any()):
        return None
    page = _paper_union(gray.shape, paper_info['source_candidates'])
    edge_width = paper_info['padding_px'] + paper_info.get('component_halo_px', 1)
    edge = ndi.distance_transform_edt(page) + ndi.distance_transform_edt(~page) <= edge_width
    ink = np.maximum(ndi.grey_closing(gray, size=31) - gray, 0) > detector['contrast_threshold']
    return {'ink': ink, 'explained': paper | holes | edge,
            'chain_explained': paper | holes, 'paper': paper,
            'paper_edge_band_px': edge_width, 'margin_px': max(3., glyph * .5),
            'source_to_analysis_x_scale': gray.shape[1] / detector['analysis_shape'][1]}


def _slice_leading_gutter(crop, cleaned, box, index, detector, holes, context,
                          paper_info, protected):
    """Drop an evidenced nontext gutter only when its complete prefix is explained."""
    audit = {'accepted': False, 'reason': 'no_confident_paper_and_nontext_gutter_support',
             'candidate_source_cut_x': None, 'kept_chain_reviews': [],
             'trigger_sources': [], 'actual_paper_exterior_pixels_in_prefix': 0,
             'accepted_hole_pixels_left_of_cut': 0,
             'kept_chain_explanation_policy': 'actual_paper_or_accepted_hole_masks_only'}
    if context is None:
        return cleaned, 0, audit
    x0, y0, x1, y1 = box
    local_holes = holes[y0:y1, x0:x1]
    quantized = crop if crop.dtype == np.uint8 else np.rint(np.clip(crop, 0, 1) * 255).astype(np.uint8)
    visible = np.any(quantized != 255, axis=2) if crop.ndim == 3 else quantized != 255
    audit['accepted_hole_pixels_in_crop'] = int(np.count_nonzero(local_holes & visible))
    ink = context['ink'][y0:y1, x0:x1] & visible
    explained = context['explained'][y0:y1, x0:x1]
    chain_explained = context['chain_explained'][y0:y1, x0:x1]
    scale = context['source_to_analysis_x_scale']
    possible = []
    for chain_index, chain in enumerate(detector['rows'][index]['glyph_chain_support']):
        if not chain['kept']:
            continue
        left = (chain['x0'] + .5) * scale - .5
        right = (chain['x1'] + .5) * scale - .5
        a, b = max(0, int(np.floor(left)) - x0), min(x1-x0, int(np.ceil(right)) + 1 - x0)
        support = ink[:, a:b] if a < b else np.zeros((y1-y0, 0), bool)
        unknown = support & ~chain_explained[:, a:b] if a < b else support
        # A kept chain with visible but weak source evidence remains possible
        # text. No chain is discarded simply because it is short or isolated.
        weak_unknown = visible[:, a:b] & ~chain_explained[:, a:b] if a < b else support
        text = bool(unknown.any() or (not support.any() and weak_unknown.any()))
        if text:
            possible.append(float(left))
        audit['kept_chain_reviews'].append({'chain_index': chain_index,
                                           'source_x_bounds': [float(left), float(right)],
                                           'visible_ink_pixels': int(support.sum()),
                                           'unexplained_ink_pixels': int(unknown.sum()),
                                           'possible_text': text})
    if not possible:
        audit['reason'] = 'no_supported_text_chain'
        return cleaned, 0, audit
    cut = int(np.floor(min(possible) - context['margin_px']))
    trim = cut - x0
    audit.update(candidate_source_cut_x=cut, minimum_possible_text_chain_left=min(possible),
                 text_margin_px=context['margin_px'], paper_edge_band_px=context['paper_edge_band_px'],
                 foreground_threshold=detector['contrast_threshold'], background_closing_size=31)
    if trim <= 0 or trim >= crop.shape[1]:
        audit['reason'] = 'candidate_cut_outside_crop_interior'
        return cleaned, 0, audit
    if local_holes[:, trim:].any():
        audit['reason'] = 'accepted_hole_is_not_entirely_left_of_cut'
        return cleaned, 0, audit
    hole_support = int(np.count_nonzero(local_holes[:, :trim] & visible[:, :trim]))
    paper_support = int(np.count_nonzero(context['paper'][y0:y1, x0:cut] & visible[:, :trim]))
    triggers = (['accepted_hole_prefix'] if hole_support else []) + (['paper_exterior_prefix'] if paper_support else [])
    audit.update(trigger_sources=triggers, actual_paper_exterior_pixels_in_prefix=paper_support,
                 accepted_hole_pixels_left_of_cut=hole_support)
    if not triggers:
        audit['reason'] = 'no_nonwhite_hole_or_paper_exterior_support_in_discarded_prefix'
        return cleaned, 0, audit
    unknown = ink[:, :trim] & ~explained[:, :trim]
    audit.update(prefix_source_bbox_xyxy=[x0, y0, cut, y1],
                 prefix_unexplained_ink_pixels=int(unknown.sum()),
                 prefix_unknown_ink_rle=_rle(unknown),
                 accepted_hole_pixels_left_of_cut=hole_support)
    if unknown.any():
        audit['reason'] = 'unexplained_visible_prefix_ink'
        return cleaned, 0, audit
    crossings = [p['bbox_xyxy'] for p in paper_info.get('protected_crossing_components', [])]
    veto = []
    for target in protected + crossings:
        a, b, c, d = target
        if max(a, x0) < min(c, cut) and max(b, y0) < min(d, y1):
            veto.append(target)
    audit['protected_prefix_bboxes_xyxy'] = veto
    if veto:
        audit['reason'] = 'protected_crossing_or_split_prefix'
        return cleaned, 0, audit
    audit.update(accepted=True, reason='confirmed_nontext_gutter_before_all_supported_text')
    return cleaned[:, trim:].copy(), trim, audit


def clean_crops(image, guides, crops, isolation, detector):
    """Whiten supported clutter, then optionally slice a proved nontext gutter.

    Inputs are image-derived geometry/evidence only. Zero/single rows and weak
    evidence abstain; unavailable crops keep their slots. Slices copy source
    pixels without resampling, but change relative scale during OCR resizing.
    Diagnostics of the base extractor are read
    without modification and continue to describe the pre-cleanup extraction.
    """
    original = np.asarray(image)
    if (original.ndim not in (2, 3) or (original.ndim == 3 and original.shape[2] != 3)
            or min(original.shape[:2]) < 3 or not np.isfinite(original).all()
            or not (original.dtype == np.uint8 or np.issubdtype(original.dtype, np.floating))):
        raise ValueError('Expected a finite grayscale/RGB uint8 or normalized float image')
    normalized = original.astype(np.float32) / (255 if original.dtype == np.uint8 else 1)
    if normalized.min() < 0 or normalized.max() > 1:
        raise ValueError('Float image values must be in [0,1]')
    guides = np.asarray(guides, float).reshape(-1, 4, 2)
    if len(guides) != len(crops) or not np.isfinite(guides).all():
        raise ValueError('Crop slots and finite guides must agree')
    if isolation is not None and len(isolation['lines']) != len(crops):
        raise ValueError('Isolation slots and crops must agree')
    for crop in crops:
        if crop is None:
            continue
        values = np.asarray(crop)
        if (values.ndim != original.ndim or (values.ndim == 3 and values.shape[2] != 3)
                or min(values.shape[:2]) < 1 or not np.isfinite(values).all()
                or not (values.dtype == np.uint8 or np.issubdtype(values.dtype, np.floating))
                or (values.dtype != np.uint8 and (values.min() < 0 or values.max() > 1))):
            raise ValueError('Crops must retain finite normalized grayscale/RGB source channels')
    gray = normalized @ [.299, .587, .114] if normalized.ndim == 3 else normalized
    active = len(crops) >= 2 and isolation is not None
    paper = holes = np.zeros(gray.shape, bool)
    paper_info = {'active': False, 'reason': 'zero_single_or_bbox_fallback_abstention'}
    hole_info = {'accepted_labels': [], 'reason': 'zero_single_or_bbox_fallback_abstention'}
    protected = []
    if active:
        glyph = detector['typical_component_height'] * original.shape[0] / detector['analysis_shape'][0]
        bodies = _text_bodies(gray.shape, detector)
        if not bodies:
            active = False
            paper_info['reason'] = hole_info['reason'] = 'unsupported_text_body_abstention'
    if active:
        paper, paper_info = _paper_removal(gray, detector, glyph, bodies)
        holes, hole_info = _hole_removal(gray, detector, bodies, glyph)
        for audit in isolation.get('component_ownership', []):
            if audit['split']:
                x0, y0, x1, y1 = audit['bbox_xyxy']
                paper[y0:y1, x0:x1] = holes[y0:y1, x0:x1] = False
                protected.append(audit['bbox_xyxy'])
    context = _gutter_context(gray, detector, paper, holes, paper_info, hole_info, glyph) if active else None
    lines, output = [], []
    removed_union = np.zeros(gray.shape, bool)
    for index, crop in enumerate(crops):
        if isolation is not None:
            box = list(isolation['lines'][index]['bbox_xyxy'])
        else:
            p = guides[index]
            lo, hi = np.floor(p.min(0)).astype(int), np.ceil(p.max(0)).astype(int) + 1
            box = [int(lo[0]), int(lo[1]), int(hi[0]), int(hi[1])]
        if crop is None:
            output.append(None)
            lines.append({'line_index': index, 'source_bbox_xyxy': box, 'available': False,
                          'ocr_source_bbox_xyxy': box, 'left_trim_px': 0, 'output_shape': None,
                          'ocr_frame': 'base_whitened_crop', 'whitening_output_rgb_key': None,
                          'gutter_slice': {'accepted': False, 'reason': 'unavailable_crop'},
                          'input_rgb_key': None, 'output_rgb_key': None, 'removed_pixels': 0,
                          'actual_removed_mask_rle': None, 'removed_reason_masks': []})
            continue
        crop = np.asarray(crop)
        x0, y0, x1, y1 = box
        if crop.shape[:2] != (y1 - y0, x1 - x0) or min(x0, y0) < 0 or x1 > gray.shape[1] or y1 > gray.shape[0]:
            raise ValueError('Crop shape and unchanged source bbox must agree')
        quantized = crop if crop.dtype == np.uint8 else np.rint(np.clip(crop, 0, 1) * 255).astype(np.uint8)
        nonwhite = np.any(quantized != 255, axis=2) if crop.ndim == 3 else quantized != 255
        a = paper[y0:y1, x0:x1] & nonwhite
        b = holes[y0:y1, x0:x1] & nonwhite & ~a
        actual = a | b
        white = 255 if crop.dtype == np.uint8 else 1
        cleaned = np.where(actual[..., None], white, crop) if crop.ndim == 3 else np.where(actual, white, crop)
        whitening_key = _rgb_key(cleaned)
        final, trim, slice_info = _slice_leading_gutter(crop, cleaned, box, index, detector,
                                                      holes, context, paper_info, protected)
        output.append(final)
        removed_union[y0:y1, x0:x1] |= actual
        lines.append({'line_index': index, 'source_bbox_xyxy': box, 'available': True,
                      'crop_shape': list(crop.shape), 'input_rgb_key': _rgb_key(crop),
                      'output_rgb_key': _rgb_key(final), 'whitening_output_rgb_key': whitening_key,
                      'ocr_source_bbox_xyxy': [x0 + trim, y0, x1, y1],
                      'left_trim_px': trim, 'output_shape': list(final.shape),
                      'ocr_frame': 'source_grid_left_gutter_slice' if trim else 'base_whitened_crop',
                      'gutter_slice': slice_info, 'removed_pixels': int(actual.sum()),
                      'actual_removed_mask_rle': _rle(actual),
                      'removed_reason_masks': [
                          {'reason': reason, 'pixels': int(mask.sum()), 'mask_rle': _rle(mask)}
                          for reason, mask in [('outside_padded_paper', a), ('repeated_margin_punch_hole', b)]]})
    rgb = np.repeat(normalized[..., None], 3, axis=2) if normalized.ndim == 2 else normalized
    display = np.rint(np.clip(rgb, 0, 1) * 255).astype(np.uint8)
    display[removed_union] = np.rint(.35 * display[removed_union] + .65 * np.array([255, 0, 0])).astype(np.uint8)
    trimmed = sum(line['left_trim_px'] > 0 for line in lines)
    info = {'policy': POLICY_NAME, 'manual_inputs_used': False, 'resampled': False,
            'source_grid_policy': 'V5_whitening_in_base_frame_then_declared_axis_aligned_source_slice', 'row_count': len(crops),
            'same_crop_shapes_and_source_bboxes': trimmed == 0,
            'same_crop_slots_and_base_source_bboxes': True,
            'mask_coordinate_frame': 'source_bbox_xyxy and crop_shape describe the unchanged base frame',
            'ocr_coordinate_frame': 'ocr_source_bbox_xyxy and output_shape describe the actual OCR slice',
            'trimmed_line_count': trimmed,
            'ocr_relative_scaling_note': 'No pixel interpolation here; a smaller crop changes relative text scale in fixed-size OCR preprocessing.',
            'prefix_ink_limitation': 'Uses the existing image contrast threshold; arbitrary fainter unrecognized prefix ink is not guaranteed.',
            'base_isolation_diagnostics_unchanged': True,
            'active_multirow_review': active, 'paper_cleanup': paper_info, 'punch_holes': hole_info,
            'protected_split_component_bboxes_xyxy': protected, 'lines': lines,
            'removed_pixels_sum_over_crops': sum(d['removed_pixels'] for d in lines),
            'removed_source_union_pixels': int(removed_union.sum()),
            'removal_reason_overlap_pixels': 0, 'reason_priority': ['outside_padded_paper', 'repeated_margin_punch_hole']}
    return output, info, Image.fromarray(display)
