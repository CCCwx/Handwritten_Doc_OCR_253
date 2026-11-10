"""Shared, logged input preparation and frozen line crops for deblur evaluation."""

from pathlib import Path
import hashlib
import json

import numpy as np
from PIL import Image, ImageDraw, ImageOps
from scipy import ndimage, signal

from framework.io import read_image, write_image, write_json


def text_mask(image: np.ndarray) -> np.ndarray:
    background = ndimage.grey_closing(image, size=(31, 31))
    contrast = np.maximum(background-image, 0)
    threshold = max(.025, float(np.percentile(contrast, 99))*.25)
    mask = contrast > threshold
    mask[:, :max(2, mask.shape[1]//100)] = False
    mask[:, -max(2, mask.shape[1]//100):] = False
    labels, count = ndimage.label(mask)
    if count:
        sizes = np.bincount(labels.ravel())
        keep = sizes >= 6
        keep[0] = False
        for label, region in enumerate(ndimage.find_objects(labels),1):
            if region is None:
                continue
            height=region[0].stop-region[0].start
            width=region[1].stop-region[1].start
            near_border=region[1].stop < image.shape[1]*.06 or region[1].start > image.shape[1]*.94
            if height > max(60,image.shape[1]*.08) or width > image.shape[1]*.8 or (near_border and height>width*2):
                keep[label]=False
        mask = keep[labels]
    return mask


def deskew(image: np.ndarray) -> tuple[np.ndarray, float]:
    mask = text_mask(image)
    factor = min(1, 640/image.shape[1])
    small = ndimage.zoom(mask.astype(np.uint8), factor, order=0)
    def score(angle):
        rotated = ndimage.rotate(small, angle, reshape=False, order=0, prefilter=False)
        rows = rotated.sum(axis=1).astype(float)
        return float(np.sum(rows*rows))
    coarse = np.arange(-6, 6.01, .5)
    best = float(max(coarse, key=score))
    best = float(max(np.arange(best-.5, best+.501, .1), key=score))
    fill = float(np.median(image))
    out = ndimage.rotate(image, best, reshape=False, order=3, mode="constant", cval=fill, prefilter=True)
    return np.clip(out, 0, 1).astype(np.float32), round(best, 2)


def line_boxes(image: np.ndarray, expected: int | None = None) -> tuple[list[list[int]], dict]:
    mask = text_mask(image)
    projection = ndimage.gaussian_filter1d(mask.sum(axis=1).astype(float), 2)
    active = projection > max(8, projection.max()*.13)
    active = ndimage.binary_closing(active, iterations=4)
    labels, count = ndimage.label(active)
    bands = []
    for label in range(1, count+1):
        ys = np.flatnonzero(labels == label)
        if len(ys) >= 5 and projection[ys].max() > projection.max()*.2:
            bands.append((int(ys[0]), int(ys[-1]+1)))
    mode = "projection"
    if expected is not None and len(bands) != expected:
        typical_height=float(np.median([hi-lo for lo,hi in bands])) if bands else 30.0
        peaks, properties = signal.find_peaks(projection, distance=max(15,int(typical_height*1.5)),
                                              prominence=max(3, projection.max()*.07))
        if len(peaks) < expected:
            raise ValueError(f"Cannot locate {expected} separated lines; found {len(bands)} bands/{len(peaks)} peaks")
        selected = np.sort(peaks[np.argsort(properties['prominences'])[-expected:]])
        midpoints = [0] + [int((a+b)/2) for a, b in zip(selected[:-1], selected[1:])] + [image.shape[0]]
        bands = []
        for peak, lo, hi in zip(selected, midpoints[:-1], midpoints[1:]):
            lo=max(lo,int(peak-max(30,typical_height*1.2)))
            hi=min(hi,int(peak+max(30,typical_height*1.2))+1)
            ys = np.arange(lo, hi)[projection[lo:hi] > max(5, projection[peak]*.10)]
            bands.append((int(ys[0]), int(ys[-1]+1)))
        mode = "known_line_count_peak_fallback"
    boxes = []
    for y0, y1 in bands:
        xs = np.flatnonzero(mask[y0:y1].sum(axis=0) >= 2)
        if not len(xs):
            continue
        boxes.append([max(0, int(xs[0])-16), max(0, y0-24),
                      min(image.shape[1], int(xs[-1])+17), min(image.shape[0], y1+24)])
    return boxes, {"mode": mode, "detected_lines": len(boxes), "expected_lines_used": expected}


def prepare(root: str, output: str, annotations: str, width: int = 1280) -> Path:
    capture_root = Path(root).resolve()
    target = Path(output).resolve()
    target.mkdir(parents=True, exist_ok=True)
    notes = json.loads(Path(annotations).read_text(encoding="utf-8"))
    collection = json.loads((capture_root/'collection.json').read_text(encoding="utf-8"))
    records = []
    for page in collection['pages']:
        actual = notes['pages'][page['page_id']]
        if actual['split'] != page['split']:
            raise ValueError("Annotation/capture splits disagree")
        items = [("clear", page['clean'], None)] + [(c['sample_id'], c['input'], c) for c in page['captures']]
        for name, relative, capture in items:
            sample_id = page['page_id']+'-clear' if capture is None else name
            source = capture_root/relative
            with Image.open(source) as opened:
                im = ImageOps.exif_transpose(opened).convert('L').rotate(notes['rotation_ccw'], expand=True)
                # Same normalized ROI for every capture; no reference-dependent warping.
                w, h = im.size
                crop = [0, 0, w, int(h*.75)]
                im = im.crop(crop)
                im = im.resize((width, round(im.height*width/im.width)), Image.Resampling.LANCZOS)
                gray = np.asarray(im, dtype=np.float32)/255
            gray = np.pad(gray, 32, mode='median')
            gray, angle = deskew(gray)
            boxes, segmentation = line_boxes(gray, expected=len(actual['lines']))
            text_roi=[max(0,min(b[0] for b in boxes)-24), max(0,min(b[1] for b in boxes)-24),
                      min(gray.shape[1],max(b[2] for b in boxes)+24), min(gray.shape[0],max(b[3] for b in boxes)+24)]
            tx0,ty0,tx1,ty1=text_roi
            gray=gray[ty0:ty1,tx0:tx1]
            boxes=[[x0-tx0,y0-ty0,x1-tx0,y1-ty0] for x0,y0,x1,y1 in boxes]
            destination = target/'images'/f'{sample_id}.png'
            write_image(destination, gray)
            stored = read_image(destination, grayscale=True)
            preview = Image.fromarray(np.rint(stored*255).astype(np.uint8)).convert('RGB')
            draw = ImageDraw.Draw(preview)
            for index, (x0,y0,x1,y1) in enumerate(boxes, 1):
                draw.rectangle((x0,y0,x1,y1), outline='red', width=2)
                draw.text((x0+2,y0), str(index), fill='red')
            (target/'line-previews').mkdir(exist_ok=True)
            preview.save(target/'line-previews'/f'{sample_id}.jpg', quality=92)
            with source.open('rb') as stream:
                digest = hashlib.file_digest(stream,'sha256').hexdigest()
            records.append({'sample_id':sample_id, 'page_id':page['page_id'], 'split':page['split'],
                            'source':str(source), 'source_sha256':digest, 'input':str(destination),
                            'kind':'clear' if capture is None else capture['kind'],
                            'nominal_severity':0 if capture is None else capture['severity'],
                            'physical_severity_known':False, 'line_boxes':boxes, 'lines':actual['lines'],
                            'preparation':{'rotation_ccw':notes['rotation_ccw'], 'source_roi':crop,
                                           'resize_width':width, 'deskew_ccw_degrees':angle,
                                           'post_deskew_text_roi':text_roi,
                                           'segmentation':segmentation}, 'aligned':False})
            print(sample_id, 'angle',angle,'lines',len(boxes),flush=True)
    path = target/'records.json'
    write_json(path, {'records':records, 'annotations':str(Path(annotations).resolve()),
                     'annotation_note':'Visually reviewed text, distinct from unverified copy templates',
                     'evaluation':'Frozen input line boxes for all restoration methods; not end-to-end segmentation performance'})
    return path


if __name__ == '__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',default='data/deblur_capture_pilot')
    p.add_argument('--output',default='outputs/deblur-study/prepared')
    p.add_argument('--annotations',default='deblurring/annotations/pilot.json')
    p.add_argument('--width',type=int,default=1280)
    args=p.parse_args()
    print(prepare(args.root,args.output,args.annotations,args.width))
