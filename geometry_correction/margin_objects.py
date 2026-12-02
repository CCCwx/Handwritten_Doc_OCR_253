"""Certified repeated margin objects, independent of proposed row unions.

The returned conservative mask describes complete bounded hole footprints.
Separate row-review fields explain physical disks and observed terminal lobes;
those fields never authorize whitening, slicing or deleting a margin network.
"""
import hashlib
import numpy as np
from scipy import ndimage as ndi
from skimage.transform import resize

from .paper_domain import independent_text_evidence, _rle
from .margin_lobes import observed_terminal_lobes


def _normalized_key(values):
    values=np.ascontiguousarray(values,dtype=np.float32)
    return hashlib.sha256(str(values.shape).encode()+str(values.dtype).encode()+values.tobytes()).hexdigest()


def _result(mask, audit):
    review=audit['independent_text_review']
    audit['independent_dense_text_source_mask_rle']=_rle(review.pop('_dense_source_mask',np.zeros_like(mask)))
    audit['independent_text_source_mask_rle']=_rle(review.pop('_all_source_mask',np.zeros_like(mask)))
    protection=audit.pop('_protection',np.zeros_like(mask))
    protection=ndi.binary_dilation(protection,iterations=1) if protection.any() else protection
    accepted=[]
    for component in audit['accepted_components']:
        a,b,c,d=component['footprint_bbox_xyxy']
        if (mask[b:d,a:c] & protection[b:d,a:c]).any():
            mask[b:d,a:c]=False
            audit['rejected_components'].append(dict(component,reason='complete_component_protected_by_shared_weak_graph'))
        elif mask[b:d,a:c].any():accepted.append(component)
    audit['accepted_components']=accepted
    audit['mask_rle'] = _rle(mask)
    audit['protected_source_mask_rle']=_rle(protection)
    audit['protected_component_bboxes_xyxy']=[
        [box[1].start,box[0].start,box[1].stop,box[0].stop]
        for box in ndi.find_objects(ndi.label(protection,structure=np.ones((3,3)))[0]) if box is not None]
    audit['row_review_object_mask_rle']=_rle(audit.pop('_row_objects',np.zeros_like(mask)))
    audit['row_review_writing_protection_rle']=_rle(audit.pop('_row_writing',np.zeros_like(mask)))
    audit['row_review_object_authorization']='whole_candidate_review_only'
    audit.setdefault('row_review_object_reviews',[])
    audit.setdefault('row_review_terminal_columns',[])
    if audit['reason']=='certified_repeated_margin_holes' and not mask.any():audit['reason']='all_objects_protected_by_source_components'
    return mask, audit


def _independent_bodies(gray, excluded=None):
    factor = min(1., 600 / max(gray.shape))
    shape = tuple(max(3, round(n * factor)) for n in gray.shape)
    analysis = gray
    if excluded is not None:
        background = ndi.grey_closing(gray, size=max(31, 2*round(min(gray.shape)*.04)+1))
        analysis = np.where(excluded, background, gray)
    small = resize(analysis, shape, anti_aliasing=True, preserve_range=True) if shape != gray.shape else analysis
    chains, review = independent_text_evidence(small)
    scale = np.asarray(gray.shape)[::-1] / np.asarray(shape)[::-1]
    boxes = [];points_mask = np.zeros(shape, bool);all_points=np.zeros(shape,bool);chain_reviews=[]
    for chain in chains:
        box = np.asarray(chain['box'], float)
        source_box = [max(0, int(np.floor(box[0] * scale[0])) - 2),
                      max(0, int(np.floor(box[1] * scale[1])) - 2),
                      min(gray.shape[1], int(np.ceil(box[2] * scale[0])) + 2),
                      min(gray.shape[0], int(np.ceil(box[3] * scale[1])) + 2)]
        dense = (len(chain['components']) >= 6 and box[2]-box[0] >= 8*chain['typical_height']
                 and box[3]-box[1] <= 3*chain['typical_height'])
        if dense:boxes.append(source_box)
        if dense:
            for component in chain['components']:
                x, y = component['points'].T;points_mask[y, x] = True
        for component in chain['components']:
            x,y=component['points'].T;all_points[y,x]=True
        chain_reviews.append(dict(source_bbox_xyxy=source_box, components=len(chain['components']),
                                  dense_off_text_core=bool(dense)))
    protection = resize(points_mask, gray.shape, order=0, preserve_range=True, anti_aliasing=False).astype(bool)
    protection = ndi.binary_dilation(protection, iterations=1)
    all_protection=resize(all_points,gray.shape,order=0,preserve_range=True,anti_aliasing=False).astype(bool)
    all_protection=ndi.binary_dilation(all_protection,iterations=1)
    review.update(analysis_shape=list(shape), source_shape=list(gray.shape), chain_reviews=chain_reviews,
                  core_rule='six_components_eight_glyph_span_three_glyph_height; far_graph_uses_dense_points; local_compact_weak_veto_has_no_chain_count')
    review.update(_dense_source_mask=protection,_all_source_mask=all_protection,source_point_halo_px=1)
    return boxes, protection, review


def _row_review_evidence(gray, labels, weak_labels, audit, certified, dense):
    """Explain physical disks to row review without granting cleanup authority.

    A disk attached to an uncertain margin network is still a physical disk.
    Actual writing, including a short neighboring word or a faint thin appendage,
    instead vetoes its complete review footprint. No network outside a footprint
    is ever labeled as a disk, and this mask is never consumed by whitening.
    """
    h,w=gray.shape
    objects=np.zeros_like(gray,bool);writing=np.zeros_like(objects)
    all_points=audit['independent_text_review'].get('_all_source_mask',np.zeros_like(objects))
    weak_regions=ndi.find_objects(weak_labels)
    review=[];terminals=[]
    def consider(footprint,item,diameter,corridor):
        dilation=max(1,round(diameter*.08))
        padded=ndi.binary_dilation(footprint,iterations=dilation)
        # One source cell of conservative text-veto uncertainty. This never
        # enlarges the physical object explanation or a whitening mask.
        vicinity=ndi.binary_dilation(footprint,iterations=max(3,round(diameter*.4))+1)
        # Recognized compact text remains a local witness; only dense paragraph
        # points may turn a remote whole-frame graph into writing evidence.
        actual=dense & ~padded
        reason=None;positive=np.zeros_like(objects)
        if (vicinity & all_points & ~padded).any():
            reason='nearby_independent_writing';positive|=all_points & vicinity
        touching={int(z) for z in np.unique(weak_labels[footprint])}-{0}
        if item.get('label'):
            own={int(z) for z in np.unique(weak_labels[labels==item['label']])}-{0}
        else:
            strong,counts=np.unique(labels[footprint],return_counts=True)
            strong_counts=[(int(n),int(z)) for z,n in zip(strong,counts) if z]
            dominant=max(strong_counts)[1] if strong_counts else None
            own=({int(z) for z in np.unique(weak_labels[footprint & (labels==dominant)])}-{0}
                 if dominant is not None else set())
        for label in touching:
            region=weak_regions[label-1];by,bx=region;cc=weak_labels[region]==label
            ch,cw=by.stop-by.start,bx.stop-bx.start
            original_compact=(ch<=max(45,h*.06) and cw<=w*.25 and cw<=max(16,ch*10))
            outside_column=cc & ((np.arange(bx.start,bx.stop)[None,:]<corridor[0])
                                 | (np.arange(bx.start,bx.stop)[None,:]>=corridor[1]))
            branches,_=ndi.label(outside_column,structure=np.ones((3,3)))
            horizontal_branch=False
            for box in ndi.find_objects(branches):
                if box is None:continue
                py,px=box;ph,pw=py.stop-py.start,px.stop-px.start
                if 3<=ph<=max(45,h*.06) and pw>=4*ph:
                    horizontal_branch=True;break
            if (cc & actual[region]).any():
                reason='whole_weak_graph_touches_dense_writing';positive[region]|=cc
            elif (ch>=3 and ch<=max(45,h*.06) and cw>=4*ch) or horizontal_branch:
                reason='wide_horizontal_possible_weak_writing';positive[region]|=cc
            elif label not in own:
                compact=(ch<=max(45,h*.06) and cw<=w*.25 and cw<=max(16,ch*10))
                if compact:
                    reason='separate_weak_glyph_or_dot_in_physical_footprint';positive[region]|=cc
            else:
                rest=cc & ~padded[region]
                branches,_=ndi.label(rest,structure=np.ones((3,3)))
                for part,box in enumerate(ndi.find_objects(branches),1):
                    if box is None:continue
                    py,px=box;ph,pw=py.stop-py.start,px.stop-px.start
                    # A broad paper-edge fragment is uncertainty, not evidence
                    # of writing. A bounded thin I/stroke or tiny dot is kept.
                    thin=(3<=ph<=max(45,h*.06) and pw<=max(3,diameter*.35))
                    # Cutting a padded disk out of a frame network can leave
                    # single cells. Their original component was not a dot.
                    dot=(ph<=3 and pw<=3 and original_compact)
                    if thin or dot:
                        piece=branches==part
                        known_disk=any((piece & (labels[region]==s['label'])).any()
                                       for group,_ in certified for s in group if s['label']!=item.get('label'))
                        if not known_disk:
                            reason='thin_weak_appendage_or_dot';positive[region]|=piece
        nearby={int(z) for z in np.unique(weak_labels[vicinity])}-{0}-own
        for label in nearby:
            region=weak_regions[label-1];by,bx=region;ch,cw=by.stop-by.start,bx.stop-bx.start
            cc=weak_labels[region]==label
            area=int(cc.sum())
            compact=(ch>=3 and ch<=max(45,h*.06) and cw<=w*.25 and cw<=max(16,ch*10) and area>=3)
            original_dot=ch<=3 and cw<=3 and area>=3
            if compact or original_dot:
                reason='nearby_unassociated_compact_glyph';positive[region]|=cc
        accepted=reason is None
        if accepted:objects[:]|=footprint
        else:
            writing[:]|=positive|footprint
        review.append(dict(item,accepted=accepted,reason=reason or 'certified_physical_margin_disk',
                           authorization='whole_candidate_review_only',footprint_pixels=int(footprint.sum())))
    for group,column in certified:
        diameter=float(np.median([max(c['height'],c['width']) for c in group]))
        corridor=[min(c['bbox_xyxy'][0] for c in group)-.65*diameter,
                  max(c['bbox_xyxy'][2] for c in group)+.65*diameter]
        for component in group:
            x0,y0,x1,y1=component['bbox_xyxy'];cx,cy=component['center']
            diameter=float(max(component['height'],component['width']))
            a,b=max(0,x0-1),max(0,y0-1);c,d=min(w,x1+1),min(h,y1+1)
            yy,xx=np.ogrid[b:d,a:c]
            footprint=np.zeros_like(objects)
            footprint[b:d,a:c]=((xx-cx)/(component['width']/2+1))**2+((yy-cy)/(component['height']/2+1))**2<=1
            footprint|=labels==component['label']
            consider(footprint,dict(label=component['label'],kind='certified_strong_filled_seed',
                                   bbox_xyxy=component['bbox_xyxy']),diameter,corridor)
    # Earlier stable stretches cannot start a new continuation through later
    # already-certified stretches on the same side. Only the observed terminal
    # stretch may seed this one-direction physical-lobe observer.
    for side in (0,1):
        candidates=[(group,column) for group,column in certified if group[0]['side']==side]
        if not candidates:continue
        group,column=max(candidates,key=lambda pair:pair[0][-1]['center'][1])
        terminal_mask,terminal=observed_terminal_lobes(gray,group,column['spacing_px'])
        terminals.append(terminal)
        if not terminal_mask.any():continue
        diameter=float(np.median([max(c['height'],c['width']) for c in group]))
        corridor=[min(c['bbox_xyxy'][0] for c in group)-.65*diameter,
                  max(c['bbox_xyxy'][2] for c in group)+.65*diameter]
        for lobe in terminal['observed_lobes']:
            rx,ry=lobe.get('radius_xy',terminal['radius_xy'])
            a,b,c,d=lobe['footprint_bbox_xyxy'];cx,cy=lobe['center_xy']
            yy,xx=np.ogrid[b:d,a:c];footprint=np.zeros_like(objects)
            footprint[b:d,a:c]=((xx-cx)/rx)**2+((yy-cy)/ry)**2<=1
            consider(footprint,dict(kind='observed_terminal_lobe',bbox_xyxy=[a,b,c,d],
                center_xy=[cx,cy],inner_annulus_contrast=lobe['inner_annulus_contrast'],
                inner_dark_fraction=lobe['inner_dark_fraction']),float(2*max(rx,ry)),corridor)
    objects[writing]=False
    audit.update(_row_objects=objects,_row_writing=writing,
                 row_review_object_reviews=review,row_review_terminal_columns=terminals,
                 row_review_excludes_cleanup_only_uncertainty=True)


def margin_object_evidence(image):
    """Return a source-grid bool hole mask and JSON-safe image-only evidence.

Strong filled disks certify a column, with at least two disks beyond independently
recognized text. Missing/partial disks require a bounded internal slot in that
same column. No detector guides, filenames, reference counts or OCR are accepted.
    """
    values = np.asarray(image)
    if (values.ndim not in (2, 3) or (values.ndim == 3 and values.shape[2] != 3)
            or min(values.shape[:2]) < 3 or not np.isfinite(values).all()
            or not (values.dtype == np.uint8 or np.issubdtype(values.dtype, np.floating))):
        raise ValueError('Expected finite grayscale/RGB uint8 or normalized float')
    values = values.astype(np.float32) / (255 if values.dtype == np.uint8 else 1)
    if values.min() < 0 or values.max() > 1:raise ValueError('Expected normalized pixels')
    gray = values @ [.299, .587, .114] if values.ndim == 3 else values
    quantized=np.rint(values*255).astype(np.uint8)
    if quantized.ndim==2:quantized=np.repeat(quantized[...,None],3,axis=2)
    source_key=hashlib.sha256(str(quantized.shape).encode()+quantized.tobytes()).hexdigest()
    h, w = gray.shape
    mask = np.zeros(gray.shape, bool)
    closing = max(31, 2 * round(min(gray.shape) * .04) + 1)
    residual = ndi.grey_closing(gray, size=closing) - gray
    labels, _ = ndi.label(residual > .15, structure=np.ones((3, 3)))
    components = [];clipped=[]
    regions = ndi.find_objects(labels)
    for label, box in enumerate(regions, 1):
        if box is None:continue
        by, bx = box;ch, cw = by.stop-by.start, bx.stop-bx.start
        if not (max(6, min(h, w)*.007) <= ch <= min(h, w)*.10 and .65 < cw/ch < 1.55):continue
        area = int(np.count_nonzero(labels[box] == label))
        cx, cy = (bx.start+bx.stop-1)/2, (by.start+by.stop-1)/2
        if min(cx, w-1-cx) > w*.18:continue
        if min(by.start,bx.start)==0 or by.stop==h or bx.stop==w:
            clipped.append([bx.start,by.start,bx.stop,by.stop]);continue
        components.append(dict(label=label, bbox_xyxy=[bx.start, by.start, bx.stop, by.stop],
                               center=[cx, cy], height=ch, width=cw, pixels=area,
                               fill=area/(ch*cw), side=0 if cx < w/2 else 1))
    audit = dict(policy='filled_seed_columns_with_role_separated_row_objects_v2', source_shape=[h, w],
                 source_rgb_key=source_key, source_float32_key=_normalized_key(values),clipped_components_rejected=clipped,
                 mask_coordinate_frame='source_pixels', independent_text_coordinate_frame='source_half_open_xyxy',
                 minimum_seed_fill=.65, strong_contrast_threshold=.15, background_closing_size=closing,
                 minimum_strong_seeds=3, minimum_off_text_seeds=2,
                 maximum_frame_distance_width_fraction=.18, partials_require_internal_certified_slot=True,
                 independent_text_review={}, independent_text_body_boxes_xyxy=[],
                 seed_candidates=components, column_reviews=[], accepted_columns=[],
                 accepted_components=[], rejected_components=[], reason=None)
    seeds = [c for c in components if c['fill'] >= .65]
    if len(seeds) < 3:audit['reason']='insufficient_strong_filled_seeds';return _result(mask, audit)
    bodies, protected, text = _independent_bodies(gray)
    audit.update(independent_text_review=text, independent_text_body_boxes_xyxy=bodies)
    if not bodies:audit['reason']='no_independent_text_core';return _result(mask, audit)
    def conflict(c):
        x0, y0, x1, y1 = c['bbox_xyxy']
        return bool(protected[y0:y1, x0:x1].any())
    def joined_to_text(label):
        region = regions[label-1]
        return bool((protected[region] & (labels[region] == label)).any())
    top, bottom = min(b[1] for b in bodies), max(b[3] for b in bodies)
    guard = max(3., np.median([b[3]-b[1] for b in bodies])*.15)
    groups = []
    for seed in sorted(seeds, key=lambda c:c['center'][1]):
        nearby = [g for g in groups if seed['side'] == g[-1]['side']
                  and .7 < seed['height']/np.median([c['height'] for c in g]) < 1.4
                  and .7*max(seed['height'], g[-1]['height']) < seed['center'][1]-g[-1]['center'][1] <= 6*max(seed['height'], g[-1]['height'])
                  and abs(seed['center'][0]-g[-1]['center'][0]) <= max(seed['width'], g[-1]['width'])*1.2]
        if nearby:max(nearby,key=len).append(seed)
        else:groups.append([seed])
    # Perspective pitch can change beyond the written region. Certify only
    # continuous stable stretches; one irregular gap must not veto every hole.
    stable=[];audit['pitch_partition_events']=[]
    for group in groups:
        stretch=[]
        for seed in group:
            proposed=stretch+[seed];gaps=np.diff([c['center'][1] for c in proposed])
            pitch=float(np.percentile(gaps,25)) if len(gaps) else 0.
            regular=bool(pitch>0 and np.all(abs(gaps/pitch-np.maximum(1,np.rint(gaps/pitch)))<=.3))
            if len(stretch)>=3 and not regular:
                stable.append(stretch)
                audit['pitch_partition_events'].append(dict(before_label=seed['label'],reason='new_gap_not_consistent_with_current_continuous_pitch'))
                stretch=[seed]
            else:stretch=proposed
        if stretch:stable.append(stretch)
    groups=stable
    certified=[]
    for group in groups:
        gaps = np.diff([c['center'][1] for c in group])
        spacing = float(np.percentile(gaps, 25)) if len(gaps) else 0.
        regular = bool(spacing > 0 and np.all(abs(gaps/spacing-np.maximum(1, np.rint(gaps/spacing))) <= .3))
        off = [c['label'] for c in group if c['bbox_xyxy'][3] < top-guard or c['bbox_xyxy'][1] > bottom+guard]
        passed = len(group) >= 3 and len(off) >= 2 and regular
        column = dict(seed_labels=[c['label'] for c in group], spacing_px=spacing,
                      regular_spacing=regular, off_text_seed_labels=off,
                      independent_text_y_span=[top, bottom], text_guard_px=float(guard), accepted=bool(passed),
                      reason=('certified' if passed else 'insufficient_seeds' if len(group)<3 else
                              'insufficient_independent_off_text_continuation' if len(off)<2 else 'irregular_spacing'))
        audit['column_reviews'].append(column)
        if not passed:continue
        audit['accepted_columns'].append(column)
        certified.append((group, column))
    if not certified:audit['reason']='no_certified_column_or_text_conflict';return _result(mask,audit)
    excluded = np.isin(labels, [c['label'] for group,_ in certified for c in group])
    excluded = ndi.binary_dilation(excluded, iterations=2)
    bodies, protected, text = _independent_bodies(gray, excluded)
    audit.update(independent_text_review=text, independent_text_body_boxes_xyxy=bodies,
                 text_analysis_excluded_only_certified_seed_labels=[c['label'] for group,_ in certified for c in group])
    if not bodies:audit['reason']='no_independent_text_after_seed_exclusion';return _result(mask,audit)
    # Keep the full original low-contrast graph, including components too wide
    # to qualify as compact text witnesses. A faint bridge must veto a hole.
    weak_residual = ndi.grey_closing(gray, size=31) - gray
    weak_labels, _ = ndi.label(weak_residual >= .04, structure=np.ones((3,3)))
    weak_regions = ndi.find_objects(weak_labels)
    audit.update(whole_source_weak_component_threshold=.04, whole_source_weak_background_closing_size=31,
                 weak_ruling_below_threshold_does_not_connect_objects=True)
    protection=np.zeros_like(mask);audit['_protection']=protection
    def protect_component(label, weak=()):
        protection[:] |= labels==label
        for item in weak:protection[:] |= weak_labels==item
    for group,column in certified:
        spacing=column['spacing_px']
        diameter=float(np.median([max(z['height'],z['width']) for z in group]))
        corridor=[max(0,min(z['bbox_xyxy'][0] for z in group)-diameter*.65),
                  min(w,max(z['bbox_xyxy'][2] for z in group)+diameter*.65)]
        column['weak_network_source_x_corridor']=corridor
        seed_weak={z['label']:{int(n) for n in np.unique(weak_labels[labels==z['label']])}-{0} for z in group}
        proposed = [(c, 'strong_filled_seed') for c in group]
        for first, second in zip(group, group[1:]):
            missing = round((second['center'][1]-first['center'][1])/spacing)-1
            if not 1 <= missing <= 2:continue
            for slot in range(1, missing+1):
                ratio = slot/(missing+1)
                center = np.array(first['center'])*(1-ratio)+np.array(second['center'])*ratio
                diameter = max(first['height'], first['width'], second['height'], second['width'])
                near = [c for c in components if c['label'] not in column['seed_labels']
                        and np.linalg.norm(np.asarray(c['center'])-center) <= diameter*.3
                        and .7 < c['height']/((first['height']+second['height'])/2) < 1.4
                        and c['fill'] >= .25]
                if len(near) == 1:
                    partial=dict(near[0], certified_center_xy=center.tolist(),
                                 certified_size_xy=[(first['width']+second['width'])/2,
                                                    (first['height']+second['height'])/2])
                    proposed.append((partial, 'partial_in_certified_column'))
                else:
                    x, y = np.rint(center).astype(int)
                    label = int(labels[y, x])
                    if label and joined_to_text(label):
                        by, bx = regions[label-1]
                        audit['rejected_components'].append(dict(label=label,
                            bbox_xyxy=[bx.start, by.start, bx.stop, by.stop],
                            reason='intersects_independent_text', kind='partial_in_certified_column'))
                        protect_component(label,set(np.unique(weak_labels[labels==label]))-{0})
        for component, kind in proposed:
            x0, y0, x1, y1 = component['bbox_xyxy']
            halo = max(1, round(min(component['height'], component['width'])*.08))
            cx,cy=component.get('certified_center_xy',[(x0+x1-1)/2,(y0+y1-1)/2])
            cw,ch=component.get('certified_size_xy',[x1-x0,y1-y0])
            a,b=max(0,int(np.floor(cx-cw/2-halo))),max(0,int(np.floor(cy-ch/2-halo)))
            c,d=min(w,int(np.ceil(cx+cw/2+halo))+1),min(h,int(np.ceil(cy+ch/2+halo))+1)
            item = dict(component, kind=kind, footprint_bbox_xyxy=[a, b, c, d])
            # A bridge into writing is never clipped to make a hole candidate.
            local = labels[b:d, a:c]
            touching = {int(z) for z in np.unique(local)}-{0}
            yy, xx = np.ogrid[b:d, a:c]
            footprint = ((xx-cx)/(cw/2+halo))**2+((yy-cy)/(ch/2+halo))**2 <= 1
            if not (a<=x0 and b<=y0 and x1<=c and y1<=d):
                audit['rejected_components'].append(dict(item,reason='component_exceeds_certified_footprint'));protect_component(component['label']);continue
            footprint |= ndi.binary_dilation(labels[b:d,a:c]==component['label'],iterations=halo)
            full_footprint=np.zeros(gray.shape,bool);full_footprint[b:d,a:c]=footprint
            padded_footprint=ndi.binary_dilation(full_footprint,iterations=1)
            text_outside=protected & ~padded_footprint
            joined=[]
            for label in touching:
                region=regions[label-1]
                if (text_outside[region] & (labels[region]==label)).any():joined.append(label)
            if joined:
                audit['rejected_components'].append(dict(item, reason='intersects_independent_text'))
                protect_component(component['label'],set(np.unique(weak_labels[labels==component['label']]))-{0});continue
            own={int(z) for z in np.unique(weak_labels[labels==component['label']])}-{0}
            touching={int(z) for z in np.unique(weak_labels[b:d,a:c][footprint])}-{0}
            veto=[];local_appendage_protection={}
            for label in touching:
                region=weak_regions[label-1];cc=weak_labels[region]==label
                by,bx=region;wh,ww=by.stop-by.start,bx.stop-bx.start
                compact=(wh>=3 and wh<=max(45,h*.06) and ww<=w*.25 and ww<=max(16,wh*10))
                tiny=wh<=3 and ww<=3
                horizontal_body=wh>=3 and wh<=max(45,h*.06) and ww>=4*wh
                if (cc & text_outside[region]).any():
                    veto.append((label,'whole_weak_component_connected_to_text',True))
                elif label not in own:
                    positive=bool(compact or tiny or horizontal_body)
                    veto.append((label,'unexplained_weak_component_in_footprint' if positive else
                                 'uncertain_nontext_network_overlaps_footprint',positive))
                elif (cc & ~padded_footprint[region]).any():
                    anchors=[z for z,weak in seed_weak.items() if label in weak]
                    confined=(bx.start>=corridor[0] and bx.stop<=corridor[1])
                    vertical=wh>=max(3*diameter,3*ww)
                    network=bool(confined and vertical and len(anchors)>=2)
                    if not network:
                        veto.append((label,'unrecognized_horizontal_weak_body' if horizontal_body else
                                     'uncertain_weak_network_leaves_certified_column',bool(horizontal_body)))
                    rest=cc & ~padded_footprint[region]
                    branches,count=ndi.label(rest,structure=np.ones((3,3)))
                    for part,box in enumerate(ndi.find_objects(branches),1):
                        if box is None:continue
                        part_y,part_x=box;ph,pw=part_y.stop-part_y.start,part_x.stop-part_x.start
                        area=int(np.count_nonzero(branches[box]==part))
                        if (ph>=3 and ph<=max(45,h*.06) and pw<=w*.25
                                and pw<=max(16,ph*10) and area>=3):
                            global_box=(slice(by.start+box[0].start,by.start+box[0].stop),
                                        slice(bx.start+box[1].start,bx.start+box[1].stop))
                            known=any((labels[global_box]==z['label']).any() for z in group
                                      if z['label']!=component['label'])
                            if not (network and known):
                                local=(cc & padded_footprint[region]).copy()
                                local[box] |= branches[box]==part
                                local_appendage_protection[label]=(region,local)
                                veto.append((label,'compact_weak_appendage_crosses_footprint',True));break
                    if network and not any(z==label for z,_,_ in veto):
                        item.setdefault('certified_weak_networks',[]).append(dict(label=label,
                            bbox_xyxy=[bx.start,by.start,bx.stop,by.stop],seed_labels=anchors,
                            reason='whole_vertical_network_confined_to_certified_column_without_text_contact'))
            if veto:
                positive=[z for z,_,writing in veto if writing]
                whole={z for z,r,writing in veto if writing and r!='compact_weak_appendage_crosses_footprint'}
                audit['rejected_components'].append(dict(item,reason=veto[0][1],
                    writing_protection_propagated=bool(positive),
                    weak_component_vetoes=[dict(label=z,reason=r,positive_writing_or_local_glyph=writing,
                        propagation_scope=('whole_original_weak_component' if z in whole else
                                           'complete_local_appendage_and_object_overlap' if writing else
                                           'abstention_only_no_legacy_text_claim')) for z,r,writing in veto]))
                if positive:
                    protect_component(component['label'],whole)
                    for z in set(positive)-whole:
                        region,local=local_appendage_protection[z]
                        protection[region] |= local
                continue
            near=max(3,round(max(component['height'],component['width'])*.4))
            vicinity=ndi.binary_dilation(full_footprint,iterations=near)
            if (vicinity & text_outside).any():
                audit['rejected_components'].append(dict(item,reason='nearby_independent_text_component'));protect_component(component['label']);continue
            nearby=[]
            for label in {int(z) for z in np.unique(weak_labels[vicinity])}-{0}-own:
                region=weak_regions[label-1];by,bx=region;ch,cw=by.stop-by.start,bx.stop-bx.start
                area=int(np.count_nonzero(weak_labels[region]==label))
                compact=(ch>=3 and ch<=max(45,h*.06) and cw<=w*.25
                         and cw<=max(16,ch*10) and area>=3)
                if compact:nearby.append(label)
            if nearby:
                audit['rejected_components'].append(dict(item,reason='nearby_unassociated_weak_component',
                    weak_component_vetoes=[dict(label=z,reason='compact_weak_neighbor_does_not_require_a_four_component_chain') for z in nearby]))
                protect_component(component['label'],nearby);continue
            mask[b:d, a:c] |= footprint
            audit['accepted_components'].append(item)
    _row_review_evidence(gray,labels,weak_labels,audit,certified,protected)
    audit['reason']='certified_repeated_margin_holes' if mask.any() else 'no_certified_column_or_text_conflict'
    return _result(mask, audit)
