"""Image-only line isolation within fixed manual guide ROIs.

The frozen policy lives in the geometry-v3 diagnostic artifacts. All filtering is
used to locate source-grid whitespace seams; output ink is never reconstructed.
"""

import numpy as np
from scipy import ndimage as ndi
from skimage.draw import polygon as draw_polygon
from PIL import Image, ImageDraw

POLICY_NAME = "manual_guide_local_ridge_whitespace_seams_v2"

def _trace(poly, xs, side):
    a,b=(poly[0],poly[1]) if side=='top' else (poly[3],poly[2])
    return a[1]+(xs-a[0])*(b[1]-a[1])/max(b[0]-a[0],1e-9)

def _seam(cost, lower, upper, expected, spacing):
    h,w=cost.shape; yy=np.arange(h)[:,None]
    valid=(yy>=lower[None,:])&(yy<=upper[None,:])
    local=cost+.02*((yy-expected[None,:])/np.maximum(spacing[None,:],1))**2
    local=np.where(valid,local,np.inf)
    accum=local[:,0].copy(); parents=np.zeros((h,w),np.int8)
    for x in range(1,w):
        previous=np.stack((np.r_[np.inf,accum[:-1]]+.04,accum,np.r_[accum[1:],np.inf]+.04))
        which=np.argmin(previous,axis=0)
        accum=local[:,x]+np.min(previous,axis=0)
        parents[:,x]=which.astype(np.int8)-1
    if not np.isfinite(accum).any():raise ValueError('No feasible bounded seam')
    result=np.empty(w,np.int32);result[-1]=np.argmin(accum)
    for x in range(w-1,0,-1):result[x-1]=result[x]+parents[result[x],x]
    return result

def _align_centers(centers, contrast, row_x_bounds):
    """Find ordered ink-density ridges globally, then in overlapping x windows."""
    n=centers.shape[0];yy=np.arange(contrast.shape[0])[:,None]
    spacing=np.diff(centers,axis=0)
    u=(yy-centers[0])/spacing[0]
    for i in range(n-1):
        value=i+(yy-centers[i])/spacing[i]
        u=np.where(yy>=centers[i],value,u)
    grid=np.arange(-1.,n+.001,.025)
    bins=np.r_[grid-.0125,grid[-1]+.0125]
    candidates=[np.flatnonzero(abs(grid-i)<=.75) for i in range(n)]
    def find(a,b,fallback=None,anchor=None):
        rowenergy=[]
        for i,c in enumerate(candidates):
            lo=max(a,row_x_bounds[i][0]);hi=min(b,row_x_bounds[i][1])
            if fallback is not None and (lo>=hi or not row_x_bounds[i][0]<=anchor<row_x_bounds[i][1]):
                # A short row cannot borrow another row's ink beyond its guide span.
                energy=np.full(len(c),-np.inf)
                energy[np.argmin(abs(grid[c]-fallback[i]))]=0.
            else:
                hist=np.histogram(u[:,lo:hi].ravel(),bins,weights=(contrast[:,lo:hi]**2).ravel())[0]
                energy=ndi.gaussian_filter1d(hist,3.2)[c]
                energy/=max(energy.max(),1e-9)
            rowenergy.append(energy)
        scores=rowenergy[0]-.08*grid[candidates[0]]**2;parents=[]
        for i in range(1,n):
            delta=grid[candidates[i]][:,None]-grid[candidates[i-1]][None,:]
            allscores=np.where((delta>=.6)&(delta<=1.5),scores[None,:]-.12*(delta-1)**2,-np.inf)
            parents.append(allscores.argmax(1));scores=allscores.max(1)+rowenergy[i]-.08*(grid[candidates[i]]-i)**2
        index=int(np.argmax(scores));selected=[]
        for i in range(n-1,-1,-1):
            selected.append(float(grid[candidates[i][index]]))
            if i:index=int(parents[i-1][index])
        return selected[::-1]
    w=contrast.shape[1];window=max(35,round(w*.18));step=max(8,window//3)
    anchors=np.arange(0,w+step,step).clip(0,w-1);anchors=np.unique(anchors)
    global_positions=find(0,w)
    positions=np.array([find(max(0,x-window//2),min(w,x+window//2+1),global_positions,x) for x in anchors]).T
    local_positions=np.array([np.interp(np.arange(w),anchors,p) for p in positions])
    local_positions=ndi.gaussian_filter1d(local_positions,max(2,window*.15),axis=1)
    adjusted=[]
    for row in local_positions:
        aa=np.empty(w)
        for x,t in enumerate(row):
            i=min(n-2,max(0,int(np.floor(t))))
            aa[x]=centers[i,x]+(t-i)*spacing[i,x]
        adjusted.append(aa)
    return np.array(adjusted), {'normalized_row_ridges':global_positions,'guide_ridge_offsets':[t-i for i,t in enumerate(global_positions)],'local_anchor_x':anchors.tolist(),'local_ridges':positions.tolist(),'row_x_bounds':row_x_bounds,'unsupported_local_anchors':[[int(x) for x in anchors if not lo<=int(x)<hi] for lo,hi in row_x_bounds]}

def isolate_lines(image, guide_polygons):
    """Return masked source-grid rows, diagnostics, and a seam overlay.

    This requires >=2 fixed, ordered manual TL/TR/BR/BL row guides. Guides may
    overlap and are assignment ROIs, not exact text boundaries. It is a manual
    ROI diagnostic, not automatic line segmentation. Images are grayscale/RGB
    uint8 or finite floats in [0,1]. Crops preserve source pixels or fill white;
    no rotation, interpolation, independent rectification, or OCR is used.

    A body ROI translated from a larger image gives identical crops when it
    contains the complete internal guide ROI (horizontal 8px, vertical one
    median guide-row spacing). Invalid guides and wholly unsupported contrast
    raise ValueError. Per-row absent support is listed in missing_line_indices;
    contrast support is not proof that all target ink was retained.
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
    # Restrict processing to manual-guide union; guides do not supply the text mask.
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
    guide_union=np.zeros(local.shape,bool)
    for poly in polygons:
        rr,cc=draw_polygon(poly[:,1]-roi_y0,poly[:,0]-roi_x0,local.shape);guide_union[rr,cc]=True
    guide_union=ndi.binary_dilation(guide_union,iterations=pad)
    if not np.any(ink & guide_union):
        raise ValueError('No supported ink contrast in the manual guide ROI')
    row_x_bounds=[(max(0,int(np.floor(p[:,0].min()))-pad-roi_x0),min(local.shape[1],int(np.ceil(p[:,0].max()))+pad+1-roi_x0)) for p in polygons]
    centers,alignment=_align_centers(centers,contrast*guide_union,row_x_bounds)
    spaces=np.diff(centers,axis=0)
    if np.any(spaces<=0):
        raise ValueError('Image row ridges are not ordered')
    cost=10*ndi.gaussian_filter(ink.astype(float),max(.65,guideheight*.02))+2*contrast
    separators=[]
    for b in range(len(polygons)+1):
        if b==0:
            spacing=spaces[0];expected=centers[0]-.55*spacing;lower=centers[0]-1.1*spacing;upper=centers[0]-.25*spacing
        elif b==len(polygons):
            spacing=spaces[-1];expected=centers[-1]+.55*spacing;lower=centers[-1]+.25*spacing;upper=centers[-1]+1.1*spacing
        else:
            spacing=spaces[b-1];expected=(centers[b-1]+centers[b])/2;lower=centers[b-1]+.15*spacing;upper=centers[b]-.15*spacing
        lower=np.maximum(lower,0);upper=np.minimum(upper,local.shape[0]-1)
        separators.append(_seam(cost,lower,upper,expected,spacing))
    separators=np.array(separators)
    if not np.all(np.diff(separators,axis=0)>0):
        raise ValueError('Whitespace separators cross; manual row assignment is unsupported')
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
    crops=[];details=[]
    for i,p in enumerate(polygons):
        x0=max(roi_x0,int(np.floor(p[:,0].min()))-pad);x1=min(roi_x1,int(np.ceil(p[:,0].max()))+pad+1)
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
    return crops,{'policy':POLICY_NAME,'manual_roi_diagnostic':True,'resampled':False,'image_shape':list(image.shape),'guideheight':guideheight,'median_center_spacing':medspace,'contrast_threshold':threshold,'padding_px':pad,'center_alignment':alignment,'seam_intersection_components':cut_components,'reassigned_components':reassigned_components,'unreassigned_crossing_component_count':sum(not c['reassigned'] for c in cut_components),'missing_line_indices':[d['line_index'] for d in details if not d['has_support']],'supported_line_count':sum(d['has_support'] for d in details),'lines':details},overlay

