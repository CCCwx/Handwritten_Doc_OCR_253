"""Conservative Gaussian edge-spread heuristic, not a calibrated blind estimator."""

import numpy as np
from scipy import ndimage
from functools import lru_cache

from .psf import motion_psf


def to_gray(image: np.ndarray) -> np.ndarray:
    return image if image.ndim == 2 else np.einsum("...c,c->...", image, [0.2126, 0.7152, 0.0722])


def estimate_gaussian_blur(image: np.ndarray) -> dict:
    """Fit gradient-lobe second moments along local edge normals.

    Use strong separated edges only. Paired stroke edges and textured paper can
    bias estimates: diagnostics always retain the sample count and warning.
    Laplacian variance is a separate sharpness feature, never interpreted as σ.
    """
    gray = to_gray(image).astype(np.float64)
    score = float(ndimage.laplace(gray, mode="reflect").var())
    smooth = ndimage.gaussian_filter(gray, 0.5)
    gy, gx = np.gradient(smooth)
    strength = np.hypot(gx, gy)
    max_strength = float(strength.max())
    result = {"laplacian_variance": score, "model": "gaussian_edge_spread_heuristic",
              "calibrated": False, "warnings": []}
    if max_strength < 0.005 or min(gray.shape) < 25:
        result.update(sigma=1.0, edge_samples=0, confidence=0.0)
        result["warnings"].append("Insufficient edge evidence; uncalibrated sigma=1 fallback")
        return result
    peaks = (strength == ndimage.maximum_filter(strength, size=7)) & (strength > max(0.01, max_strength * 0.2))
    peaks[:10] = peaks[-10:] = False
    peaks[:, :10] = peaks[:, -10:] = False
    coords = np.argwhere(peaks)
    if len(coords) > 512:
        coords = coords[np.argsort(strength[coords[:, 0], coords[:, 1]])[-512:]]
    estimates = []
    offsets = np.linspace(-8, 8, 65)
    for y, x in coords:
        magnitude = strength[y, x]
        normal_y, normal_x = gy[y, x] / magnitude, gx[y, x] / magnitude
        sample_coords = np.array([y + offsets * normal_y, x + offsets * normal_x])
        profile = (ndimage.map_coordinates(gy, sample_coords, order=1) * normal_y
                   + ndimage.map_coordinates(gx, sample_coords, order=1) * normal_x)
        # Stop the positive lobe at its first sign reversal / low-gradient valley.
        center = len(offsets) // 2
        threshold = profile[center] * 0.08
        lo, hi = center, center
        while lo > 0 and profile[lo - 1] > threshold:
            lo -= 1
        while hi + 1 < len(profile) and profile[hi + 1] > threshold:
            hi += 1
        weight = np.maximum(profile[lo:hi + 1], 0)
        if weight.sum() <= 0 or hi - lo < 3:
            continue
        positions = offsets[lo:hi + 1]
        mean = np.average(positions, weights=weight)
        variance = np.average((positions - mean)**2, weights=weight)
        estimates.append(np.sqrt(max(variance - 0.5**2, 0.35**2)))
    sigma = float(np.clip(np.median(estimates) if estimates else 1.0, 0.35, 4.0))
    result.update(sigma=sigma, edge_samples=len(estimates), confidence=float(min(len(estimates)/50, 1)))
    result["warnings"].append("Gaussian-only heuristic; validate on tuning pages. Does not identify motion blur.")
    return result


def _spectral_residual(power: np.ndarray) -> np.ndarray:
    log_power = np.log(np.maximum(power, max(float(power.max())*1e-6, 1e-14)))
    return log_power - ndimage.gaussian_filter(log_power, 2.0, mode='wrap')


@lru_cache(maxsize=4)
def _motion_templates(size: int):
    frequency = np.fft.fftfreq(size)
    fy, fx = np.meshgrid(frequency, frequency, indexing='ij')
    radius = np.hypot(fx, fy)
    valid = (radius > .07) & (radius < .47) & (np.abs(fx) > .02) & (np.abs(fy) > .02)
    parameters, vectors = [], []
    for length in range(3, 20, 2):
        for angle in range(0, 180, 10):
            transfer = np.abs(np.fft.fft2(motion_psf(length, angle), s=(size,size)))**2
            vector = _spectral_residual(transfer)[valid]
            vector = vector-vector.mean()
            norm = np.linalg.norm(vector)
            vectors.append((vector/max(norm,1e-12)).astype(np.float32))
            parameters.append((float(length),float(angle)))
    return np.stack(vectors), parameters, valid


def estimate_motion_blur(image: np.ndarray, size: int = 128) -> dict:
    """Match whitened patch power spectra to line-PSF zero patterns.

    A coarse, explicitly confidence-scored search, not a guarantee of camera PSF
    recovery. Multiple/spatially varying motion and texture can violate the model.
    Angles follow image coordinates, matching motion_psf.
    """
    gray = to_gray(image).astype(np.float64)
    if min(gray.shape) < size:
        return {'length':3.0,'angle':0.0,'spectral_score':0.0,'patches':0,
                'warnings':['Insufficient support for spectral motion estimation']}
    candidates = []
    for y in range(0,gray.shape[0]-size+1,max(32,size//2)):
        for x in range(0,gray.shape[1]-size+1,max(32,size//2)):
            patch=gray[y:y+size,x:x+size]
            candidates.append((float(patch.var()),patch))
    candidates.sort(key=lambda item:item[0],reverse=True)
    patches = [patch for variance,patch in candidates[:32] if variance > 1e-4]
    if not patches:
        return {'length':3.0,'angle':0.0,'spectral_score':0.0,'patches':0,
                'warnings':['No textured patches for spectral motion estimation']}
    window=np.outer(np.hanning(size),np.hanning(size))
    power=np.mean([np.abs(np.fft.fft2((patch-patch.mean())*window))**2 for patch in patches],axis=0)
    bank,parameters,valid=_motion_templates(size)
    vector=_spectral_residual(power)[valid]
    vector=vector-vector.mean()
    vector=(vector/max(np.linalg.norm(vector),1e-12)).astype(np.float32)
    scores=bank@vector
    best=int(np.argmax(scores))
    length,angle=parameters[best]
    return {'length':length,'angle':angle,'spectral_score':float(scores[best]),
            'score_above_median':float(scores[best]-np.median(scores)), 'patches':len(patches),
            'warnings':['Coarse line-PSF spectral fit; mixed or spatially varying blur may not match']}
