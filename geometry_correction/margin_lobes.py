"""Observed terminal lobes in an already-certified column; ROW review only."""
import numpy as np
from scipy import ndimage as ndi
from scipy.signal import fftconvolve


def observed_terminal_lobes(gray, seed_components, spacing_px):
    """Return bounded observed disks after the last supplied certified seed.

    Column certification and every writing/protection veto belong to the caller.
    This evidence never authorizes whitening, source slicing or predicted slots.
    """
    gray=np.asarray(gray)
    if (gray.ndim!=2 or min(gray.shape)<3 or not np.isfinite(gray).all()
            or gray.min()<0 or gray.max()>1 or not np.isfinite(spacing_px) or spacing_px<=0):
        raise ValueError('Expected finite normalized source gray and positive calibrated spacing')
    mask=np.zeros(gray.shape,bool)
    audit=dict(policy='observed_terminal_disk_lobes_v1',authorization='whole_candidate_review_only',
        whitening_authorized=False,source_shape=list(gray.shape),source_pixels_changed=False,
        minimum_inner_annulus_contrast=.15,minimum_inner_dark_fraction=.65,observed_rim_contrast_floor=.04,minimum_observed_lobes=2,
        no_predicted_slots=True,observed_lobes=[],candidate_reviews=[],reason=None)
    if len(seed_components)<2:audit['reason']='insufficient_existing_seed_calibration';return mask,audit
    seeds=sorted(seed_components,key=lambda c:c['center'][1])
    boxes=np.asarray([c['bbox_xyxy'] for c in seeds],float)
    centers=np.asarray([c['center'] for c in seeds],float)
    sizes=np.asarray([[c['width'],c['height']] for c in seeds],float)
    if (boxes.shape!=(len(seeds),4) or centers.shape!=(len(seeds),2) or not np.isfinite(boxes).all()
            or not np.isfinite(centers).all() or not np.isfinite(sizes).all() or np.any(sizes<=0)
            or np.any(boxes[:,2:]<=boxes[:,:2]) or np.any(boxes[:,:2]<0)
            or np.any(boxes[:,2:]>np.array(gray.shape)[::-1])
            or np.any(centers<boxes[:,:2]) or np.any(centers>=boxes[:,2:])):
        raise ValueError('Malformed already-certified seed components')
    rx,ry=np.median(sizes,axis=0)/2;diameter=float(max(2*rx,2*ry));radius=int(np.ceil(1.6*max(rx,ry)))
    if min(rx,ry)<3:audit['reason']='unresolved_native_seed_scale';return mask,audit
    h,w=gray.shape;xlo=max(radius,int(np.floor(boxes[:,0].min()-.65*diameter)))
    xhi=min(w-radius,int(np.ceil(boxes[:,2].max()+.65*diameter)))
    ylo=max(radius,int(np.floor(centers[-1,1]+.5*spacing_px)));yhi=h-radius
    audit.update(seed_labels=[int(c['label']) for c in seeds],radius_xy=[float(rx),float(ry)],
                 terminal_seed_center_xy=centers[-1].tolist(),search_center_bbox_xyxy=[xlo,ylo,xhi,yhi],
                 calibrated_spacing_px=float(spacing_px),direction='after_last_certified_seed_in_source_y')
    if xhi<=xlo or yhi<=ylo:audit['reason']='no_observable_terminal_neighborhood';return mask,audit
    yy,xx=np.mgrid[-radius:radius+1,-radius:radius+1]
    rho=(xx/rx)**2+(yy/ry)**2
    core=rho<=.45**2;ring=(rho>=1.2**2)&(rho<=1.55**2)
    # Correlation proposes observed native peaks; exact raw medians decide them.
    roi=np.asarray(gray[ylo-radius:yhi+radius,xlo-radius:xhi+radius],float)
    response=fftconvolve(roi,ring/ring.sum(),mode='same')-fftconvolve(roi,core/core.sum(),mode='same')
    score=response[radius:radius+yhi-ylo,radius:radius+xhi-xlo]
    neighborhood=(max(3,round(ry)),max(3,round(rx)))
    maxima=(score>=.15)&(score>=ndi.maximum_filter(score,size=neighborhood))
    peak_labels,_=ndi.label(maxima,structure=np.ones((3,3)));proposals=[]
    refine_radius=int(np.ceil(2.2*max(rx,ry)))
    for label,box in enumerate(ndi.find_objects(peak_labels),1):
        if box is None:continue
        candidates=np.argwhere(peak_labels[box]==label)
        values=score[box][peak_labels[box]==label]
        local=candidates[int(np.argmax(values))]+np.array([box[0].start,box[1].start])
        py,px=int(local[0]+ylo),int(local[1]+xlo)
        if min(px,py)<refine_radius or px+refine_radius>=w or py+refine_radius>=h:continue
        patch=np.asarray(gray[py-refine_radius:py+refine_radius+1,px-refine_radius:px+refine_radius+1],float)
        sy,sx=np.indices(patch.shape);sx=sx-refine_radius;sy=sy-refine_radius
        prho=(sx/rx)**2+(sy/ry)**2
        annulus=float(np.median(patch[(prho>=1.2**2)&(prho<=1.55**2)]))
        # Measure the entire original dark lobe, not the biased response peak
        # or a clipped piece of a spine/word crossing this bounded window.
        dark_labels,_=ndi.label(patch<=annulus-.04,structure=np.ones((3,3)))
        overlaps=np.bincount(dark_labels[prho<=.45**2]);overlaps[0]=0
        if not overlaps.any():continue
        dark=int(overlaps.argmax());by,bx=ndi.find_objects(dark_labels)[dark-1]
        dh,dw=by.stop-by.start,bx.stop-bx.start
        if (min(by.start,bx.start)==0 or by.stop==patch.shape[0] or bx.stop==patch.shape[1]
                or not .65<=dw/(2*rx)<=1.5 or not .65<=dh/(2*ry)<=1.5):continue
        x=px-refine_radius+(bx.start+bx.stop-1)/2;y=py-refine_radius+(by.start+by.stop-1)/2
        ox,oy=dw/2,dh/2
        cy,cx=np.where(dark_labels==dark);cx=cx-refine_radius+px;cy=cy-refine_radius+py
        extent=float(np.sqrt(((cx-x)/ox)**2+((cy-y)/oy)**2).max())
        if extent>1.3:continue
        fit_x,fit_y=ox*max(1.,extent),oy*max(1.,extent)
        if fit_x>1.5*rx or fit_y>1.5*ry:continue
        rad=int(np.ceil(1.6*max(fit_x,fit_y)));xa,xb=int(np.floor(x-rad)),int(np.ceil(x+rad))+1
        ya,yb=int(np.floor(y-rad)),int(np.ceil(y+rad))+1
        if min(xa,ya)<0 or xb>w or yb>h:continue
        ey,ex=np.ogrid[ya:yb,xa:xb];erho=((ex-x)/ox)**2+((ey-y)/oy)**2
        raw=np.asarray(gray[ya:yb,xa:xb],float);inner_mask=erho<=.45**2
        inner=float(np.median(raw[inner_mask]));outer=float(np.median(raw[(erho>=1.2**2)&(erho<=1.55**2)]))
        contrast=outer-inner;fill=float(np.mean(raw[inner_mask]<=outer-.15))
        flanks=[float(np.median(raw[((ex-x)/(ox*.25))**2+((ey-y-sign*1.3*oy)/(oy*.20))**2<=1])-inner) for sign in (-1,1)]
        passed=contrast>=.15 and fill>=.65 and min(flanks)>=.15
        item=dict(center_xy=[float(x),float(y)],radius_xy=[fit_x,fit_y],source_peak_xy=[px,py],
                  observed_dark_bbox_xyxy=[px-refine_radius+bx.start,py-refine_radius+by.start,px-refine_radius+bx.stop,py-refine_radius+by.stop],
                  measured_ellipse_extent_multiplier=extent,inner_annulus_contrast=contrast,inner_dark_fraction=fill,
                  longitudinal_rim_contrasts=flanks,passed_native_lobe=bool(passed))
        audit['candidate_reviews'].append(item)
        if passed:proposals.append(item)
    last=centers[-1].copy();pitch=float(spacing_px);gaps=[];observed=[]
    while True:
        eligible=[p for p in proposals if .55*pitch<=p['center_xy'][1]-last[1]<=1.6*pitch
                  and abs(p['center_xy'][0]-last[0])<=.65*diameter]
        if not eligible:break
        chosen=min(eligible,key=lambda p:(abs(p['center_xy'][1]-last[1]-pitch),-p['inner_annulus_contrast']))
        gap=chosen['center_xy'][1]-last[1];gaps.append(float(gap));pitch=float(np.median([spacing_px]+gaps[-3:]))
        last=np.asarray(chosen['center_xy'],float);observed.append(dict(chosen,observed_pitch_px=float(gap)))
        proposals=[p for p in proposals if p['center_xy'][1]>last[1]+.35*pitch]
    audit['observed_lobes']=observed
    if len(observed)<2:audit['reason']='fewer_than_two_actual_terminal_lobes';return mask,audit
    for item in observed:
        x,y=item['center_xy'];fx,fy=item['radius_xy'];a,b=max(0,int(np.floor(x-fx))),max(0,int(np.floor(y-fy)))
        c,d=min(w,int(np.ceil(x+fx))+1),min(h,int(np.ceil(y+fy))+1)
        sy,sx=np.ogrid[b:d,a:c];mask[b:d,a:c]|=((sx-x)/fx)**2+((sy-y)/fy)**2<=1
        item['footprint_bbox_xyxy']=[a,b,c,d]
    audit.update(reason='two_or_more_observed_terminal_lobes',authorized_pixels=int(mask.sum()))
    return mask,audit
