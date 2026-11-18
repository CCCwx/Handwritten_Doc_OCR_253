"""Shared projection-based line proposals; inspect previews before evaluation."""

import numpy as np
from scipy import ndimage, signal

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
