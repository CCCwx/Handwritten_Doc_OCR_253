"""Conservative image-only page support; never crops or rectifies RGB pixels."""
import numpy as np
from scipy import ndimage as ndi
from PIL import Image, ImageDraw

from .regions import region_candidates
from .paper_domain import raster_paper_candidate, candidate_mask

POLICY_NAME = 'image_page_support_v1'


def page_support(image):
    """Return a broad boolean support mask and JSON-safe evidence diagnostics.

    Uncertain or border-filling pages use full-frame support. The central-paper
    watershed prior is inherited from the existing geometry candidate generator;
    it supplies a restriction only when independent broad edges support it.
    """
    values = np.asarray(image)
    if (values.ndim not in (2, 3) or
            (values.ndim == 3 and values.shape[2] != 3) or min(values.shape[:2]) < 3 or
            not np.issubdtype(values.dtype, np.floating) or not np.isfinite(values).all() or
            values.min() < 0 or values.max() > 1):
        raise ValueError('Page support expects finite normalized grayscale/RGB floats')
    gray = values @ [.299, .587, .114] if values.ndim == 3 else values
    h, w = gray.shape
    padding = max(6, round(min(h, w) * .015))
    details = {'policy': POLICY_NAME, 'status': 'full_frame_fallback',
               'padding_px': padding, 'minimum_region_fit': .94,
               'minimum_broad_side_contrast': .015, 'minimum_supported_sides': 3,
               'maximum_enclosed_mark_pixel_fraction_outside': .03,
               'candidates': [], 'manual_inputs_used': False}
    accepted = []
    for proposal in region_candidates(values):
        corners = np.asarray(proposal['corners'], dtype=float)
        contrasts = []
        for a, b in zip(corners, np.roll(corners, -1, axis=0)):
            direction = b-a
            normal = np.array([-direction[1], direction[0]]) / np.linalg.norm(direction)
            points = a + direction * np.linspace(.12, .88, 80)[:, None]
            bands = []
            for sign in (-1, 1):
                samples = []
                for distance in (3, 5, 8):
                    p = points + sign * distance * normal
                    samples.append(ndi.map_coordinates(gray, [p[:, 1], p[:, 0]], order=1, mode='nearest'))
                bands.append(np.median(samples, axis=0))
            contrasts.append(float(np.median(np.abs(bands[0]-bands[1]))))
        canvas = Image.new('1', (w, h))
        ImageDraw.Draw(canvas).polygon([tuple(p) for p in corners], fill=1)
        mask = ndi.distance_transform_edt(~np.asarray(canvas, dtype=bool)) <= padding
        points = np.rint(proposal['_mark_points']).astype(int)
        outside = (float(np.mean(~mask[points[:, 1].clip(0, h-1), points[:, 0].clip(0, w-1)]))
                   if len(points) else 0.)
        supported = sum(c >= .015 for c in contrasts)
        passed = (proposal['region_fit'] >= .94 and not proposal['region_border_contact'] and
                  supported >= 3 and outside <= .03)
        evidence = {'corners_xy': corners.tolist(), 'region_fit': float(proposal['region_fit']),
                    'region_area_fraction': float(proposal['region_area_fraction']),
                    'border_contact': bool(proposal['region_border_contact']),
                    'broad_side_contrast': contrasts, 'supported_sides': supported,
                    'enclosed_mark_pixels': len(points), 'enclosed_mark_fraction_outside': outside,
                    'accepted': bool(passed)}
        details['candidates'].append(evidence)
        if passed:
            accepted.append((float(proposal['region_fit']), mask, evidence))
    if not accepted:
        candidate, review = raster_paper_candidate(values, padding=padding)
        details['raster_domain_review'] = review
        if candidate is not None:
            core = candidate_mask((h, w), candidate)
            mask = ndi.distance_transform_edt(~core) <= padding
            mask |= candidate_mask((h, w), {
                'raster_mask_rle': candidate['crossing_text_protection_rle']})
            details.update(status='paper_supported', selected=candidate,
                           support_kind='raster_domain', support_fraction=float(mask.mean()))
            return mask, details
        details['reason'] = 'No confident complete paper region; unrestricted fallback preserves weak/edge ink'
        return np.ones((h, w), bool), details
    _, mask, evidence = max(accepted, key=lambda candidate: candidate[0])
    details.update(status='paper_supported', selected=evidence, support_fraction=float(mask.mean()))
    return mask, details
