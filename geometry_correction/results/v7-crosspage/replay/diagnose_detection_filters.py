"""Post-hoc replay of one frozen filtering stage; no new policy or OCR."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy import ndimage as ndi

BASE = Path('/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an')
ROOT = Path('/Users/charleszhng/Documents/Codex/Handwritten_Doc_OCR_253')
S = BASE / 'outputs/geometry-crosspage-v7-20261129'
sys.path.insert(0, str(ROOT))
from framework.io import read_image
from geometry_correction.text_region import page_support


def main():
    records = []
    for sid in ('writer1-p08-clear', 'writer1-p08-shadow-hard-dark'):
        for method in ('raw', 'gs'):
            record_path = S / f'evaluation/{method}/{sid}/record.json'
            record = json.loads(record_path.read_text())
            image = read_image(S / record['final_image_path'])
            diag = record['detector_diagnostics']
            assert list(image.shape[:2]) == diag['analysis_shape']
            gray = image @ [.299, .587, .114]
            h, w = gray.shape
            background = ndi.grey_closing(gray, size=31)
            contrast = np.maximum(background-gray, 0)
            threshold = max(.04, float(np.percentile(contrast,99))*.30)
            assert threshold == diag['contrast_threshold']
            binary = contrast > threshold
            ruling = np.zeros_like(binary); length=max(31,round(w*.06)); dx=np.arange(length)
            for a in np.arange(-8,8.01,2):
                dy=np.rint(np.tan(np.deg2rad(a))*(dx-(length-1)/2)).astype(int);dy-=dy.min()
                footprint=np.zeros((int(dy.max())+1,length),bool);footprint[dy,dx]=True
                ruling |= ndi.binary_opening(binary,structure=footprint)
            assert int(ruling.sum()) == diag['ruling_mask_pixels']
            support, support_info = page_support(image)
            assert support_info == diag['page_support']
            binary &= ~ruling; binary &= support
            border=max(2,round(min(h,w)*.01))
            binary[:border]=binary[-border:]=False; binary[:,:border]=binary[:,-border:]=False
            labels, count=ndi.label(binary,structure=np.ones((3,3)))
            assert count == diag['components_before_filter']
            sizes=np.bincount(labels.ravel()); structural=0; brightness_rejected=0; accepted=0; medians=[]
            for lab, region in enumerate(ndi.find_objects(labels),1):
                if region is None: continue
                y,x=region; ch=y.stop-y.start;cw=x.stop-x.start;area=int(sizes[lab])
                large=ch>max(45,h*.045) or cw>w*.25 or cw>max(16,ch*10)
                if area<4 or ch<2 or large: continue
                if min(ch,cw)>4 and area/(ch*cw)>.75: continue
                structural += 1
                median=float(np.median(background[region][labels[region]==lab]));medians.append(median)
                if median<.48: brightness_rejected += 1
                else: accepted += 1
            if sid.endswith('hard-dark'):
                assert accepted == diag['components_after_filter'] == 0
            records.append({'sample_id': sid, 'method': method,
                'components_before_any_filter': count, 'components_passing_size_shape_filters': structural,
                'then_removed_by_absolute_background_floor_0_48': brightness_rejected,
                'accepted_before_hole_support_filter': accepted,
                'saved_after_hole_support_filter': diag['components_after_filter'],
                'median_background_quantiles': np.quantile(medians,[0,.25,.5,.75,1]).tolist() if medians else [],
                'source_record_sha256': hashlib.sha256(record_path.read_bytes()).hexdigest(),
                'inference_or_parameter_changes': False})
    output={'role':'Post-hoc diagnostic replay of frozen existing component filters, not a policy experiment or OCR',
        'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'records':records,
        'conclusion':'For the deep-shadow raw/GS cases every size/shape-eligible component is removed by the existing absolute background<.48 rule. No alternative threshold is evaluated. This does not quantify how many removed components are actual ink on other images.'}
    (S/'component-filter-diagnosis.json').write_text(json.dumps(output,indent=2)+'\n')
    print(json.dumps(output,indent=2),flush=True)


if __name__=='__main__': main()
