"""Image-only curved row isolation within automatic source-grid guide ROIs.

The historical manual-guide policy remains unchanged in line_extraction.py.
This version tracks automatic row identities through curved leading words;
all returned pixels are corresponding final-image RGB/grayscale or white.
"""

import numpy as np
from scipy import ndimage as ndi
from skimage.draw import polygon as draw_polygon
from PIL import Image, ImageDraw
from .line_extraction import _trace, _seam

POLICY_NAME = "automatic_continuous_curve_whitespace_seams_v1"



def _repeated_edge_disks(ink, guideheight, source_roi, source_shape):
    """Mask repeated filled paper holes from analysis, leaving isolated O's alone."""
    labels,_=ndi.label(ink,structure=np.ones((3,3)))
    candidates=[]
    for lab,box in enumerate(ndi.find_objects(labels),1):
        if box is None:continue
        by,bx=box;ch=by.stop-by.start;cw=bx.stop-bx.start
        area=int(np.count_nonzero(labels[box]==lab))
        if ch<max(5,guideheight*.25) or not .65<cw/ch<1.55 or area/(ch*cw)<.65:continue
        cx=source_roi[0]+(bx.start+bx.stop-1)/2
        side=0 if cx<source_shape[1]/2 else 1
        distance=(cx if side==0 else source_shape[1]-1-cx)/max(ch,cw)
        if distance>2.5:continue
        candidates.append((lab,box,side,distance,ch,cw))
    masked=np.zeros_like(ink)
    boxes=[]
    for lab,box,side,distance,ch,cw in candidates:
        aligned=[c for c in candidates if c[2]==side and abs(c[3]-distance)<.9 and .7<c[4]/ch<1.4]
        if len(aligned)<3:continue
        masked|=labels==lab
        by,bx=box;boxes.append([source_roi[0]+bx.start,source_roi[1]+by.start,source_roi[0]+bx.stop,source_roi[1]+by.stop])
    return ndi.binary_dilation(masked,iterations=1),{
        'policy':'three_repeated_filled_disks_at_source_frame_edge',
        'minimum_aligned_disks':3,'minimum_fill':.65,'maximum_edge_distance_in_disk_sizes':2.5,
        'rejected_bboxes_xyxy':boxes}


def _align_centers(centers, contrast, row_x_bounds):
    """Track ordered ridges from the supported body towards both row ends.

    Independent windows can jump to a neighbouring row near a curved leading
    word. Consecutive windows instead stay within a fraction of one spacing;
    unsupported endpoints inherit the nearest supported ridge, not a global
    straight-line fallback.
    """
    n, w = centers.shape
    spacing = np.diff(centers, axis=0)
    yy = np.arange(contrast.shape[0])[:, None]
    u = (yy - centers[0]) / spacing[0]
    for i in range(n - 1):
        u = np.where(yy >= centers[i], i + (yy - centers[i]) / spacing[i], u)
    grid = np.arange(-1., n + .001, .025)
    bins = np.r_[grid - .0125, grid[-1] + .0125]
    candidates = [np.flatnonzero(abs(grid - i) <= .75) for i in range(n)]
    window = max(35, round(w * .18))
    step = max(8, window // 3)
    anchors = np.unique(np.arange(0, w + step, step).clip(0, w - 1))
    energy = np.full((len(anchors), n, len(grid)), -np.inf)
    support = np.zeros((len(anchors), n), bool)
    for k, x in enumerate(anchors):
        for i, c in enumerate(candidates):
            a = max(0, x - window // 2, row_x_bounds[i][0])
            b = min(w, x + window // 2 + 1, row_x_bounds[i][1])
            if a >= b or not row_x_bounds[i][0] <= x < row_x_bounds[i][1]:
                continue
            hist = np.histogram(u[:, a:b].ravel(), bins,
                                weights=(contrast[:, a:b] ** 2).ravel())[0]
            # Smoothing tails from another row cannot establish ink support.
            if hist[c].sum() <= 1e-8:
                continue
            values = ndi.gaussian_filter1d(hist, 3.2)[c]
            if values.max() <= 1e-8:
                continue
            support[k, i] = True
            energy[k, i, c] = values / values.max()

    def select(k, target, continuous):
        rowenergy = []
        for i, c in enumerate(candidates):
            if not support[k, i]:
                delta = grid[c] - target[i]
                values = np.where(abs(delta) <= .35 + 1e-8,
                                  -.18 * (delta / .25) ** 2, -np.inf)
            else:
                delta = grid[c] - target[i]
                values = energy[k, i, c] - .08 * (grid[c] - i) ** 2
                if continuous:
                    values = np.where(abs(delta) <= .35 + 1e-8,
                                      values - .18 * (delta / .25) ** 2, -np.inf)
            rowenergy.append(values)
        scores = rowenergy[0]
        parents = []
        for i in range(1, n):
            delta = grid[candidates[i]][:, None] - grid[candidates[i-1]][None, :]
            allscores = np.where((delta >= .6 - 1e-8) & (delta <= 1.5 + 1e-8),
                                 scores[None, :] - .12 * (delta - 1) ** 2, -np.inf)
            parents.append(allscores.argmax(1))
            scores = allscores.max(1) + rowenergy[i]
        if not np.isfinite(scores).any():
            return np.array(target), False
        index = int(np.argmax(scores))
        selected = []
        for i in range(n-1, -1, -1):
            selected.append(float(grid[candidates[i][index]]))
            if i:
                index = int(parents[i-1][index])
        return np.array(selected[::-1]), True

    # The body seed has support from the greatest number of rows; prefer its
    # central part so a sparse first/last word cannot determine row identities.
    support_count = support.sum(axis=1)
    eligible = np.flatnonzero(support_count == support_count.max())
    seed = int(eligible[np.argmin(abs(anchors[eligible] - (w - 1) / 2))])
    positions = np.empty((n, len(anchors)))
    positions[:, seed], ok = select(seed, np.arange(n, dtype=float), False)
    fallback = [] if ok else [int(anchors[seed])]
    for direction in (-1, 1):
        for k in range(seed + direction, len(anchors) if direction > 0 else -1, direction):
            positions[:, k], ok = select(k, positions[:, k-direction], True)
            if not ok:
                fallback.append(int(anchors[k]))
    local_positions = np.array([np.interp(np.arange(w), anchors, p) for p in positions])
    local_positions = ndi.gaussian_filter1d(local_positions, max(2, window * .08), axis=1)
    adjusted = []
    for row in local_positions:
        indices = np.floor(row).astype(int).clip(0, n-2)
        adjusted.append(centers[indices, np.arange(w)] +
                        (row-indices) * spacing[indices, np.arange(w)])
    return np.array(adjusted), {
        'policy': 'body_seed_bidirectional_ordered_ridge_tracking_v1',
        'normalized_row_ridges': positions[:, seed].tolist(),
        'guide_ridge_offsets': (positions[:, seed] - np.arange(n)).tolist(),
        'local_anchor_x': anchors.tolist(), 'local_ridges': positions.tolist(),
        'row_x_bounds': row_x_bounds, 'seed_anchor_x': int(anchors[seed]),
        'maximum_normalized_step': .35, 'fallback_anchor_x': fallback,
        'unsupported_local_anchors': [[int(x) for x, yes in zip(anchors, support[:, i]) if not yes]
                                     for i in range(n)]}


def isolate_lines(image, guide_polygons):
    """Return masked source-grid rows with continuously tracked curve seams.

    This requires >=2 ordered image-only TL/TR/BR/BL row guides. Guides may
    overlap and are assignment ROIs, not exact text boundaries. Row identities
    and count are preserved from the proposer. Images are grayscale/RGB
    uint8 or finite floats in [0,1]. Crops preserve source pixels or fill white;
    no rotation, interpolation, independent rectification, or OCR is used.

    Invalid guides and wholly unsupported contrast raise ValueError. Absent
    row support keeps its slot and is listed in missing_line_indices. Leading
    recovery is bounded by the complete guide-union body ROI; prefixes outside
    that union remain unsupported. No reference text or expected count is used.
    """
    image=np.asarray(image)
    if image.ndim not in (2,3) or (image.ndim==3 and image.shape[2]!=3) or min(image.shape[:2])<2:
        raise ValueError('Expected a nonempty grayscale HxW or RGB HxWx3 image')
    if not (np.issubdtype(image.dtype,np.floating) or image.dtype==np.uint8):
        raise ValueError('Expected float [0,1] or uint8 [0,255] image values')
    if not np.all(np.isfinite(image)):
        raise ValueError('Image values must be finite')
    if np.issubdtype(image.dtype,np.floating) and (image.min()<0 or image.max()>1):
        raise ValueError('Float image values must be in [0,1]')
    is_uint8=image.dtype==np.uint8
    image=image.astype(np.float32,copy=True)
    if is_uint8:image/=255
    polygons=np.asarray(guide_polygons,dtype=float)
    if polygons.ndim!=3 or polygons.shape[1:]!=(4,2) or len(polygons)<2 or not np.all(np.isfinite(polygons)):
        raise ValueError('Expected >=2 finite TL/TR/BR/BL quadrilateral guides')
    if np.any(polygons[:,:,0]<0) or np.any(polygons[:,:,0]>image.shape[1]-1) or np.any(polygons[:,:,1]<0) or np.any(polygons[:,:,1]>image.shape[0]-1):
        raise ValueError('Guide polygons must lie inside the image')
    if np.any(polygons[:,1,0]<=polygons[:,0,0]) or np.any(polygons[:,2,0]<=polygons[:,3,0]):
        raise ValueError('Guide top and bottom edges must run left to right')
    if image.ndim==3:gray=image@[.299,.587,.114]
    else:gray=image
    height,width=gray.shape
    # Bound processing by the automatic guide union; guides are not a text mask.
    lo=np.floor(polygons.min((0,1))).astype(int);hi=np.ceil(polygons.max((0,1))).astype(int)
    roi_x0=max(0,int(lo[0])-8);roi_x1=min(width,int(hi[0])+9)
    xs=np.arange(roi_x0,roi_x1)
    centers=np.array([(_trace(p,xs,'top')+_trace(p,xs,'bottom'))/2 for p in polygons])
    spaces=np.diff(centers,axis=0)
    if np.any(spaces<=0):raise ValueError('Guides are not ordered at every x')
    if any(np.any(_trace(p,xs,'bottom')<=_trace(p,xs,'top')) for p in polygons):
        raise ValueError('Guide height must be positive across the ROI')
    medspace=float(np.median(spaces));guideheight=float(np.median([np.mean(_trace(p,xs,'bottom')-_trace(p,xs,'top')) for p in polygons]))
    pad=max(2,round(medspace*.12));roi_y0=max(0,int(np.floor(centers[0].min()-medspace)));roi_y1=min(height,int(np.ceil(centers[-1].max()+medspace))+1)
    local=gray[roi_y0:roi_y1,roi_x0:roi_x1]; centers-=roi_y0
    background=ndi.grey_closing(local,size=max(9,round(guideheight*.8)))
    contrast=np.maximum(background-local,0)
    threshold=max(.035,float(np.percentile(contrast,99))*.28)
    ink=contrast>threshold
    nontext,nontext_info=_repeated_edge_disks(ink,guideheight,(roi_x0,roi_y0,roi_x1,roi_y1),gray.shape)
    ink&=~nontext
    analysis_contrast=np.where(ink,contrast,0)
    guide_union=np.zeros(local.shape,bool)
    for poly in polygons:
        rr,cc=draw_polygon(poly[:,1]-roi_y0,poly[:,0]-roi_x0,local.shape);guide_union[rr,cc]=True
    guide_union=ndi.binary_dilation(guide_union,iterations=pad)
    if not np.any(ink & guide_union):
        raise ValueError('No supported ink contrast in the automatic guide ROI')
    row_x_bounds=[(max(0,int(np.floor(p[:,0].min()))-pad-roi_x0),min(local.shape[1],int(np.ceil(p[:,0].max()))+pad+1-roi_x0)) for p in polygons]
    tracking_bounds=[(max(0, a-round(medspace*2.5)), b) for a,b in row_x_bounds]
    centers,alignment=_align_centers(centers,analysis_contrast,tracking_bounds)
    spaces=np.diff(centers,axis=0)
    if np.any(spaces<=0):
        raise ValueError('Image row ridges are not ordered')
    cost=10*ndi.gaussian_filter(ink.astype(float),max(.65,guideheight*.02))+2*analysis_contrast
    separators=[]
    for b in range(len(polygons)+1):
        if b==0:
            spacing=spaces[0];expected=centers[0]-.55*spacing;lower=centers[0]-1.1*spacing;upper=centers[0]-.25*spacing
        elif b==len(polygons):
            spacing=spaces[-1];expected=centers[-1]+.55*spacing;lower=centers[-1]+.25*spacing;upper=centers[-1]+1.1*spacing
        else:
            spacing=spaces[b-1];expected=(centers[b-1]+centers[b])/2;lower=centers[b-1]+.15*spacing;upper=centers[b]-.15*spacing
        lower=np.clip(lower,0,local.shape[0]-1);upper=np.clip(upper,0,local.shape[0]-1)
        separators.append(_seam(cost,lower,upper,expected,spacing))
    separators=np.array(separators)
    if not np.all(np.diff(separators,axis=0)>0):
        raise ValueError('Whitespace separators cross; curve row assignment is unsupported')
    yy=np.arange(local.shape[0])[:,None]
    owner=np.full(local.shape,-1,int)
    for i in range(len(polygons)):owner[(yy>=separators[i][None,:])&(yy<=separators[i+1][None,:])]=i
    # Whole connected ink survives a seam encounter: assign by majority, never split.
    labels,count=ndi.label(ink,structure=np.ones((3,3)))
    initial_owner=owner.copy();cut_components=[];reassigned_components=[]
    for lab,region in enumerate(ndi.find_objects(labels),1):
        if region is None:continue
        comp=labels[region]==lab;owners=initial_owner[region][comp];valid=owners[owners>=0]
        if not len(valid):continue
        counts=np.bincount(valid,minlength=len(polygons));i=int(np.argmax(counts))
        unique=np.unique(valid)
        if len(unique)>1 or len(valid)<len(owners):
            reassign=len(unique)<=2 and region[0].stop-region[0].start < medspace*1.3
            audit={'label':lab,'pixels':int(comp.sum()),'rows':unique.tolist(),
                   'assigned_row':i if reassign else None,
                   'majority_fraction':float(counts[i]/len(owners)),
                   'reassigned':bool(reassign),
                   'reason':'whole_component_majority' if reassign else 'large_or_multirow_component_left_within_seams',
                   'bbox_xyxy':[roi_x0+region[1].start,roi_y0+region[0].start,roi_x0+region[1].stop,roi_y0+region[0].stop]}
            cut_components.append(audit)
            if reassign:
                view=owner[region];view[comp]=i
                reassigned_components.append(audit)
    component_regions=ndi.find_objects(labels)
    # Recover only row-owned leading components within the existing body ROI.
    # Curvature can move a true first word outside its straight proposal without
    # requiring a larger vertical envelope or borrowing another row's prefix.
    recovered_bounds=[];extent_audit=[]
    leading_brightness_policy={'absolute_background_minimum':None,
                               'foreground_evidence':'local_closing_contrast_with_existing_shape_ownership_ROI_and_gap_guards'}
    for i,(left,right) in enumerate(row_x_bounds):
        candidates=[]
        clipped={'actual_source_frame':0,'analysis_roi':0,'small_unsupported_external_anchor':0}
        for lab,region in enumerate(component_regions,1):
            if region is None:continue
            by,bx=region;ch=by.stop-by.start;cw=bx.stop-bx.start
            if ch<max(3,guideheight*.12) or ch>medspace*1.3 or cw>max(guideheight*8,ch*12):continue
            comp=labels[region]==lab;area=int(comp.sum())
            if area<max(4,(guideheight*.04)**2) or (min(ch,cw)>4 and .65<cw/ch<1.55 and area/(ch*cw)>.75):continue
            py,px=np.where(comp);py+=by.start;px+=bx.start
            if np.mean(owner[py,px]==i)<.8:continue
            distance=abs(py-centers[i,px])
            if np.median(distance)>medspace*.60:continue
            if bx.start<left-round(medspace*2.5) or bx.stop>right:continue
            # Clipped components cannot establish a new word extent: thin
            # paper folds can otherwise look bright-backed and row-owned.
            if roi_x0+bx.start==0 or roi_x0+bx.stop==width or roi_y0+by.start==0 or roi_y0+by.stop==height:
                clipped['actual_source_frame']+=1;continue
            if bx.start==0 or bx.stop==local.shape[1] or by.start==0 or by.stop==local.shape[0]:
                clipped['analysis_roi']+=1;continue
            candidates.append({'label':lab,'bbox_xyxy':[roi_x0+bx.start,roi_y0+by.start,roi_x0+bx.stop,roi_y0+by.stop],'x0':bx.start,'x1':bx.stop,'height':ch,'pixels':area})
        seed_heights=[c['height'] for c in candidates if c['x1']>left and c['height']>=max(4,guideheight*.25)]
        glyph_height=float(np.median(seed_heights)) if seed_heights else None
        minimum_anchor_height=max(3,glyph_height*.45) if glyph_height is not None else None
        # Small isolated dots/fold fragments cannot pull a word boundary. Once
        # real glyphs establish the span, its internal punctuation is kept too.
        pending=[]
        for c in candidates:
            if c['x1']>=left or (minimum_anchor_height is not None and c['height']>=minimum_anchor_height):
                pending.append(c)
            else:clipped['small_unsupported_external_anchor']+=1
        chosen=[];newleft=left
        while pending:
            adjacent=[c for c in pending if c['x1']>=newleft-guideheight*1.6]
            if not adjacent:break
            for c in adjacent:
                newleft=min(newleft,max(0,c['x0']-pad));chosen.append(c);pending.remove(c)
        recovered_bounds.append((newleft,right))
        extent_audit.append({'line_index':i,'original_x_bounds':list(row_x_bounds[i]),'recovered_x_bounds':[newleft,right],
                            'accepted_components':chosen,'changed':newleft<left,'bounds_coordinate_frame':'source_roi','maximum_growth_px':round(medspace*2.5),'maximum_gap_px':guideheight*1.6,'minimum_ownership_fraction':.8,'maximum_center_distance_px':medspace*.60,
                            'row_glyph_height_px':glyph_height,'minimum_external_anchor_height_px':minimum_anchor_height,'glyph_height_estimator':'median_row_owned_seed_components_above_quarter_guide_height','glyph_scale_fallback':None if seed_heights else 'no_seed_glyphs_no_external_anchors',
                            'extent_anchor_rejections':clipped,'limited_by_analysis_roi':bool(clipped['analysis_roi']),'limited_by_source_frame':bool(clipped['actual_source_frame'])})
    crops=[];details=[]
    for i,p in enumerate(polygons):
        x0=roi_x0+recovered_bounds[i][0];x1=roi_x0+recovered_bounds[i][1]
        xmask=(xs>=x0)&(xs<x1);keep=(owner==i)&xmask[None,:]
        # Anti-aliased stroke halo follows its whole assigned component.
        assigned_ink=ink&keep
        component_halo=ndi.binary_dilation(assigned_ink,iterations=max(1,round(guideheight*.025)))
        keep|=component_halo&xmask[None,:]
        ink_y,ink_x=np.where(assigned_ink)
        if len(ink_y):
            cy0=max(0,int(ink_y.min())-pad);cy1=min(local.shape[0],int(ink_y.max())+pad+1)
            cx0=max(0,int(ink_x.min())-pad);cx1=min(local.shape[1],int(ink_x.max())+pad+1)
        else:
            cy0=max(0,int(separators[i].min())-pad);cy1=min(local.shape[0],int(separators[i+1].max())+pad+1);cx0=x0-roi_x0;cx1=x1-roi_x0
        original=image[roi_y0+cy0:roi_y0+cy1,roi_x0+cx0:roi_x0+cx1]
        selection=keep[cy0:cy1,cx0:cx1]
        crop=np.where(selection[...,None],original,1) if image.ndim==3 else np.where(selection,original,1)
        crops.append(crop)
        details.append({'line_index':i,'bbox_xyxy':[roi_x0+cx0,roi_y0+cy0,roi_x0+cx1,roi_y0+cy1],'ink_pixels':int(assigned_ink.sum()),'has_support':bool(assigned_ink.any()),'seam_intersection_components':[c for c in cut_components if i in c['rows']]})
    overlay=Image.fromarray(np.rint(np.clip(image,0,1)*255).astype(np.uint8)).convert('RGB');draw=ImageDraw.Draw(overlay)
    for b,s in enumerate(separators):draw.line([(int(x),int(y+roi_y0)) for x,y in zip(xs,s)],fill=(255,0,0),width=1)
    return crops,{'policy':POLICY_NAME,'manual_roi_diagnostic':False,'manual_inputs_used':False,'row_count':len(polygons),'source_grid_policy':'source_rgb_or_white_no_resampling','resampled':False,'roi_xyxy':[roi_x0,roi_y0,roi_x1,roi_y1],'source_x':xs.tolist(),'row_centers_source_y':(centers+roi_y0).tolist(),'separators_source_y':(separators+roi_y0).tolist(),'image_shape':list(image.shape),'guideheight':guideheight,'median_center_spacing':medspace,'contrast_threshold':threshold,'padding_px':pad,'nontext_analysis':nontext_info,'center_alignment':alignment,'leading_extent':extent_audit,'leading_component_brightness_policy':leading_brightness_policy,'seam_intersection_components':cut_components,'reassigned_components':reassigned_components,'unreassigned_crossing_component_count':sum(not c['reassigned'] for c in cut_components),'missing_line_indices':[d['line_index'] for d in details if not d['has_support']],'supported_line_count':sum(d['has_support'] for d in details),'lines':details},overlay

