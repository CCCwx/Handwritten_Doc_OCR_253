"""Review V2 row candidates against independent paper and texture evidence.

Only whole unsupported background candidates are rejected. Retained guides are
the original source-coordinate V2 guides, and no RGB pixels are changed.
"""
import copy

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from skimage.transform import resize

from . import automatic_lines_v2
from .paper_domain import candidate_mask, compact_text_components
from .margin_objects import margin_object_evidence

POLICY_NAME = 'automatic_bounded_margin_row_review_v5'


def _paper_mask(shape, candidates, scale):
    mask = np.zeros(shape, bool)
    for candidate in candidates:
        if 'raster_mask_rle' in candidate:
            mask |= candidate_mask(shape, candidate)
            mask |= candidate_mask(shape, {
                'raster_mask_rle': candidate['crossing_text_protection_rle']})
            continue
        canvas = Image.new('1', (shape[1], shape[0]))
        points = (np.asarray(candidate['corners_xy']) + .5) * scale - .5
        ImageDraw.Draw(canvas).polygon([tuple(p) for p in points], fill=1)
        mask |= np.asarray(canvas, bool)
    return mask


def _recognized_text_bounds(shape, candidates):
    """Conservatively map independent chain pixel-support bounds to this grid."""
    boxes = []
    for candidate_index, candidate in enumerate(candidates):
        coverage = candidate.get('full_text_coverage', {})
        reviews = coverage.get('chain_reviews')
        if ('raster_mask_rle' not in candidate or not coverage.get('passed')
                or not isinstance(reviews, list) or not reviews):
            return [], False
        source_shape = candidate['raster_mask_rle']['shape']
        scale = np.asarray(shape)[::-1] / np.asarray(source_shape)[::-1]
        for chain_index, chain in enumerate(reviews):
            bounds = np.asarray(chain['bbox_xyxy'], dtype=float)
            if (bounds.shape != (4,) or not np.isfinite(bounds).all()
                    or np.any(bounds[2:] <= bounds[:2])):
                return [], False
            # xyxy is half-open on the raster pixel-center grid. Include the
            # whole pixel support, rather than shrinking a crossing glyph.
            mapped = bounds * np.tile(scale, 2) - .5
            boxes.append({'candidate_index': candidate_index, 'chain_index': chain_index,
                          'evidence': chain.get('evidence'),
                          'analysis_bbox_xyxy': mapped.tolist()})
    return boxes, bool(candidates)


def _boundary_continuations(gray,foreground,whole,explanation,boundary,directions,text_mask):
    """Explain a complete small edge remainder only at a certified junction."""
    result=np.zeros(gray.shape,bool);reviews=[]
    if not boundary.any() or not text_mask.any():return result,reviews
    labels,_=ndi.label(foreground,structure=np.ones((3,3)))
    edge_ids=set(np.unique(labels[boundary]))-{0};distance=ndi.distance_transform_edt(~boundary)
    unknown,n=ndi.label(whole&foreground&~explanation,structure=np.ones((3,3)))
    ty,tx=np.nonzero(text_mask);text=np.column_stack([tx,ty])
    for label,box in enumerate(ndi.find_objects(unknown),1):
        if box is None:continue
        local=unknown[box]==label;ys,xs=np.nonzero(local);x=xs+box[1].start;y=ys+box[0].start
        if len(x)<3:continue
        parent=set(np.unique(labels[y,x]))-{0}
        if not parent or not parent<=edge_ids or distance[y,x].min()>3:continue
        points=np.column_stack([x,y]);origin=points.mean(0);accepted=False;measurement=None
        for direction in directions:
            direction=np.array(direction,float,copy=True);direction/=np.linalg.norm(direction)
            for tangent in (direction,np.array([-direction[1],direction[0]])):
                normal=np.array([-tangent[1],tangent[0]])
                midpoint=((points@normal).min()+(points@normal).max())/2
                line_origin=origin+(midpoint-origin@normal)*normal
                if np.median((text-line_origin)@normal)<0:normal=-normal
                across=abs((points-line_origin)@normal);along=(points-line_origin)@tangent
                axis_span=np.ptp(along)+np.abs(tangent).sum()
                if across.max()>3 or axis_span<3 or ((text-line_origin)@normal).min()<0:continue
                sample=line_origin+np.linspace(along.min(),along.max(),max(5,min(20,len(x))))[:,None]*tangent
                bands=[];valid=np.ones(len(sample),bool)
                for sign in (1,-1):
                    values=[]
                    for offset in (3,5,8):
                        q=sample+sign*offset*normal
                        valid&=(q[:,0]>=0)&(q[:,0]<gray.shape[1])&(q[:,1]>=0)&(q[:,1]<gray.shape[0])
                        values.append(ndi.map_coordinates(gray,[q[:,1],q[:,0]],order=1,mode='nearest'))
                    bands.append(np.median(values,axis=0))
                delta=bands[0]-bands[1]
                supported=float((delta[valid]>=.015).mean()) if valid.any() else 0.
                measurement={'bbox_xyxy':[box[1].start,box[0].start,box[1].stop,box[0].stop],
                             'pixels':len(x),'pixel_support_axis_span_px':float(axis_span),'maximum_axis_residual_px':float(across.max()),
                             'broad_transition':float(np.median(delta[valid])) if valid.any() else None,
                             'supported_fraction':supported,'original_component_labels':sorted(int(k) for k in parent)}
                if valid.sum()>=5 and supported>=.7:
                    result[y,x]=True;accepted=True;break
            if accepted:break
        if measurement is not None:reviews.append(dict(measurement,accepted=accepted))
    return result,reviews


def _verified_global_boundary(shape,page,scale):
    """Reuse measured accepted-paper edges, without enlarging paper support."""
    canvas=Image.new('1',(shape[1],shape[0]));pen=ImageDraw.Draw(canvas);directions=[]
    if page['status']!='paper_supported':return np.asarray(canvas,bool),directions
    selected=page['selected']
    if 'raster_mask_rle' in selected:
        grid=selected['raster_mask_rle']['shape'];mapping=np.asarray(shape)[::-1]/np.asarray(grid)[::-1]
        edges=[np.asarray(r['edge_xy']) for r in page.get('raster_domain_review',{}).get('long_edge_reviews',[])
               if r.get('supported') and not r.get('same_physical_edge_already_counted')]
    else:
        corners=np.asarray(selected['corners_xy']);contrasts=selected.get('broad_side_contrast',[])
        edges=[np.array([a,b]) for (a,b),contrast in zip(zip(corners,np.roll(corners,-1,axis=0)),contrasts) if contrast>=.015]
        mapping=scale
    if len(edges)<2:return np.asarray(canvas,bool),directions
    for edge in edges:
        points=(edge+.5)*mapping-.5
        pen.line([tuple(p) for p in points],fill=1,width=1);directions.append(points[1]-points[0])
    mask=ndi.distance_transform_edt(~np.asarray(canvas,bool))<=max(1.,max(shape)/600)
    return mask,directions


def _object_neutralized_residual(source_gray, objects, point_shape):
    """Analysis-only antialias witness; never returned as source/crop pixels."""
    neutral=np.where(objects,ndi.grey_closing(source_gray,size=31),source_gray)
    small=resize(neutral,point_shape,anti_aliasing=True,preserve_range=True) if neutral.shape!=tuple(point_shape) else neutral
    size=max(5,2*round(max(point_shape)/100)+1)
    return ndi.median_filter(small,size=size)-small


def _compact_object_priority(points, objects, output_shape, *, neutralized_residual=None, protected=None):
    """Compare original compact ink points on their own pixel-center grid.

    Lifting a point to a larger raster replicates its cell onto nearby paper.
    Those replicated cell corners are not additional measured ink points.
    """
    mapped=resize(objects,points.shape,order=0,anti_aliasing=False,preserve_range=True).astype(bool) if objects.shape!=points.shape else objects
    labels,_=ndi.label(points,structure=np.ones((3,3)))
    protected_labels=set()
    if protected is not None and protected.any():
        lifted=resize(labels,protected.shape,order=0,anti_aliasing=False,preserve_range=True).astype(int) if labels.shape!=protected.shape else labels
        protected_labels={int(label) for label in np.unique(lifted[protected])}-{0}
    unresolved=np.zeros(points.shape,bool);reviews=[]
    for label,box in enumerate(ndi.find_objects(labels),1):
        if box is None:continue
        component=labels[box]==label
        covered=int(np.count_nonzero(mapped[box]&component));pixels=int(component.sum())
        geometric=covered==pixels
        remaining=int(np.count_nonzero(neutralized_residual[box][component]>=.04)) if neutralized_residual is not None else None
        counterfactual=not geometric and remaining==0 and label not in protected_labels
        explained=geometric or counterfactual
        if not explained:unresolved[box]|=component
        reviews.append({'original_compact_component_index':label,
                        'original_grid_shape':list(points.shape),'original_compact_ink_points':pixels,
                        'object_covered_ink_points':covered,'mapping':'source_objects_to_original_point_grid_pixel_centers',
                        'geometric_point_coverage_complete':geometric,
                        'after_object_neutralization_points_at_existing_04_floor':remaining,
                        'actual_source_writing_protection_intersection':label in protected_labels,
                        'explained_only_by_certified_object_antialias':counterfactual,
                        'entire_original_compact_component_explained_by_objects':explained})
    veto=resize(unresolved,output_shape,order=0,anti_aliasing=False,preserve_range=True).astype(bool) if unresolved.shape!=tuple(output_shape) else unresolved
    if veto.any():veto=ndi.binary_dilation(veto,iterations=1)
    return veto,reviews


def _review_candidates(gray, details, *, margin_objects=None, source_gray=None):
    """Measure candidate bands; paper evidence only removes clear outside ink."""
    height, width = gray.shape
    original_shape = np.asarray(details['image_shape'][:2])
    scale = np.array([width, height]) / original_shape[::-1]
    page = details['page_support']
    confident = page['status'] == 'paper_supported'
    if confident:
        candidates = [page['selected']]
    else:
        candidates = [p for p in page['candidates']
                      if not p['border_contact'] and p['region_fit'] >= .8
                      and p['supported_sides'] >= 2]
        unique = {}
        for candidate in candidates:
            unique.setdefault(tuple(np.asarray(candidate['corners_xy']).ravel()), candidate)
        candidates = list(unique.values())
    core = _paper_mask(gray.shape, candidates, scale)
    text_bounds, text_review_available = _recognized_text_bounds(gray.shape, candidates)
    raster_evidence = confident and bool(candidates) and all('raster_mask_rle' in p for p in candidates)
    local=page.get('raster_domain_review',{}).get('local_exterior_evidence')
    local_available=bool(local and local.get('authorization')=='whole_candidate_review_only'
                         and local.get('full_text_coverage',{}).get('passed'))
    local_masks={};local_bounds=[]
    if local_available:
        local_bounds,local_available=_recognized_text_bounds(gray.shape,[local])
        for name in ('certified_exterior_rle','certified_boundary_rle','independent_compact_text_veto_rle','crossing_text_protection_rle'):
            local_masks[name]=candidate_mask(gray.shape,{'raster_mask_rle':local[name]})
    line_exterior=np.zeros(gray.shape,bool)
    if local_available and local.get('verified_line_exterior_rle'):
        region=candidate_mask(gray.shape,{'raster_mask_rle':local['verified_line_exterior_rle']})
        labels,_=ndi.label(region,structure=np.ones((3,3)))
        frame=set(np.unique(np.r_[labels[0],labels[-1],labels[:,0],labels[:,-1]]))-{0}
        line_exterior=np.isin(labels,list(frame))
    object_mask=np.zeros(gray.shape,bool);object_audit={}
    if margin_objects is not None:
        source_objects,object_audit=margin_objects
        object_mask=resize(source_objects,gray.shape,order=0,anti_aliasing=False,preserve_range=True).astype(bool) if source_objects.shape!=gray.shape else source_objects
    review_role=object_audit.get('row_review_object_authorization')=='whole_candidate_review_only'
    if review_role and object_audit.get('row_review_object_mask_rle'):
        object_mask=candidate_mask(gray.shape,{'raster_mask_rle':object_audit['row_review_object_mask_rle']})
    object_protection=np.zeros(gray.shape,bool)
    protection_key='row_review_writing_protection_rle' if review_role and object_audit.get('row_review_writing_protection_rle') else 'protected_source_mask_rle'
    if object_audit.get(protection_key):object_protection=candidate_mask(gray.shape,{'raster_mask_rle':object_audit[protection_key]})
    global_boundary,global_directions=_verified_global_boundary(gray.shape,page,scale)
    global_available=bool(confident and object_mask.any() and global_boundary.any())
    global_crossing=np.zeros(gray.shape,bool)
    if confident and page['selected'].get('crossing_text_protection_rle'):
        global_crossing=candidate_mask(gray.shape,{'raster_mask_rle':page['selected']['crossing_text_protection_rle']})
    compact_points=None;compact_native=None
    if local_available:
        compact_rle=local.get('independent_compact_text_points_rle',local['independent_compact_text_veto_rle'])
        compact_native=candidate_mask(compact_rle['shape'],{'raster_mask_rle':compact_rle})
        compact_points=resize(compact_native,gray.shape,order=0,anti_aliasing=False,preserve_range=True).astype(bool) if compact_native.shape!=gray.shape else compact_native
    elif global_available:
        factor=min(1.,600/max(gray.shape));small_shape=tuple(round(n*factor) for n in gray.shape)
        small=resize(gray,small_shape,anti_aliasing=True,preserve_range=True) if small_shape!=gray.shape else gray
        points,_=compact_text_components(small)
        compact_native=points
        compact_points=resize(points,gray.shape,order=0,anti_aliasing=False,preserve_range=True).astype(bool) if small_shape!=gray.shape else points

    background = ndi.grey_closing(gray, size=31)
    contrast = np.maximum(background - gray, 0)
    connected_text=np.zeros(gray.shape,bool);anchors=np.zeros(gray.shape,bool);protected_labels=[]
    if local_available or global_available:
        dense_rle=(object_audit.get('independent_dense_text_source_mask_rle') if object_audit.get('independent_text_review') else (local.get('independent_dense_text_support_rle') if local else None))
        anchors=candidate_mask(gray.shape,{'raster_mask_rle':dense_rle}) if dense_rle else np.zeros(gray.shape,bool)
        if not anchors.any():local_available=False;global_available=False
        weak_labels,_=ndi.label(contrast>=.04,structure=np.ones((3,3)))
        protected_labels=sorted(int(label) for label in set(np.unique(weak_labels[anchors]))-{0})
        connected_text=np.isin(weak_labels,protected_labels)
    source_compact_veto=local_masks.get('independent_compact_text_veto_rle',compact_points if compact_points is not None else np.zeros(gray.shape,bool)).copy()
    compact_object_reviews=[]
    if (local_available or global_available) and object_mask.any():
        neutralized_residual=None
        if review_role and object_audit.get('row_review_object_mask_rle'):
            actual_gray=gray if source_gray is None else source_gray
            source_mask=candidate_mask(actual_gray.shape,{'raster_mask_rle':object_audit['row_review_object_mask_rle']})
            neutralized_residual=_object_neutralized_residual(actual_gray,source_mask,compact_native.shape)
        protected=object_protection|connected_text|global_crossing|local_masks.get('crossing_text_protection_rle',False)
        source_compact_veto,compact_object_reviews=_compact_object_priority(compact_native,object_mask,gray.shape,
            neutralized_residual=neutralized_residual,protected=protected)

    slope = np.tan(np.deg2rad(details['analysis_angle_degrees']))
    half_height = details['typical_component_height'] * .6
    minimum_review_span = max(20., 4 * details['typical_component_height'])
    yy, xx = np.indices(gray.shape)
    local_directions=[];all_text_mask=np.zeros(gray.shape,bool)
    if local_available:
        source_grid=local['raster_mask_rle']['shape'];mapping=np.asarray(gray.shape)[::-1]/np.asarray(source_grid)[::-1]
        for edge in local.get('local_margin_line_reviews',[]):
            if edge['accepted']:
                points=(np.asarray(edge.get('verified_continuation_edge_xy',edge['edge_xy']))+.5)*mapping-.5
                local_directions.append(points[1]-points[0])
        if local.get('recognized_text_support_rle'):
            all_text_mask=candidate_mask(gray.shape,{'raster_mask_rle':local['recognized_text_support_rle']})
        else:all_text_mask=connected_text
    elif global_available:
        local_directions=global_directions;all_text_mask=anchors
    margin_boundary=local_masks['certified_boundary_rle'] if local_available else global_boundary
    local_scatter=[]
    for box in local_bounds:
        x0,y0,x1,y1=box['analysis_bbox_xyxy'];x0,x1=max(0,int(np.floor(x0))),min(width,int(np.ceil(x1)))
        y0,y1=max(0,int(np.floor(y0))),min(height,int(np.ceil(y1)))
        if x1>x0 and y1>y0:local_scatter.append(float(background[y0:y1,x0:x1].std()))
    local_background_scale=float(np.median(local_scatter)) if local_scatter else None
    measured = []
    for index, row in enumerate(details['rows']):
        chains = [c for c in row['glyph_chain_support'] if c['kept']]
        left, right = min(c['x0'] for c in chains), max(c['x1'] for c in chains)
        center = row['analysis_line_center_y'] + slope * (xx - (width - 1) / 2)
        band = (abs(yy - center) <= half_height) & (xx >= left) & (xx < right)
        ink = band & (contrast > details['contrast_threshold'])
        pixels = int(ink.sum())
        overlaps = []
        for box_index, box in enumerate(text_bounds):
            x0, y0, x1, y1 = box['analysis_bbox_xyxy']
            low, high = max(left - .5, x0), min(right - .5, x1)
            if low > high:
                continue
            centers = row['analysis_line_center_y'] + slope * (np.array([low, high]) - (width - 1) / 2)
            if y0 <= centers.max() + half_height and y1 >= centers.min() - half_height:
                overlaps.append(box_index)
        canvas=Image.new('1',(width,height));quad=(np.asarray(row['source_quad'])+.5)*scale-.5
        ImageDraw.Draw(canvas).polygon([tuple(p) for p in quad],fill=1);whole=np.asarray(canvas,bool)
        whole_ink=whole&(contrast>details['contrast_threshold'])
        body_overlap=[]
        for box_index,box in enumerate(local_bounds):
            x0,y0,x1,y1=box['analysis_bbox_xyxy'];xa,xb=max(0,int(np.floor(x0))),min(width,int(np.ceil(x1)))
            ya,yb=max(0,int(np.floor(y0))),min(height,int(np.ceil(y1)))
            if whole[ya:yb,xa:xb].any():body_overlap.append(box_index)
        dense_conflict=bool((whole&anchors).any())
        writing_conflict=bool((whole&object_protection).any())
        explanation=object_mask.copy()
        compact_conflict=False
        if local_available:
            explanation|=local_masks['certified_exterior_rle']|local_masks['certified_boundary_rle']|line_exterior
            compact_conflict=bool((whole&(source_compact_veto|local_masks['crossing_text_protection_rle']|connected_text|object_protection)).any())
        elif global_available:
            explanation|=~core|global_boundary
            compact_conflict=bool((whole&(source_compact_veto|connected_text|object_protection|global_crossing)).any())
        continuation=np.zeros(gray.shape,bool);continuation_review=[]
        if (local_available or global_available) and not body_overlap and not dense_conflict:
            continuation,continuation_review=_boundary_continuations(gray,contrast>details['contrast_threshold'],whole,
                explanation,margin_boundary,local_directions,all_text_mask)
            explanation|=continuation
        unknown_labels,unknown_count=ndi.label(whole_ink&~explanation,structure=np.ones((3,3)))
        unknown_sizes=np.bincount(unknown_labels.ravel())[1:]
        local_review={'available':bool(local_available or global_available),'global_paper_object_review':bool(global_available),'authorization':'whole_candidate_review_only',
                      'whole_foreground_pixels':int(whole_ink.sum()),'certified_object_foreground_pixels':int((whole_ink&object_mask).sum()),
                      'dense_text_support_intersection':dense_conflict,'shared_writing_protection_conflict':writing_conflict,'unexplained_components_minimum3px':int((unknown_sizes>=3).sum()),
                      'unexplained_foreground_pixels':int((whole_ink&~explanation).sum()),
                      'independent_text_overlap_indices':body_overlap,'compact_or_crossing_text_conflict':compact_conflict,
                      'independent_background_std_median':local_background_scale,'local_boundary_continuations':continuation_review}
        measured.append({
            'candidate_index': index, 'original_source_quad': row['source_quad'],
            'analysis_x_bounds': [left, right], 'analysis_band_half_height': half_height,
            'band_foreground_pixels': pixels,
            'paper_interior_foreground_fraction': float(core[ink].mean()) if pixels else None,
            'band_background_std': float(background[band].std()) if band.any() else 0.,
            'bounded_margin_review':local_review,
            'mixed_boundary_review': {
                'raster_evidence_available': bool(raster_evidence),
                'independent_text_review_available': bool(text_review_available),
                'independent_text_overlap_indices': overlaps,
                'candidate_span_px': float(right-left),
                'minimum_review_span_px': float(minimum_review_span),
                'long_candidate': bool(right-left >= minimum_review_span),
            },
        })
    supported = [m for m in measured if m['band_foreground_pixels'] >= 12
                 and m['paper_interior_foreground_fraction'] >= .7]
    supported_fraction = len(supported) / len(measured) if measured else 0.
    texture_scale = float(np.median([m['band_background_std'] for m in supported])) if supported else None
    # Bad page candidates can exclude genuine leading rows. Independent row
    # agreement is required even when the original broad support was accepted.
    reliable = len(supported) >= 3 and supported_fraction >= .6
    fallback_reliable = (not confident and len(candidates) >= 2
                         and len(supported) >= 4 and supported_fraction >= .8)
    for item in measured:
        outside = (item['band_foreground_pixels'] >= 12
                   and item['paper_interior_foreground_fraction'] <= .1)
        texture_outlier = (texture_scale is not None
                           and item['band_background_std'] >= max(.06, texture_scale * 3))
        reject = outside and ((confident and reliable)
                              or (fallback_reliable and texture_outlier))
        mixed = item['mixed_boundary_review']
        majority_outside = (item['band_foreground_pixels'] >= 12
                            and item['paper_interior_foreground_fraction'] < .5)
        reject_mixed = (not outside and raster_evidence and reliable and text_review_available
                        and mixed['long_candidate'] and majority_outside and texture_outlier
                        and not mixed['independent_text_overlap_indices'])
        mixed.update(majority_foreground_outside_paper=bool(majority_outside),
                     texture_outlier=bool(texture_outlier), rejected=bool(reject_mixed))
        item.update(accepted=not reject, texture_outlier=bool(texture_outlier),
                    reason=('foreground_outside_confident_paper_interior' if confident else
                            'outside_all_plausible_papers_and_texture_outlier') if reject else
                           'retained_without_sufficient_independent_background_evidence')
        bounded=item['bounded_margin_review']
        background_evidence=(local_background_scale is not None and item['band_background_std']>=max(.015,3*local_background_scale))
        reject_local=(local_available and mixed['long_candidate'] and item['band_foreground_pixels']>=12
                      and background_evidence and bounded['whole_foreground_pixels']>=12
                      and bounded['unexplained_components_minimum3px']==0
                      and not bounded['independent_text_overlap_indices']
                      and not bounded['compact_or_crossing_text_conflict'])
        reject_objects=(global_available and mixed['long_candidate'] and bounded['certified_object_foreground_pixels']>=3
                        and bounded['whole_foreground_pixels']>=12 and bounded['unexplained_components_minimum3px']==0
                        and not bounded['dense_text_support_intersection'] and not bounded['compact_or_crossing_text_conflict'])
        bounded.update(background_variation_supported=bool(background_evidence),rejected=bool(reject_local or reject_objects))
        if reject_local:item.update(accepted=False,reason='fully_explained_by_bounded_margin_evidence')
        if reject_objects:item.update(accepted=False,reason='fully_explained_by_certified_margin_objects_and_paper_edges')
        if reject_mixed:
            item.update(accepted=False, reason='mixed_paper_boundary_texture_without_independent_text')
        # ROW-only evidence constrains the new reviewers; it does not reverse
        # the independently established V9 paper policy.
        if bounded['shared_writing_protection_conflict'] and not reject and not reject_mixed:
            item.update(accepted=True,reason='protected_complete_source_writing_component')
            bounded['rejected']=False
    return measured, {
        'policy': ('raster_paper_core_or_independently_protected_text_v1'
                   if any('raster_mask_rle' in p for p in candidates) else
                   'undilated_paper_interior_with_candidate_row_agreement_v1'),
        'confident_page_support': confident, 'paper_candidate_count': len(candidates),
        'paper_candidates': candidates, 'minimum_region_fit_for_fallback': .8,
        'minimum_supported_sides_for_fallback': 2,
        'minimum_band_foreground_pixels': 12, 'outside_maximum_interior_fraction': .1,
        'supported_minimum_interior_fraction': .7, 'supported_row_count': len(supported),
        'supported_row_fraction': supported_fraction,
        'minimum_supported_rows_confident': 3, 'minimum_supported_fraction_confident': .6,
        'minimum_paper_candidates_fallback': 2, 'minimum_supported_rows_fallback': 4,
        'minimum_supported_fraction_fallback': .8,
        'fallback_minimum_background_std': .06, 'fallback_background_std_multiplier': 3.,
        'supported_background_std_median': texture_scale,
        'confident_row_agreement': bool(reliable), 'fallback_row_agreement': bool(fallback_reliable),
        'foreground_threshold': details['contrast_threshold'], 'background_closing_size': 31,
        'mixed_boundary_guard': 'long_majority_outside_texture_without_independent_chain_v1',
        'mixed_boundary_outside_fraction_boundary': .5,
        'mixed_boundary_minimum_span_px': float(minimum_review_span),
        'independent_text_review_available': bool(text_review_available),
        'independent_text_chain_bounds': text_bounds,
        'text_bbox_mapping': 'half_open_raster_pixel_support_bounds_scaled_to_analysis_edges',
        'band_half_height_glyph_ratio': .6, 'paper_padding_px': 0,
        'local_exterior_candidate_review_only':bool(local_available),
        'global_paper_margin_object_review_only':bool(global_available),
        'local_exterior_background_std_median':local_background_scale,
        'margin_objects':object_audit,
        'compact_object_component_priority':compact_object_reviews,
        'whole_source_weak_graph':{'dense_core_available':bool(local_available or global_available),'threshold':.04,'background_closing_size':31,'protected_labels':protected_labels,
                                   'rule':'complete source-analysis CC touching independent dense text core; all local compact text remains protected' },
        'manual_inputs_used': False, 'source_pixels_changed': False,
    }


def propose_guides(image):
    """Return image-only V2 guides after conservative background-row review.

    Uncertain paper evidence keeps every candidate. Surviving guide coordinates
    and order are preserved exactly; candidate indices and every rejection are
    recorded. This does not remove clutter already inside a retained text row.
    """
    guides, original, _ = automatic_lines_v2.propose_guides(image)
    details = copy.deepcopy(original)
    details.update(policy=POLICY_NAME, base_detector_policy=original['policy'],
                   candidate_detected_line_count=len(guides),
                   original_candidate_rows=copy.deepcopy(original['rows']))
    values = np.asarray(image)
    normalized = values.astype(np.float32) / (255 if values.dtype == np.uint8 else 1)
    gray = normalized @ [.299, .587, .114] if normalized.ndim == 3 else normalized
    source_gray=gray
    if list(gray.shape) != details['analysis_shape']:
        gray = resize(gray, details['analysis_shape'], anti_aliasing=True, preserve_range=True)
    if guides:
        objects,object_audit=margin_object_evidence(normalized)
        review, policy = _review_candidates(gray, details,margin_objects=(objects,object_audit),source_gray=source_gray)
    else:
        review, policy = [], {'policy': 'no_candidates', 'manual_inputs_used': False,
                              'source_pixels_changed': False}
    mapping = [r['candidate_index'] for r in review if r['accepted']]
    kept = [guides[i] for i in mapping]
    details.update(candidate_review=review, background_row_review=policy,
                   final_to_candidate_index=mapping,
                   final_row_candidate_indices=mapping,
                   rows=[details['rows'][i] for i in mapping], detected_line_count=len(kept))
    for item in review:
        if not item['accepted']:
            details['rejected_rows'].append({'candidate_index': item['candidate_index'],
                                             'reason': item['reason'], 'stage': POLICY_NAME})
    # Preserve unsupported/too-many-rows statuses from the original detector.
    if guides:
        details['status'] = 'ok' if len(kept) > 1 else 'single_row' if kept else 'no_rows'
    overlay = Image.fromarray(np.rint(np.clip(normalized, 0, 1) * 255).astype('uint8')).convert('RGB')
    pen = ImageDraw.Draw(overlay)
    for index, quad in enumerate(kept):
        pen.polygon([tuple(p) for p in quad], outline='red', width=2)
        pen.text(tuple(quad[0]), str(index + 1), fill='red')
    return kept, details, overlay
