"""Image-only raster paper evidence for line processing, independent of quad fitting."""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.spatial import ConvexHull, QhullError
from skimage import color, filters, segmentation
from skimage.transform import resize

from .regions import text_boundary_witnesses


def _rle(mask):
    flat=np.asarray(mask,bool).ravel()
    starts=np.r_[0,np.flatnonzero(flat[1:]!=flat[:-1])+1]
    return {'shape':list(mask.shape),'order':'C',
            'runs':[[int(n),int(flat[p])] for p,n in zip(starts,np.diff(np.r_[starts,len(flat)]))]}


def _decode(value):
    shape=value['shape'];runs=np.asarray(value['runs'])
    if (len(shape)!=2 or min(shape)<1 or runs.ndim!=2 or runs.shape[1]!=2
            or np.any(runs[:,0]<=0) or not np.isin(runs[:,1],[0,1]).all()
            or int(runs[:,0].sum())!=int(np.prod(shape))):
        raise ValueError('Invalid raster paper mask')
    return np.repeat(runs[:,1],runs[:,0]).reshape(shape).astype(bool)


def candidate_mask(shape,candidate,*,source_shape=None):
    """Read a quad or raster core on a requested, aligned pixel-center grid."""
    if 'raster_mask_rle' in candidate:
        mask=_decode(candidate['raster_mask_rle'])
        if tuple(mask.shape)!=tuple(shape):
            mask=resize(mask,shape,order=0,anti_aliasing=False,preserve_range=True).astype(bool)
        return mask
    source_shape=shape if source_shape is None else source_shape
    scale=np.asarray(shape)[::-1]/np.asarray(source_shape)[::-1]
    canvas=Image.new('1',(shape[1],shape[0]))
    points=(np.asarray(candidate['corners_xy'])+.5)*scale-.5
    ImageDraw.Draw(canvas).polygon([tuple(p) for p in points],fill=1)
    return np.asarray(canvas,bool)


def _weak_components(gray):
    """Keep weak compact components independently of any page or row proposal."""
    size=max(5,2*round(max(gray.shape)/100)+1)
    residual=ndi.median_filter(gray,size=size)-gray
    labels,_=ndi.label(residual>=.04,structure=np.ones((3,3)))
    components=[]
    for label,box in enumerate(ndi.find_objects(labels),1):
        if box is None:continue
        by,bx=box;h,w=by.stop-by.start,bx.stop-bx.start
        yy,xx=np.where(labels[box]==label);area=len(xx)
        if by.start<2 or bx.start<2 or by.stop>gray.shape[0]-2 or bx.stop>gray.shape[1]-2:continue
        if (h<3 or h>max(45,gray.shape[0]*.06) or w>gray.shape[1]*.25
                or w>max(16,h*10) or area<3):continue
        if min(h,w)>4 and area/(h*w)>.75:continue
        components.append({'points':np.column_stack([xx+bx.start,yy+by.start]),
                           'box':np.array([bx.start,by.start,bx.stop,by.stop]),'height':h})
    return residual,components


def _weak_chains(gray):
    """Measure compact weak chains independently of the proposed paper domain."""
    residual,components=_weak_components(gray)
    parents=list(range(len(components)))
    def root(i):
        while parents[i]!=i:parents[i]=parents[parents[i]];i=parents[i]
        return i
    # Analysis is capped at600px; grouping is the same bounded local-glyph relation
    # as the independent boundary witness, including narrow I/l/1 components.
    for i,a in enumerate(components):
        ab=a['box'];ah=a['height']
        for j,b in enumerate(components[:i]):
            bb=b['box'];bh=b['height']
            if abs((ab[1]+ab[3]-bb[1]-bb[3])/2)>.75*max(ah,bh):continue
            gap=max(0,max(ab[0],bb[0])-min(ab[2],bb[2]))
            overlap=min(ab[3],bb[3])-max(ab[1],bb[1])
            if .4<=ah/bh<=2.5 and gap<=2.5*max(ah,bh) and overlap>=.35*min(ah,bh):parents[root(i)]=root(j)
    groups={}
    for i,c in enumerate(components):groups.setdefault(root(i),[]).append(c)
    chains=[];ygrid,xgrid=np.indices(gray.shape)
    for group in groups.values():
        if len(group)<4:continue
        heights=np.array([c['height'] for c in group]);typical=float(np.median(heights))
        boxes=np.array([c['box'] for c in group]);box=np.r_[boxes[:,:2].min(0),boxes[:,2:].max(0)]
        xx=(boxes[:,0]+boxes[:,2]-1)/2;yy=(boxes[:,1]+boxes[:,3]-1)/2
        if box[2]-box[0]<max(20,4*typical):continue
        fit=np.polyfit(xx,yy,1) if np.ptp(xx)>0 else [0,float(np.median(yy))]
        # A two-dimensional texture patch is not a text row solely by transitivity.
        if abs(fit[0])>np.tan(np.deg2rad(12)) or np.max(abs(yy-np.polyval(fit,xx)))>1.25*typical:continue
        delta=ygrid-np.polyval(fit,xgrid);span=(xgrid>=box[0])&(xgrid<box[2])
        band=span&(abs(delta)<=typical*.65)
        flank=[span&(delta>typical)&(delta<=2*typical),
               span&(delta<-typical)&(delta>=-2*typical)]
        density=float((residual[band]>=.04).mean())
        neighbors=[float((residual[p]>=.04).mean()) if p.any() else 1. for p in flank]
        concentrated=density>=3*max(neighbors)
        chains.append({'components':group,'box':box,'typical_height':typical,
                       'row_concentration':{'band_half_height_glyphs':.65,'flank_height_range_glyphs':[1.,2.],
                                            'minimum_density_multiplier':3.,'band_density':density,
                                            'flank_densities':neighbors,'passed':bool(concentrated)}})
    return chains,len(components)


def independent_text_evidence(gray):
    """Return the existing strong/accepted weak chains with complete components."""
    strong=text_boundary_witnesses(gray)
    proposed_weak,weak_count=_weak_chains(gray)
    weak=[];weak_review=[]
    for chain in proposed_weak:
        a=chain['box'];near_body=False
        for body in strong['chains']:
            b=body['box'];overlap=max(0,min(a[2],b[2])-max(a[0],b[0]))
            near_y=(a[1]+a[3])/2>=b[1]-body['typical_height']*.75 and (a[1]+a[3])/2<=b[3]+body['typical_height']*.75
            if near_y and overlap>=.5*min(a[2]-a[0],b[2]-b[0]):near_body=True;break
        accepted=chain['row_concentration']['passed'] or near_body
        weak_review.append({'bbox_xyxy':a.tolist(),'row_concentration':chain['row_concentration'],
                            'shares_independent_strong_body':bool(near_body),'accepted':bool(accepted)})
        if accepted:weak.append(chain)
    return strong['chains']+weak,{'strong_chain_count':len(strong['chains']),'weak_chain_count':len(weak),
                                  'weak_component_count':weak_count,'weak_chain_reviews':weak_review}


def _text_coverage(gray,mask,*,padding,_evidence=None):
    chains,evidence=independent_text_evidence(gray) if _evidence is None else _evidence
    distance=ndi.distance_transform_edt(~mask)
    padded=distance<=padding;allowed=padded.copy()
    protection=np.zeros(mask.shape,bool);reviews=[];conflicts=[];extensions=[]
    for chain in chains:
        for component in chain['components']:
            points=component['points'];x,y=points[:,0],points[:,1]
            if not mask[y,x].all():protection[y,x]=True
            if ((~padded[y,x]).any() and np.count_nonzero(padded[y,x])>=3
                    and distance[y,x].max()<=padding+component['height']):
                # Retain the complete bounded crossing glyph, not a partial
                # boundary cut; an entirely excluded word/row still vetoes.
                allowed[y,x]=True
                extensions.append({'bbox_xyxy':component['box'].tolist(),
                                   'maximum_distance_px':float(distance[y,x].max())})
    for index,chain in enumerate(chains):
        points=np.vstack([c['points'] for c in chain['components']]);x,y=points[:,0],points[:,1]
        outside=int(np.count_nonzero(~allowed[y,x]))
        reviews.append({'chain_index':index,'evidence':'compact_median_residual' if index<evidence['strong_chain_count'] else 'compact_median_residual_04',
                        'bbox_xyxy':chain['box'].tolist(),'components':len(chain['components']),
                        'ink_pixels':len(points),'pixels_beyond_padding':outside})
        if outside:conflicts.append(index)
    if protection.any():protection=ndi.binary_dilation(protection,iterations=1)
    return {'passed':bool(chains) and not conflicts,**evidence,'weak_contrast_floor':.04,'weak_exterior_link_threshold':None,
            'padding_analysis_px':int(padding),'conflicting_chains':conflicts,'chain_reviews':reviews,
            'complete_crossing_component_extensions':extensions,
            'rule':'Every recognized chain must be covered; no majority-row exemption',
            'limitation':'Image-supported chains and nearby weak prefixes, not arbitrary ink ground truth'},protection


def _boundary_evidence(gray,mask,masks,pad,source_shape):
    shape=gray.shape;side=max(shape);h,w=source_shape
    points=np.column_stack(np.nonzero(mask^ndi.binary_erosion(mask)))[:,::-1]
    polygon=points[ConvexHull(points).vertices]
    # Keep the actual nonquad convex boundary; no four-corner fitting or warp.
    reviews=[];margin=[];supported_edges=[]
    inside_distance=ndi.distance_transform_edt(mask)
    edge_polygons=[]
    for region in masks:
        boundary=np.column_stack(np.nonzero(region^ndi.binary_erosion(region)))[:,::-1]
        try:edge_polygons.append(boundary[ConvexHull(boundary).vertices])
        except QhullError:continue
    for edge_polygon in edge_polygons:
      for a,b in zip(edge_polygon,np.roll(edge_polygon,-1,axis=0)):
        v=b-a;length=float(np.linalg.norm(v))
        if length<side*.1:continue
        normal=np.array([-v[1],v[0]])/length;sample=a+np.linspace(.12,.88,40)[:,None]*v
        if np.median(ndi.map_coordinates(inside_distance,[sample[:,1],sample[:,0]],order=1))>max(3,pad):continue
        positions=np.stack([sample+sign*distance*normal for sign in (-1,1) for distance in (3,5,8)])
        valid=((positions[:,:,0]>=0)&(positions[:,:,0]<=shape[1]-1)&(positions[:,:,1]>=0)&(positions[:,:,1]<=shape[0]-1)).all(0)
        if valid.sum()<20:continue
        values=np.array([ndi.map_coordinates(gray,[p[valid,1],p[valid,0]],order=1,mode='nearest') for p in positions])
        contrast=float(np.median(abs(np.median(values[:3],axis=0)-np.median(values[3:],axis=0))))
        supported=contrast>=.015
        duplicate=False
        for first,second in supported_edges:
            direction=second-first;direction=direction/np.linalg.norm(direction)
            n=np.array([-direction[1],direction[0]])
            if abs(np.dot(direction,v/length))>.98 and abs(np.dot((a+b)/2-first,n))<=max(3,pad):
                duplicate=True;break
        reviews.append({'edge_xy':[a.tolist(),b.tolist()],'length_px':length,'contrast':contrast,
                        'supported':supported,'same_physical_edge_already_counted':duplicate})
        if supported and not duplicate:supported_edges.append((a,b))
        if supported and not duplicate and abs(v[1])>=abs(v[0]):
            source=(np.array([a,b])+.5)/np.array([shape[1]/w,shape[0]/h])-.5
            margin.append({'points_xy':source.tolist(),'side':0 if (a[0]+b[0])/2<np.mean(polygon[:,0]) else 1})
    return polygon,reviews,supported_edges,margin


def _local_margin_lines(gray,edges,chains,pad):
    """Refine existing broad edge witnesses locally; never create a page/warp."""
    points=np.vstack([c['points'] for chain in chains for c in chain['components']])
    radius=max(3.,max(gray.shape)*.04);offsets=np.linspace(-radius,radius,2*round(radius)+1)
    yy,xx=np.indices(gray.shape);boundary=np.zeros(gray.shape,bool);outside=np.zeros_like(boundary);reviews=[]
    for a,b in edges:
        vector=b-a;length=np.linalg.norm(vector);normal=np.array([-vector[1],vector[0]])/length
        if np.median((points-a)@normal)<0:normal=-normal
        sample=a+np.linspace(.12,.88,40)[:,None]*vector
        positions=sample[:,None,:]+offsets[None,:,None]*normal
        def bands(p):
            values=[];valid=np.ones(p.shape[:-1],bool)
            for sign in (1,-1):
                group=[]
                for distance in (3,5,8):
                    q=p+sign*distance*normal
                    valid&=(q[...,0]>=0)&(q[...,0]<gray.shape[1])&(q[...,1]>=0)&(q[...,1]<gray.shape[0])
                    group.append(ndi.map_coordinates(gray,[q[...,1],q[...,0]],order=1,mode='nearest'))
                values.append(np.median(group,axis=0))
            return values[0]-values[1],valid
        step,valid=bands(positions);score=np.where(valid,step,-np.inf)
        best=score.max(axis=1);good=best>=.015
        if good.sum()<28:continue
        peak=valid&(score>=best[:,None]*.95)
        fitted=(positions*peak[:,:,None]).sum(axis=1)/np.maximum(1,peak.sum(axis=1))[:,None]
        fitted=fitted[good]
        for _ in range(3):
            origin=fitted.mean(0);_,_,vh=np.linalg.svd(fitted-origin,full_matrices=False)
            direction=vh[0];n=np.array([-direction[1],direction[0]])
            residual=abs((fitted-origin)@n);keep=residual<=max(1.5,2.5*np.median(residual))
            if keep.sum()<28:fitted=fitted[:0];break
            fitted=fitted[keep]
        if len(fitted)<28:continue
        origin=fitted.mean(0);_,_,vh=np.linalg.svd(fitted-origin,full_matrices=False)
        direction=vh[0];n=np.array([-direction[1],direction[0]])
        if np.dot(n,normal)<0:n=-n
        normal=n
        ends=origin+np.array([np.dot(a-origin,direction),np.dot(b-origin,direction)])[:,None]*direction
        delta,ok=bands(ends[0]+np.linspace(.12,.88,40)[:,None]*(ends[1]-ends[0]))
        text_distance=(points-origin)@n
        passed=bool(np.linalg.norm(ends[1]-ends[0])>=max(gray.shape)*.1 and ok.sum()>=28 and np.count_nonzero((delta>=.015)&ok)>=28 and text_distance.min()>=0.)
        reviews.append({'edge_xy':ends.tolist(),'measured_span_px':float(np.linalg.norm(ends[1]-ends[0])),'broad_contrast':float(np.median(delta[ok])) if ok.any() else None,
                        'supported_samples':int(np.count_nonzero((delta>=.015)&ok)),
                        'minimum_text_interior_distance':float(text_distance.min()),'accepted':passed})
        if not passed:continue
        extent=np.sort((ends-origin)@direction)
        corners=np.array([[0,0],[gray.shape[1]-1,0],[0,gray.shape[0]-1],[gray.shape[1]-1,gray.shape[0]-1]])
        span=(corners-origin)@direction;locations=np.arange(np.floor(span.min()),np.ceil(span.max())+1)
        continued,valid=bands(origin+locations[:,None]*direction)
        supported=ndi.binary_closing((continued>=.015)&valid,structure=np.ones(2*pad+1))
        labels,_=ndi.label(supported);middle=int(np.argmin(abs(locations-extent.mean())))
        if labels[middle]:
            connected=locations[labels==labels[middle]]
            extent[0]=min(extent[0],connected.min());extent[1]=max(extent[1],connected.max())
        reviews[-1]['verified_continuation_edge_xy']=(origin+extent[:,None]*direction).tolist()
        along=(xx-origin[0])*direction[0]+(yy-origin[1])*direction[1]
        within=(along>=extent[0]-radius)&(along<=extent[1]+radius)
        signed=(xx-origin[0])*n[0]+(yy-origin[1])*n[1]
        boundary|=within&(abs(signed)<=max(1.,pad*.3))
        outside|=within&(signed<-1)&(signed>=-max(4*pad,np.ceil(max(gray.shape)*.1)))
    return boundary,outside,reviews


def compact_text_components(gray,eligible=None):
    """Return whole original compact weak CC ink, independent of row proposals."""
    if eligible is None:eligible=np.ones(gray.shape,bool)
    residual,components=_weak_components(gray);compact_points=np.zeros(gray.shape,bool);compact=[]
    for c in components:
        points=c['points'];x,y=points[:,0],points[:,1]
        if not eligible[y,x].any():continue
        x0,y0,x1,y1=c['box'];reach=max(5,c['height'],x1-x0)
        xa,xb=max(0,x0-reach),min(gray.shape[1],x1+reach)
        ya,yb=max(0,y0-reach),min(gray.shape[0],y1+reach)
        patch=residual[ya:yb,xa:xb];ring=np.ones(patch.shape,bool);ring[y0-ya:y1-ya,x0-xa:x1-xa]=False
        signs=[float((patch[ring]>=.02).mean()),float((patch[ring]<=-.02).mean())]
        steps=[float((abs(np.diff(patch,axis=axis))>.02).mean()) for axis in (0,1)]
        texture=min(signs)>=.04 and sum(signs)>=.16 and min(steps)>=.25
        if not texture:compact_points[y,x]=True
        compact.append({'bbox_xyxy':c['box'].tolist(),'pixels':len(x),'protected':not texture,
                        'surrounding_positive_negative_fraction':signs,'two_axis_step_fractions':steps})
    return compact_points,compact


def _local_exterior_evidence(gray,masks,source_shape,pad):
    """Certify only a bounded consensus-exterior band, never a page support."""
    union=masks[0]|masks[1]
    try:_,reviews,edges,_=_boundary_evidence(gray,union,masks,pad,source_shape)
    except QhullError:return None,{'reason':'no_visible_boundary'}
    if len(edges)<2:return None,{'reason':'insufficient_visible_boundary','long_edge_reviews':reviews}
    text=independent_text_evidence(gray)
    coverage,crossing=_text_coverage(gray,union,padding=pad,_evidence=text)
    if not coverage['passed']:return None,{'reason':'independent_text_conflict','text_coverage':coverage}
    refined_boundary,line_exterior,line_reviews=_local_margin_lines(gray,edges,text[0],pad)
    yy,xx=np.indices(gray.shape);near=np.zeros(gray.shape,bool);boundary=np.zeros(gray.shape,bool)
    radius=max(4*pad,int(np.ceil(max(gray.shape)*.1)))
    for a,b in edges:
        v=b-a;length=np.linalg.norm(v);t=((xx-a[0])*v[0]+(yy-a[1])*v[1])/(length*length)
        distance=np.hypot(xx-(a[0]+np.clip(t,0,1)*v[0]),yy-(a[1]+np.clip(t,0,1)*v[1]))
        near|=distance<=radius
        boundary|=distance<=max(1.,pad*.3)
    exterior=near&~union
    contour=union^ndi.binary_erosion(union)
    boundary=((ndi.distance_transform_edt(~contour)<=max(1.,pad*.3))&near)|refined_boundary
    # A compact unchained I/short word still vetoes. Only bidirectional dense
    # two-axis texture explains a compact fluctuation as exterior backing.
    text_support=np.zeros(gray.shape,bool);dense_support=np.zeros(gray.shape,bool)
    for chain in text[0]:
        box=chain['box'];glyph=chain['typical_height']
        dense=len(chain['components'])>=6 and box[2]-box[0]>=8*glyph and box[3]-box[1]<=3*glyph
        for component in chain['components']:
            x,y=component['points'].T;text_support[y,x]=True
            if dense:dense_support[y,x]=True
    compact_points,compact=compact_text_components(gray,near)
    veto=crossing|compact_points
    if veto.any():veto=ndi.binary_dilation(veto,iterations=1)
    return {'policy':'bounded_consensus_exterior_with_verified_local_lines_v1','authorization':'whole_candidate_review_only','source_shape':list(source_shape),
            'raster_mask_rle':_rle(union),'certified_exterior_rle':_rle(exterior),
            'certified_boundary_rle':_rle(boundary),
            'verified_line_exterior_rle':_rle(line_exterior),'local_margin_line_reviews':line_reviews,
            'local_margin_line_policy':{'normal_search_radius_side_fraction':.04,'broad_sample_offsets':[3,5,8],
                                        'minimum_supported_samples_of40':28,'maximum_peak_fraction':.95,
                                        'all_text_points_must_be_interior':True},
            'crossing_text_protection_rle':_rle(crossing),
            'independent_compact_text_veto_rle':_rle(veto),
            'independent_compact_text_points_rle':_rle(compact_points),
            'recognized_text_support_rle':_rle(text_support),
            'independent_dense_text_support_rle':_rle(dense_support),
            'full_text_coverage':coverage,'compact_component_reviews':compact,
            'local_boundary_radius_analysis_px':int(radius),'long_edge_reviews':reviews,
            'outside_rule':'outside both scale regions, near an independently visible long edge',
            'compact_texture_rule':{'contrast_step':.02,'minimum_each_polarity_fraction':.04,'minimum_polarity_sum':.16,
                                    'minimum_each_axis_step_fraction':.25},
            'not_authorized_for':['page_support','whitening','slicing','geometry']}, {'reason':'bounded_consensus_exterior_with_text_veto','supported_long_edges':len(edges)}


def raster_paper_candidate(image,*,padding):
    """Return line-only nonquad evidence, or abstain before restricting any pixels."""
    values=np.asarray(image,float)
    if (values.ndim not in (2,3) or (values.ndim==3 and values.shape[2]!=3)
            or not np.isfinite(values).all() or values.min()<0 or values.max()>1):
        raise ValueError('Raster paper evidence expects normalized grayscale/RGB')
    h,w=values.shape[:2];scale=min(1.,600/max(h,w));shape=tuple(max(3,round(s*scale)) for s in (h,w))
    audit={'policy':'multiscale_raster_domain_with_full_text_coverage_v1','line_only':True,
           'analysis_shape':list(shape),'source_shape':[h,w],'source_pixels_changed':False,
           'minimum_area_fraction':.15,'maximum_area_fraction':.95,'minimum_multiscale_iou':.8,
           'minimum_broad_boundary_contrast':.015,'minimum_supported_long_edges':2,
           'minimum_long_edge_fraction':.1,'accepted':False,'reason':None}
    def abstain(reason):audit['reason']=reason;return None,audit
    if min(shape)<32:return abstain('image_too_small')
    small=resize(values,shape,anti_aliasing=True,preserve_range=True) if shape!=(h,w) else values
    gray=small@[.299,.587,.114] if small.ndim==3 else small
    lab=color.rgb2lab(ndi.median_filter(small,size=(5,5,1))) if small.ndim==3 else ndi.median_filter(small,size=5)[:,:,None]*100
    if np.max(np.ptp(lab,axis=(0,1)))<1e-3:return abstain('no_image_boundary')
    side=max(shape);cy,cx=shape[0]//2,shape[1]//2;radius=max(2,round(side/60))
    markers=np.zeros(shape,np.int32);markers[:2]=markers[-2:]=1;markers[:,:2]=markers[:,-2:]=1
    markers[cy-radius:cy+radius,cx-radius:cx+radius]=2
    audit['foreground_seed_centers_yx']=[[cy,cx]]
    masks=[]
    audit['smoothing_sigma_px']=[side/300,side/120]
    for sigma in audit['smoothing_sigma_px']:
        smooth=ndi.gaussian_filter(lab,sigma=(sigma,sigma,0))
        gradient=np.sqrt(sum(filters.scharr(smooth[:,:,i])**2 for i in range(lab.shape[2])))
        masks.append(ndi.binary_fill_holes(segmentation.watershed(gradient,markers)==2))
    fractions=[float(m.mean()) for m in masks];audit['scale_area_fractions']=fractions
    if any(not .15<f<.95 for f in fractions):return abstain('degenerate_or_frame_filling_region')
    mask=masks[0]|masks[1];common=masks[0]&masks[1];iou=float(common.sum()/mask.sum());audit['multiscale_iou']=iou
    if iou<.8:
        local,review=_local_exterior_evidence(gray,masks,(h,w),max(1,int(np.ceil(padding*scale))))
        audit['local_exterior_review']=review
        if local is not None:audit['local_exterior_evidence']=local
        return abstain('scale_disagreement')
    pad=max(1,int(np.ceil(padding*scale)))
    try:polygon,reviews,supported_edges,margin=_boundary_evidence(gray,mask,masks,pad,(h,w))
    except QhullError:return abstain('no_region_boundary')
    audit['long_edge_reviews']=reviews
    if len(supported_edges)<2:return abstain('insufficient_visible_boundary')
    coverage,protection=_text_coverage(gray,mask,padding=pad);audit['text_coverage']=coverage
    if not coverage['passed']:return abstain('independent_text_coverage_conflict_or_no_text')
    source_polygon=(polygon+.5)/np.array([shape[1]/w,shape[0]/h])-.5
    candidate={'support_kind':'raster_domain','image_shape':[h,w],'support_polygon_xy':source_polygon.tolist(),
               'raster_mask_rle':_rle(mask),'crossing_text_protection_rle':_rle(protection),
               'mask_coordinate_frame':'600px analysis pixel centers; nearest resize preserves aligned source grid',
               'safe_padding_source_px':int(padding),'verified_margin_edges':margin,
               'full_text_coverage':coverage,'multiscale_iou':iou,'line_only':True}
    audit.update(accepted=True,reason='multiscale_region_visible_boundaries_and_all_text_chains_covered',
                 supported_long_edges=len(supported_edges))
    return candidate,audit
