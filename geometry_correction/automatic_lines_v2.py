"""Full-frame, image-only automatic row proposals.

No manual ROI, page corners, row count, reference text, or OCR is accepted. A
bounded shear is used only for analysis; returned quads use source coordinates.
"""
import numpy as np
from scipy import ndimage as ndi, signal
from PIL import Image, ImageDraw
from skimage.transform import resize
from .text_region import page_support
from .line_extent import _long_rule_grid

POLICY_NAME='automatic_page_supported_local_contrast_projection_v3'


def _weighted_height(components):
    # Tiny punctuation/ruling dots stay eligible for rows, but cannot set glyph scale.
    components=[c for c in components if c[4]-c[2]>=4] or components
    heights=np.array([c[4]-c[2] for c in components],float)
    areas=np.array([c[5] for c in components],float)
    order=np.argsort(heights);weights=np.cumsum(areas[order])
    return float(heights[order[np.searchsorted(weights,weights[-1]*.75)]])


def _hole_support(gray, typical, support=None, components=None):
    """Find filled disks before estimating glyph height; follow the paper edge."""
    support=np.ones(gray.shape,bool) if support is None else support
    # A paper-scale closing fills a hole even when it is larger than the letters.
    background=ndi.grey_closing(gray,size=max(31,2*round(min(gray.shape)*.04)+1))
    dark=gray<background-.15
    labels,_=ndi.label(dark,structure=np.ones((3,3)));candidates=[]
    h,w=gray.shape
    left=np.argmax(support,axis=1);right=w-1-np.argmax(support[:,::-1],axis=1)
    for lab,box in enumerate(ndi.find_objects(labels),1):
        if box is None:continue
        y,x=box;ch=y.stop-y.start;cw=x.stop-x.start;area=int(np.count_nonzero(labels[box]==lab))
        if not (ch>=5 and .65<cw/ch<1.55 and area/(ch*cw)>.65):continue
        cy=(y.start+y.stop-1)//2;cx=(x.start+x.stop-1)/2
        if not support[box].any():continue
        distances=(abs(cx-left[cy]),abs(right[cy]-cx));side=int(np.argmin(distances));relative=distances[side]/max(ch,cw)
        if relative>2.5:continue
        candidates.append(((lab,x.start,y.start,x.stop,y.stop,area),side,float(relative)))
    repeated=[]
    for c in candidates:
        box,side,relative=c;ch=box[4]-box[2]
        aligned=[d for d in candidates if d[1]==side and abs(d[2]-relative)<.9 and .7<((d[0][4]-d[0][2])/ch)<1.4]
        if len(aligned)>=3:repeated.append(box)
    if components is not None:
        def outside_disks(c):
            return not any(max(0,min(c[3],d[3])-max(c[1],d[1]))*max(0,min(c[4],d[4])-max(c[2],d[2]))>
                           .5*(c[3]-c[1])*(c[4]-c[2]) for d in repeated)
        glyphs=[c for c in components if outside_disks(c)]
        if glyphs:typical=_weighted_height(glyphs)
    keep=[c for c in repeated if c[4]-c[2]>=typical*.8]
    allowed=np.ones(gray.shape,bool)
    for c in keep:allowed[max(0,c[2]-2):min(h,c[4]+2),max(0,c[1]-2):min(w,c[3]+2)]=False
    return allowed,{'policy':'large_filled_disks_repeated_along_paper_support_edge','minimum_height_ratio':.8,
                    'minimum_fill':.65,'minimum_aligned_disks':3,'maximum_edge_distance_in_disk_sizes':2.5,
                    'glyph_height_excluding_disks':typical,'disk_candidates':len(candidates),
                    'repeated_disk_candidates':len(repeated),'rejected_bboxes_xyxy':[list(c[1:5]) for c in keep]}

def propose_guides(image):
    """Return ``(source_quads, diagnostics, PIL_overlay)`` in reading order.

    Input is finite normalized float or uint8 grayscale/RGB. Blank/unsupported
    pages return an empty list and explicit status; a single supported row is
    returned normally with status ``single_row``. More than 64 density peaks
    returns ``too_many_rows`` without silently truncating proposals. This is an
    exploratory component/projection baseline; clutter and merges remain errors.
    """
    values=np.asarray(image)
    if values.ndim not in (2,3) or (values.ndim==3 and values.shape[2]!=3) or min(values.shape[:2])<3:
        raise ValueError('Expected grayscale HxW or RGB HxWx3 image')
    if not (values.dtype==np.uint8 or np.issubdtype(values.dtype,np.floating)) or not np.isfinite(values).all():
        raise ValueError('Expected finite uint8 or float image')
    if np.issubdtype(values.dtype,np.floating) and (values.min()<0 or values.max()>1):raise ValueError('Float image values must be in [0,1]')
    original=values.astype(np.float32)/(255 if values.dtype==np.uint8 else 1)
    gray=original@[.299,.587,.114] if original.ndim==3 else original
    original_shape=gray.shape;factor=min(1.,1280/max(gray.shape))
    if factor<1:gray=resize(gray,tuple(max(3,round(s*factor)) for s in gray.shape),anti_aliasing=True,preserve_range=True)
    h,w=gray.shape;background=ndi.grey_closing(gray,size=31);contrast=np.maximum(background-gray,0)
    support,support_info=page_support(original)
    if support.shape!=gray.shape:support=resize(support,gray.shape,order=0,preserve_range=True,anti_aliasing=False).astype(bool)
    threshold=max(.04,float(np.percentile(contrast,99))*.30)
    binary=contrast>threshold
    ruling=np.zeros_like(binary);length=max(31,round(w*.06));dx=np.arange(length)
    for a in np.arange(-8,8.01,2):
        dy=np.rint(np.tan(np.deg2rad(a))*(dx-(length-1)/2)).astype(int);dy-=dy.min()
        footprint=np.zeros((int(dy.max())+1,length),bool);footprint[dy,dx]=True
        ruling|=ndi.binary_opening(binary,structure=footprint)
    grid_mask,grid_audit=_long_rule_grid(binary&support,max_glyph_height=max(45.,h*.045))
    ruling|=grid_mask
    binary&=~ruling
    binary&=support
    border=max(2,round(min(h,w)*.01));binary[:border]=binary[-border:]=False;binary[:,:border]=binary[:,-border:]=False
    labels,count=ndi.label(binary,structure=np.ones((3,3)));sizes=np.bincount(labels.ravel());keep=np.zeros(count+1,bool);oversized=np.zeros(count+1,bool);components=[]
    for lab,region in enumerate(ndi.find_objects(labels),1):
        if region is None:continue
        y,x=region;ch=y.stop-y.start;cw=x.stop-x.start;area=int(sizes[lab])
        large=ch>max(45,h*.045) or cw>w*.25 or cw>max(16,ch*10)
        if large:oversized[lab]=True
        if area<4 or ch<2 or large:continue
        if min(ch,cw)>4 and area/(ch*cw)>.75:continue
        # Local contrast and glyph structure remain valid on shadowed paper.
        keep[lab]=True;components.append((lab,x.start,y.start,x.stop,y.stop,area))
    preliminary_height=_weighted_height(components) if components else 0.
    holes,hole_info=_hole_support(gray,preliminary_height,support,components) if preliminary_height else (np.ones(gray.shape,bool),{'rejected_bboxes_xyxy':[]})
    support&=holes
    oversized_mask=oversized[labels]&support
    grid_y,grid_x=np.indices(gray.shape)
    components=[c for c in components if np.mean(support[c[2]:c[4],c[1]:c[3]][labels[c[2]:c[4],c[1]:c[3]]==c[0]])>=.8]
    keep[:]=False
    for c in components:keep[c[0]]=True
    mask=keep[labels];ys,xs=np.where(mask)
    diagnostics={'policy':POLICY_NAME,'status':'no_rows','detected_line_count':0,'automatic':True,'manual_inputs_used':False,'image_shape':list(original.shape),'analysis_shape':[h,w],'contrast_threshold':threshold,'component_brightness_policy':{'absolute_background_minimum':None,'foreground_evidence':'local_closing_contrast_with_existing_shape_paper_ruling_and_glyph_chain_guards','source_pixels_changed':False},'grid_ruling':grid_audit,'ruling_mask_pixels':int(ruling.sum()),'components_before_filter':count,'components_after_filter':len(components),'page_support':support_info,'punch_holes':hole_info,'rows':[],'rejected_rows':[],'warnings':[]}
    overlay=Image.fromarray(np.rint(np.clip(original,0,1)*255).astype('uint8')).convert('RGB')
    if len(components)<4:return [],diagnostics,overlay
    typical=_weighted_height(components)
    projection_heights=[c[4]-c[2] for c in components]
    projection_height=float(np.percentile(projection_heights,75)) if projection_heights else typical
    sigma=max(.8,projection_height*.18)
    offset=int(np.ceil(np.tan(np.deg2rad(10))*w/2))+2
    def projection(angle):
        slope=np.tan(np.deg2rad(angle));positions=np.rint(ys-slope*(xs-(w-1)/2)+offset).astype(int)
        return ndi.gaussian_filter1d(np.bincount(positions,minlength=h+offset*2).astype(float),sigma)
    angles=np.arange(-10,10.01,.25);scores=[float(np.sum(projection(a)**2)) for a in angles];angle=float(angles[int(np.argmax(scores))]);slope=float(np.tan(np.deg2rad(angle)));projection_values=projection(angle)
    peaks,props=signal.find_peaks(projection_values,distance=max(4,round(projection_height*1.15)),prominence=max(5,float(projection_values.max())*.10))
    diagnostics.update(analysis_angle_degrees=angle,typical_component_height=typical,height_estimator='area_weighted_height_percentile75_above3px',height_scale_minimum_component_height=4,projection_component_height=projection_height,projection_height_estimator='unweighted_component_height_percentile75_all_components',projection_minimum_peak_distance=max(4,round(projection_height*1.15)),minimum_tall_glyph_height=max(4.,typical*.45),minimum_tall_components=3,projection_sigma=sigma,peak_count=len(peaks),oversized_fragment_policy={'paper_support_required':True,'axes':'horizontal_only','minimum_height_px':4,'minimum_width_px':max(8,projection_height*.75),'minimum_width_height_ratio':.75,'minimum_ink_pixels':max(12,projection_height**2*.15)})
    if len(peaks)>64:
        diagnostics['warnings'].append('More than64 density peaks; automatic proposal unsupported');diagnostics['status']='too_many_rows';return [],diagnostics,overlay
    component_y=np.array([(c[2]+c[4]-1)/2-slope*((c[1]+c[3]-1)/2-(w-1)/2)+offset for c in components])
    boundaries=[0]+[int(a+np.argmin(projection_values[a:b+1])) for a,b in zip(peaks[:-1],peaks[1:])]+[len(projection_values)-1] if len(peaks) else []
    polygons=[]
    for i,peak in enumerate(peaks):
        radius=max(5,typical*1.4)
        lo=max(boundaries[i],peak-radius);hi=min(boundaries[i+1],peak+radius)
        selected=np.flatnonzero((component_y>=lo)&(component_y<hi))
        if len(selected)<5:continue
        chosen=[components[j] for j in selected]
        xx=np.array([(c[1]+c[3]-1)/2 for c in chosen]);yy=np.array([(c[2]+c[4]-1)/2 for c in chosen]);weights=np.ones(len(chosen))
        x0=min(c[1] for c in chosen);x1=max(c[3] for c in chosen)-1
        if x1-x0<max(45,w*.18):continue
        # Source-frame line direction is estimated from image components only.
        intercept=float(np.median(yy-slope*xx));inliers=abs(yy-(slope*xx+intercept))<=max(3,typical*.6)
        chosen=[c for c,k in zip(chosen,inliers) if k]
        if len(chosen)<5:continue
        tall=sum(c[4]-c[2]>=max(4.,typical*.45) for c in chosen)
        if tall<3:
            diagnostics['rejected_rows'].append({'analysis_peak_y':int(peak-offset),'reason':'insufficient_tall_glyph_support','tall_components':tall,'components':len(chosen)})
            continue
        # Lowercase x-height can be much smaller than the ascender-based scale.
        anchors=[c for c in chosen if c[4]-c[2]>=max(4.,projection_height*.30)]
        # Sparse paper-edge marks and tiny ruling dots must not anchor the hull.
        chains=[]
        for c in sorted(anchors,key=lambda c:c[1]):
            if not chains or c[1]-max(d[3] for d in chains[-1])>typical*2.5:chains.append([])
            chains[-1].append(c)
        chain_support=[{'components':len(chain),'x0':min(c[1] for c in chain),
                        'x1':max(c[3] for c in chain),'ink_pixels':int(sum(c[5] for c in chain))}
                       for chain in chains]
        for item in chain_support:
            item['substantial']=(item['x1']-item['x0']>=typical*.75 and
                                 item['ink_pixels']>=typical**2*(.15 if item['components']>=2 else .5))
        substantial=[item for item in chain_support if item['substantial']]
        # One word may be a connected component; gaps must not discard other words.
        if substantial:
            body_left=min(item['x0'] for item in substantial);body_right=max(item['x1'] for item in substantial)
            for item in chain_support:item['kept']=item['substantial'] or (item['x0']>=body_left and item['x1']<=body_right)
        else:
            for item in chain_support:item['kept']=True
        chosen=[c for chain,item in zip(chains,chain_support) if item['kept'] for c in chain]
        if len(chosen)<3:continue
        xx=np.array([(c[1]+c[3]-1)/2 for c in chosen]);yy=np.array([(c[2]+c[4]-1)/2 for c in chosen])
        x0=min(c[1] for c in chosen);x1=max(c[3] for c in chosen)-1
        if x1-x0<max(45,w*.18):continue
        fit=[slope,float(np.median(yy-slope*xx))]
        if abs(fit[0])>np.tan(np.deg2rad(12)):continue
        residuals=[]
        for c in chosen:
            lab,a,b,aa,bb,area=c;cy,cx=np.where(labels[b:bb,a:aa]==lab);cx=cx+a;cy=cy+b
            residuals.extend((cy-(fit[0]*cx+fit[1])).tolist())
        lower,upper=np.percentile(residuals,[1,99]);pad=max(3,typical*.20)
        x0=max(0,x0-pad);x1=min(w-1,x1+pad)
        extensions=[]
        # A page fold can connect genuine words across rows into one oversized CC.
        if support_info['status']=='paper_supported' and oversized_mask.any():
            aligned=grid_y-slope*(grid_x-(w-1)/2)+offset
            fragments=oversized_mask&(aligned>=lo)&(aligned<hi)
            local_labels,_=ndi.label(fragments,structure=np.ones((3,3)))
            for lab,box in enumerate(ndi.find_objects(local_labels),1):
                if box is None:continue
                by,bx=box;ch=by.stop-by.start;cw=bx.stop-bx.start
                area=int(np.count_nonzero(local_labels[box]==lab))
                if ch>=4 and cw>=ch*.75 and cw>=max(8,projection_height*.75) and area>=max(12,projection_height**2*.15):
                    x0=min(x0,max(0,bx.start-pad));x1=max(x1,min(w-1,bx.stop-1+pad))
                    extensions.append({'bbox':[bx.start,by.start,bx.stop,by.stop],'ink_pixels':area})
        poly=np.array([[x0,fit[0]*x0+fit[1]+lower-pad],[x1,fit[0]*x1+fit[1]+lower-pad],[x1,fit[0]*x1+fit[1]+upper+pad],[x0,fit[0]*x0+fit[1]+upper+pad]])
        poly[:,1]=np.clip(poly[:,1],0,h-1)
        if np.any(poly[2:,1]<=poly[[1,0],1]):continue
        polygons.append(poly.tolist());diagnostics['rows'].append({'components':len(chosen),'ink_pixels':int(sum(c[5] for c in chosen)),'analysis_peak_y':int(peak-offset),'analysis_line_center_y':float(fit[0]*(w-1)/2+fit[1]),'glyph_anchor_chain_count':len(chains),'glyph_anchor_minimum_height':max(4.,projection_height*.30),'glyph_anchor_gap_limit_px':typical*2.5,'glyph_chain_support':chain_support,'glyph_chain_fallback_all':not substantial,'glyph_chain_minimum_span_px':typical*.75,'glyph_chain_minimum_ink_per_height_squared':{'multiple_components':.15,'connected_word':.5},'oversized_fragment_extensions':extensions,'source_quad':poly.tolist()})
    order=np.argsort([r['analysis_line_center_y'] for r in diagnostics['rows']]);polygons=[polygons[i] for i in order];diagnostics['rows']=[diagnostics['rows'][i] for i in order]
    if polygons:
        from .line_extent import extend_line_extents
        polygons,extent=extend_line_extents(gray,np.asarray(polygons),typical_height=typical,allowed_mask=support)
        diagnostics['extent']=extent
        scale=np.array([original_shape[1]/w,original_shape[0]/h])
        polygons=(np.asarray(polygons)+.5)*scale-.5
        polygons[:,:,0]=np.clip(polygons[:,:,0],0,original_shape[1]-1);polygons[:,:,1]=np.clip(polygons[:,:,1],0,original_shape[0]-1)
        polygons=polygons.tolist()
        for row,quad in zip(diagnostics['rows'],polygons):row['source_quad']=quad
    diagnostics['detected_line_count']=len(polygons);diagnostics['status']='ok' if len(polygons)>1 else 'single_row' if polygons else 'no_rows'
    pen=ImageDraw.Draw(overlay)
    for i,poly in enumerate(polygons):pen.polygon([tuple(p) for p in poly],outline='red',width=2);pen.text(tuple(poly[0]),str(i+1),fill='red')
    return polygons,diagnostics,overlay
