"""Full-frame, image-only automatic row proposals.

No manual ROI, page corners, row count, reference text, or OCR is accepted. A
bounded shear is used only for analysis; returned quads use source coordinates.
"""
import numpy as np
from scipy import ndimage as ndi, signal
from PIL import Image, ImageDraw
from skimage.transform import resize

POLICY_NAME='automatic_contrast_component_projection_v1'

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
    threshold=max(.04,float(np.percentile(contrast,99))*.30)
    binary=contrast>threshold
    ruling=np.zeros_like(binary);length=max(31,round(w*.06));dx=np.arange(length)
    for a in np.arange(-8,8.01,2):
        dy=np.rint(np.tan(np.deg2rad(a))*(dx-(length-1)/2)).astype(int);dy-=dy.min()
        footprint=np.zeros((int(dy.max())+1,length),bool);footprint[dy,dx]=True
        ruling|=ndi.binary_opening(binary,structure=footprint)
    binary&=~ruling
    border=max(2,round(min(h,w)*.01));binary[:border]=binary[-border:]=False;binary[:,:border]=binary[:,-border:]=False
    labels,count=ndi.label(binary,structure=np.ones((3,3)));sizes=np.bincount(labels.ravel());keep=np.zeros(count+1,bool);components=[]
    for lab,region in enumerate(ndi.find_objects(labels),1):
        if region is None:continue
        y,x=region;ch=y.stop-y.start;cw=x.stop-x.start;area=int(sizes[lab])
        if area<4 or ch<2 or ch>max(45,h*.045) or cw>w*.25 or cw>max(16,ch*10):continue
        if min(ch,cw)>4 and area/(ch*cw)>.75:continue
        if float(np.median(background[region][labels[region]==lab]))<.48:continue
        keep[lab]=True;components.append((lab,x.start,y.start,x.stop,y.stop,area))
    mask=keep[labels];ys,xs=np.where(mask)
    diagnostics={'policy':POLICY_NAME,'status':'no_rows','detected_line_count':0,'automatic':True,'manual_inputs_used':False,'image_shape':list(original.shape),'analysis_shape':[h,w],'contrast_threshold':threshold,'ruling_mask_pixels':int(ruling.sum()),'components_before_filter':count,'components_after_filter':len(components),'rows':[],'warnings':[]}
    overlay=Image.fromarray(np.rint(np.clip(original,0,1)*255).astype('uint8')).convert('RGB')
    if len(components)<4:return [],diagnostics,overlay
    heights=np.array([c[4]-c[2] for c in components]);typical=float(np.percentile(heights,75));sigma=max(.8,typical*.18)
    offset=int(np.ceil(np.tan(np.deg2rad(10))*w/2))+2
    def projection(angle):
        slope=np.tan(np.deg2rad(angle));positions=np.rint(ys-slope*(xs-(w-1)/2)+offset).astype(int)
        return ndi.gaussian_filter1d(np.bincount(positions,minlength=h+offset*2).astype(float),sigma)
    angles=np.arange(-10,10.01,.25);scores=[float(np.sum(projection(a)**2)) for a in angles];angle=float(angles[int(np.argmax(scores))]);slope=float(np.tan(np.deg2rad(angle)));projection_values=projection(angle)
    peaks,props=signal.find_peaks(projection_values,distance=max(4,round(typical*1.15)),prominence=max(5,float(projection_values.max())*.10))
    diagnostics.update(analysis_angle_degrees=angle,typical_component_height=typical,projection_sigma=sigma,peak_count=len(peaks))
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
        xx=xx[inliers];yy=yy[inliers]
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
        poly=np.array([[x0,fit[0]*x0+fit[1]+lower-pad],[x1,fit[0]*x1+fit[1]+lower-pad],[x1,fit[0]*x1+fit[1]+upper+pad],[x0,fit[0]*x0+fit[1]+upper+pad]])
        poly[:,1]=np.clip(poly[:,1],0,h-1)
        if np.any(poly[2:,1]<=poly[[1,0],1]):continue
        scale=np.array([original_shape[1]/w,original_shape[0]/h]);poly=(poly+.5)*scale-.5;poly[:,0]=np.clip(poly[:,0],0,original_shape[1]-1);poly[:,1]=np.clip(poly[:,1],0,original_shape[0]-1)
        polygons.append(poly.tolist());diagnostics['rows'].append({'components':len(chosen),'ink_pixels':int(sum(c[5] for c in chosen)),'analysis_peak_y':int(peak-offset),'analysis_line_center_y':float(fit[0]*(w-1)/2+fit[1]),'source_quad':poly.tolist()})
    order=np.argsort([r['analysis_line_center_y'] for r in diagnostics['rows']]);polygons=[polygons[i] for i in order];diagnostics['rows']=[diagnostics['rows'][i] for i in order]
    diagnostics['detected_line_count']=len(polygons);diagnostics['status']='ok' if len(polygons)>1 else 'single_row' if polygons else 'no_rows'
    pen=ImageDraw.Draw(overlay)
    for i,poly in enumerate(polygons):pen.polygon([tuple(p) for p in poly],outline='red',width=2);pen.text(tuple(poly[0]),str(i+1),fill='red')
    return polygons,diagnostics,overlay
