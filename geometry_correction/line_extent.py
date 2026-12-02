"""Conservative image-only extent recovery for already detected rows."""
import numpy as np
from scipy import ndimage as ndi, signal
from skimage.transform import hough_line

POLICY_NAME = 'row_owned_incremental_local_contrast_extent_v3'


def _long_rule_grid(binary, *, max_glyph_height):
    """Mask a long grid only after same-area three-by-three crossing evidence."""
    mask=np.asarray(binary,dtype=bool)
    height,width=mask.shape
    length=2*int(np.ceil(max_glyph_height))+1
    empty=np.zeros_like(mask)
    audit={'policy':'corroborated_long_rule_grid_v2','minimum_tracks_per_axis':3,
           'minimum_length_px':length,'maximum_glyph_height_px':float(max_glyph_height),
           'analysis_raster_tolerance_px':1,'removal_center_tolerance_px':1,
           'hough_angle_step_degrees':.5,'active':False,'candidate_connected_components':0,
           'direction_reviews':[],'tracks':[],'horizontal_tracks':[],
           'grid_intersections':[],'grid_witnesses':{'vertical_triplets':[],'horizontal_triplets':[]},
           'abstention_reason':None,'removed_foreground_pixels':0,'removed_axes':[]}
    def finish(removed):
        flat=removed.ravel();ends=np.flatnonzero(np.r_[True,flat[1:]!=flat[:-1],True])
        audit['removed_mask_rle']={'shape':list(removed.shape),
                                  'runs':[[int(b-a),int(flat[a])] for a,b in zip(ends[:-1],ends[1:])]}
        return removed,audit
    def abstain(reason):
        audit['abstention_reason']=reason
        return finish(empty)
    if height<length or width<length:
        return abstain('image_smaller_than_minimum_rule_length')
    labels,count=ndi.label(mask,structure=np.ones((3,3)))
    long=np.zeros(count+1,bool)
    for label,box in enumerate(ndi.find_objects(labels),1):
        if box is not None and box[0].stop-box[0].start>=length:
            long[label]=True
    audit['candidate_connected_components']=int(long.sum())
    if not long.any():return abstain('no_long_connected_foreground')
    eligible=long[labels]
    angles=np.deg2rad(np.arange(-10,10.01,.5))
    votes,_,_=hough_line(eligible,theta=np.pi/2+angles)
    best=None
    for index,angle in enumerate(angles):
        peaks,_=signal.find_peaks(votes[:,index],distance=3,height=length*.5)
        if len(peaks)<3:continue
        score=int(np.sort(votes[peaks,index])[-3:].sum())
        if best is None or score>best[0]:best=(score,float(angle))
    if best is None:return abstain('no_supported_horizontal_direction')
    _,angle=best
    audit['hough_angle_from_horizontal_degrees']=float(np.rad2deg(angle))
    analysis=ndi.binary_dilation(eligible,structure=np.ones((3,3)))
    steps=np.arange(length)
    transverse=np.rint(np.tan(angle)*(steps-(length-1)/2)).astype(int)
    transverse-=transverse.min()
    horizontal=np.zeros((int(transverse.max())+1,length),bool);horizontal[transverse,steps]=True
    transverse=np.rint(-np.tan(angle)*(steps-(length-1)/2)).astype(int)
    transverse-=transverse.min()
    vertical=np.zeros((length,int(transverse.max())+1),bool);vertical[steps,transverse]=True
    def tracks(footprint,axis):
        values,number=ndi.label(ndi.binary_opening(analysis,structure=footprint),structure=np.ones((3,3)))
        keep=np.zeros(number+1,bool);boxes={}
        for label,box in enumerate(ndi.find_objects(values),1):
            if box is not None and box[axis].stop-box[axis].start>=length:
                keep[label]=True;boxes[label]=[box[1].start,box[0].start,box[1].stop,box[0].stop]
        return np.where(keep[values],values,0),boxes
    horizontal_labels,horizontal_boxes=tracks(horizontal,1)
    audit['continuous_horizontal_track_count']=len(horizontal_boxes)
    if len(horizontal_boxes)<3:return abstain('fewer_than_three_continuous_horizontal_rules')
    vertical_labels,vertical_boxes=tracks(vertical,0)
    audit['continuous_vertical_track_count']=len(vertical_boxes)
    if len(vertical_boxes)<3:return abstain('fewer_than_three_continuous_vertical_rules')
    near_h=ndi.grey_dilation(horizontal_labels,size=(3,3))
    near_v=ndi.grey_dilation(vertical_labels,size=(3,3))
    crossing=eligible&(near_h>0)&(near_v>0)
    pairs,counts=np.unique(np.column_stack((near_v[crossing],near_h[crossing])),axis=0,return_counts=True)
    v_hits={v:set() for v in vertical_boxes};h_hits={h:set() for h in horizontal_boxes}
    for v,h in pairs:v_hits[int(v)].add(int(h));h_hits[int(h)].add(int(v))
    def members(links):
        candidates=[key for key,other in links.items() if len(other)>=3]
        left,right,witnesses=set(),set(),[]
        for a in candidates:
            if a in left:continue
            found=False
            for b in candidates:
                if a==b:continue
                common=links[a]&links[b]
                if len(common)<3:continue
                for c in candidates:
                    if c in (a,b):continue
                    shared=common&links[c]
                    if len(shared)>=3:
                        left.update((a,b,c));right.update(shared)
                        witnesses.append({'track_labels':[a,b,c],'crossed_labels':sorted(shared)[:3]})
                        found=True;break
                if found:break
        return left,right,witnesses
    grid_v,grid_h,v_witnesses=members(v_hits)
    other_h,other_v,h_witnesses=members(h_hits)
    grid_h|=other_h;grid_v|=other_v
    if len(grid_h)<3 or len(grid_v)<3:return abstain('no_local_three_by_three_crossing')
    removed=eligible&(np.isin(near_h,list(grid_h))|np.isin(near_v,list(grid_v)))
    audit.update(active=True,angle_from_vertical_degrees=-float(np.rad2deg(angle)),
                 tracks=[vertical_boxes[v] for v in sorted(grid_v)],
                 horizontal_tracks=[horizontal_boxes[h] for h in sorted(grid_h)],
                 grid_intersections=[{'vertical_label':int(v),'horizontal_label':int(h),'foreground_pixels':int(n)}
                                     for (v,h),n in zip(pairs,counts) if int(v) in grid_v and int(h) in grid_h],
                 grid_witnesses={'vertical_triplets':v_witnesses,'horizontal_triplets':h_witnesses},
                 removed_foreground_pixels=int(removed.sum()),removed_axes=['horizontal','vertical'])
    audit['direction_reviews']=[{'angle_from_horizontal_degrees':float(np.rad2deg(angle)),
                                 'vertical_tracks':len(grid_v),'horizontal_tracks':len(grid_h)}]
    return finish(removed)


def _traces(quads):
    slopes = (quads[:, 1, 1] - quads[:, 0, 1]) / (quads[:, 1, 0] - quads[:, 0, 0])
    lower = (quads[:, 2, 1] - quads[:, 3, 1]) / (quads[:, 2, 0] - quads[:, 3, 0])
    return slopes, quads[:, 0, 1] - slopes * quads[:, 0, 0], lower, quads[:, 3, 1] - lower * quads[:, 3, 0]


def extend_line_extents(image, quads, *, typical_height=None, allowed_mask=None):
    """Return expanded quads and JSON diagnostics without changing row count.

    Image, quads and optional boolean paper/nontext support mask use the SAME
    pixel-center grid (normally the detector's analysis grid). No resize,
    rotation, ink editing, reference text or expected row count is involved.
    The mask must describe allowed image regions, not centroid-inlier letters:
    those inliers are precisely what can omit a valid leading/trailing word.
    """
    values = np.asarray(image)
    if values.ndim not in (2, 3) or (values.ndim == 3 and values.shape[2] != 3) or min(values.shape[:2]) < 3:
        raise ValueError('Expected grayscale HxW or RGB HxWx3 image')
    if not (values.dtype == np.uint8 or np.issubdtype(values.dtype, np.floating)) or not np.isfinite(values).all():
        raise ValueError('Expected finite uint8 or normalized float image')
    if np.issubdtype(values.dtype, np.floating) and (values.min() < 0 or values.max() > 1):
        raise ValueError('Float image must be in [0,1]')
    gray = values.astype(np.float32) / (255 if values.dtype == np.uint8 else 1)
    if gray.ndim == 3:
        gray = gray @ [.299, .587, .114]
    h, w = gray.shape
    allowed = np.ones((h, w), bool) if allowed_mask is None else np.asarray(allowed_mask)
    if allowed.shape != (h, w) or allowed.dtype != np.bool_:
        raise ValueError('allowed_mask must be a boolean image-grid mask')
    original = np.asarray(quads, dtype=float)
    if original.size == 0:
        original = np.empty((0, 4, 2), float)
    if original.ndim != 3 or original.shape[1:] != (4, 2) or not np.isfinite(original).all():
        raise ValueError('Expected finite Nx4x2 TL/TR/BR/BL quads')
    if np.any(original < 0) or np.any(original[:, :, 0] > w - 1) or np.any(original[:, :, 1] > h - 1):
        raise ValueError('Quads must lie inside the image')
    if np.any(original[:, 1, 0] <= original[:, 0, 0]) or np.any(original[:, 2, 0] <= original[:, 3, 0]):
        raise ValueError('Quad top and bottom edges must run left to right')
    result = original.copy()
    audit = {'policy': POLICY_NAME, 'resampled': False, 'row_count': len(original),
             'allowed_mask_used': allowed_mask is not None, 'lines': [], 'rejected_components': {},
             'component_selection_order': 'stable_label_scan_with_reachable_passes',
             'component_brightness_policy': {'absolute_background_minimum': None,
                                           'foreground_evidence': 'local_contrast_then_shape_and_row_ownership'}}
    if not len(original):
        return result, audit
    top_m, top_b, bottom_m, bottom_b = _traces(original)
    center_m, center_b = (top_m + bottom_m) / 2, (top_b + bottom_b) / 2
    endpoints = np.array([original[:, :, 0].min(), original[:, :, 0].max()])
    heights = (bottom_m - top_m)[:, None] * endpoints + (bottom_b - top_b)[:, None]
    centers = center_m[:, None] * endpoints + center_b[:, None]
    if np.any(heights <= 0) or np.any(np.diff(centers, axis=0) <= 0):
        raise ValueError('Expected positive-height, ordered row guides')
    scale = float(typical_height) if typical_height is not None else float(np.median(heights) * .65)
    if not np.isfinite(scale) or scale <= 0 or scale > min(h, w):
        raise ValueError('typical_height must be finite, positive and image-scale')
    scale = max(2., scale)
    padding = max(1, round(scale * .12))
    reach, gap = scale * 6, scale * 2.5
    if len(original) > 1:
        spaces = np.diff(centers, axis=0).mean(axis=1)
        row_spacing = np.r_[spaces[0], np.minimum(spaces[:-1], spaces[1:]), spaces[-1]]
    else:
        row_spacing = np.array([max(scale * 3, float(heights.max()) * 1.5)])
    audit.update(character_scale_px=scale, padding_px=padding, maximum_growth_px=reach, maximum_gap_px=gap)
    background = ndi.grey_closing(gray, size=max(15, round(scale * 1.5)) | 1)
    contrast = np.maximum(background - gray, 0)
    threshold = max(.04, float(np.percentile(contrast[allowed], 99)) * .30) if allowed.any() else .04
    ink = (contrast > threshold) & allowed
    ruling = np.zeros_like(ink)
    length = min(w, max(31, round(scale * 3)))
    dx = np.arange(length)
    for angle in np.arange(-8, 8.01, 2):
        dy = np.rint(np.tan(np.deg2rad(angle)) * (dx - (length - 1) / 2)).astype(int)
        dy -= dy.min()
        footprint = np.zeros((int(dy.max()) + 1, length), bool)
        footprint[dy, dx] = True
        ruling |= ndi.binary_opening(ink, structure=footprint)
    grid_mask,grid_audit=_long_rule_grid(
        ink,max_glyph_height=max(45.,h*.045,scale*2.5))
    ruling|=grid_mask
    audit['grid_ruling']=grid_audit
    ink &= ~ruling
    labels, _ = ndi.label(ink, structure=np.ones((3, 3)))
    candidates = [[] for _ in original]
    rejected = audit['rejected_components']
    for label, region in enumerate(ndi.find_objects(labels), 1):
        if region is None:
            continue
        yy, xx = np.where(labels[region] == label)
        xx += region[1].start
        yy += region[0].start
        ch, cw, area = region[0].stop - region[0].start, region[1].stop - region[1].start, len(xx)
        reason = None
        if region[0].start == 0 or region[0].stop == h or region[1].start == 0 or region[1].stop == w:
            reason = 'frame_touching_fragment'
        elif area < max(4, (scale * .08) ** 2) or ch < max(2, scale * .12):
            reason = 'tiny_or_thin'
        elif cw > max(scale * 8, ch * 12):
            reason = 'wide_rule_or_joined_clutter'
        elif min(ch, cw) > max(4, scale * .18) and area / (ch * cw) > .75:
            reason = 'solid_nontext'
        if reason is not None:
            rejected[reason] = rejected.get(reason, 0) + 1
            continue
        owners = np.abs(center_m[:, None] * xx + center_b[:, None] - yy).argmin(axis=0)
        counts = np.bincount(owners, minlength=len(original))
        row = int(counts.argmax())
        fraction = float(counts[row] / area)
        distance = np.abs(center_m[row] * xx + center_b[row] - yy)
        if fraction < .80 or ch > min(scale * 2.5, row_spacing[row] * 1.2) or np.median(distance) > row_spacing[row] * .60:
            key = 'ambiguous_or_multirow'
            rejected[key] = rejected.get(key, 0) + 1
            continue
        candidates[row].append({'label': label, 'x0': int(xx.min()), 'x1': int(xx.max()),
                                'top_delta': float(np.min(yy - (top_m[row] * xx + top_b[row]))),
                                'bottom_delta': float(np.max(yy - (bottom_m[row] * xx + bottom_b[row]))),
                                'pixels': area, 'ownership_fraction': fraction})
    for i, poly in enumerate(original):
        left, right = float(poly[:, 0].min()), float(poly[:, 0].max())
        lo, hi = left, right
        pending, chosen, capped, refused = candidates[i].copy(), [], [], []
        proposed = poly.copy()

        def envelope(components):
            low = max(0., left - reach, min(left, min(c['x0'] for c in components) - padding))
            high = min(w - 1., right + reach, max(right, max(c['x1'] for c in components) + padding))
            up = max(0., padding - min(c['top_delta'] for c in components))
            down = max(0., max(c['bottom_delta'] for c in components) + padding)
            quad = np.array([[low, top_m[i] * low + top_b[i] - up], [high, top_m[i] * high + top_b[i] - up],
                             [high, bottom_m[i] * high + bottom_b[i] + down], [low, bottom_m[i] * low + bottom_b[i] + down]])
            quad[:, 1] = np.clip(quad[:, 1], 0, h - 1)
            return quad

        def refusal(quad):
            tm, tb, bm, bb = (a[0] for a in _traces(quad[None]))
            contains = np.all(poly[:, 1] >= tm * poly[:, 0] + tb - 1e-7) and np.all(poly[:, 1] <= bm * poly[:, 0] + bb + 1e-7)
            if not contains:
                return 'frame_clip_would_shrink_original'
            if max(quad[3, 1] - quad[0, 1], quad[2, 1] - quad[1, 1]) > max(float(heights[i].max()), row_spacing[i] * 1.5):
                return 'vertical_envelope_exceeds_row_corridor'
            return None

        while pending:
            changed = False
            for component in pending.copy():
                if component['x0'] < left - reach or component['x1'] > right + reach:
                    capped.append(component['label'])
                    refused.append(dict(component, reason='maximum_horizontal_growth_exceeded'))
                    pending.remove(component)
                elif component['x1'] >= lo - gap and component['x0'] <= hi + gap:
                    pending.remove(component)
                    trial = envelope(chosen + [component])
                    reason = refusal(trial)
                    if reason is not None:
                        refused.append(dict(component, reason=reason))
                    else:
                        # Unsafe neighbors must not cancel or bridge a safe prefix.
                        chosen.append(component)
                        proposed = trial
                        lo, hi = min(lo, component['x0']), max(hi, component['x1'])
                        changed = True
            if not changed:
                break
        entry = {'line_index': i, 'original_quad': poly.tolist(), 'accepted_components': chosen,
                 'rejected_expansion_components': refused,
                 'growth_capped_component_labels': capped, 'unreachable_component_count': len(pending),
                 'unreachable_component_labels': [c['label'] for c in pending],
                 'refusal': refused[-1]['reason'] if refused and not chosen else None}
        if chosen:
            result[i] = proposed
        audit['lines'].append(entry)

    def refuse_row(row, reason):
        result[row] = original[row]
        entry = audit['lines'][row]
        entry['rejected_expansion_components'].extend(dict(c, reason=reason) for c in entry['accepted_components'])
        entry['accepted_components'] = []
        entry['refusal'] = reason

    # Refuse conflicting expansions rather than changing row ordering or count.
    for _ in range(len(result)):
        tm, tb, bm, bb = _traces(result)
        xs = np.array([result[:, :, 0].min(), result[:, :, 0].max()])
        new_centers = ((tm + bm)[:, None] * xs + (tb + bb)[:, None]) / 2
        conflicts = np.flatnonzero(np.any(np.diff(new_centers, axis=0) <= 0, axis=1))
        if not len(conflicts):
            break
        for row in np.unique(np.r_[conflicts, conflicts + 1]):
            refuse_row(row, 'expansion_would_cross_row_centers')
    tm, tb, bm, bb = _traces(result)
    xs = np.array([result[:, :, 0].min(), result[:, :, 0].max()])
    final_centers = ((tm + bm)[:, None] * xs + (tb + bb)[:, None]) / 2
    if np.any(np.diff(final_centers, axis=0) <= 0):
        # Another row's wider ROI can expose an extrapolated crossing elsewhere.
        result = original.copy()
        for row in range(len(result)):
            refuse_row(row, 'expanded_union_exposes_crossing_row_centers')
    for i, entry in enumerate(audit['lines']):
        entry['expanded_quad'] = result[i].tolist()
        entry['changed'] = bool(not np.array_equal(original[i], result[i]))
    audit.update(contrast_threshold=threshold, ruling_pixels_removed=int(ruling.sum()),
                 changed_rows=sum(line['changed'] for line in audit['lines']))
    return result, audit
