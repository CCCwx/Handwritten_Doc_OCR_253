"""Conservative graph ownership for ink connecting distinct curved text rows.

The previous curved isolator still supplies the image-only geometry and extents.
Only components with substantial ink cores at multiple row ridges are split;
output is corresponding source RGB/grayscale or white, without resampling.
"""

import numpy as np
from scipy import ndimage as ndi
from skimage.graph import MCP_Geometric
from PIL import ImageDraw

from .curved_lines import isolate_lines as curved_isolation, _repeated_edge_disks

POLICY_NAME = 'automatic_curve_multicore_graph_ownership_v2'


def _rle(array):
    flat = np.asarray(array).ravel()
    starts = np.r_[0, np.flatnonzero(flat[1:] != flat[:-1]) + 1]
    lengths = np.diff(np.r_[starts, len(flat)])
    return {'shape': list(array.shape), 'order': 'C',
            'runs': [[int(n), int(flat[s])] for s, n in zip(starts, lengths)]}


def _votes(values):
    labels, counts = np.unique(values, return_counts=True)
    return {str(int(i)): int(n) for i, n in zip(labels, counts)}


def _partition_component(component, centers, spacing, guideheight, origin):
    """Use substantial distinct row cores as markers in a component-only graph."""
    py, px = np.where(component)
    height, width = component.shape
    minimum_pixels = max(12, int(np.ceil(guideheight ** 2 * .025)),
                         int(np.ceil(len(py) * .08)))
    minimum_span = max(3., guideheight * .25)
    cores = []
    for i, row in enumerate(centers):
        distance = abs(py - row[px])
        selected = distance <= spacing[i, px] * .22
        count = int(selected.sum())
        span = int(np.ptp(px[selected]) + 1) if count else 0
        if count < minimum_pixels or span < minimum_span:
            continue
        cores.append((i, py[selected], px[selected]))
    audit = {'core_half_spacing': .22, 'minimum_core_pixels': minimum_pixels,
             'minimum_core_horizontal_span_px': minimum_span,
             'core_rows': [c[0] for c in cores],
             'core_seeds_source_xy': [
                 {'row': i, 'points_xy': [[int(x + origin[0]), int(y + origin[1])]
                                         for y, x in zip(ys, xs)]}
                 for i, ys, xs in cores]}
    if len(cores) < 2:
        return None, audit
    yy = np.arange(height)[:, None]
    distances = []
    for i, ys, xs in cores:
        # The finite graph is exactly this component. A thin connection cannot
        # carry the majority row across a separately supported word body.
        normalized = abs(yy - centers[i][None, :]) / spacing[i][None, :]
        costs = np.where(component, 1 + 4 * normalized ** 2, np.inf)
        paths, _ = MCP_Geometric(costs, fully_connected=True).find_costs(
            list(zip(ys.tolist(), xs.tolist())))
        distances.append(paths[py, px])
    distances = np.asarray(distances)
    if not np.isfinite(distances).any(axis=0).all():
        raise ValueError('A connected ink graph has unreachable pixels')
    selected = np.argmin(distances, axis=0)
    partition = np.full(component.shape, -1, int)
    partition[py, px] = np.asarray([c[0] for c in cores])[selected]
    audit.update(graph_connectivity=8, graph_cost='1 + 4 * normalized_curve_distance_squared',
                 tie_policy='earlier_row', method='multirow_core_geodesic_partition')
    return partition, audit


def isolate_lines(image, guide_polygons):
    """Keep curved row geometry, replacing only supported multirow CC ownership."""
    crops, info, overlay = curved_isolation(image, guide_polygons)
    previous_policy = info['policy']
    info.update(policy=POLICY_NAME, base_isolation_policy=previous_policy,
                base_component_audit='seam_intersection_components and reassigned_components are the unchanged pre-graph policy')
    image = np.asarray(image)
    image = image.astype(np.float32, copy=True) / 255 if image.dtype == np.uint8 else image.astype(np.float32, copy=True)
    gray = image @ [.299, .587, .114] if image.ndim == 3 else image
    x0, y0, x1, y1 = info['roi_xyxy']
    local = gray[y0:y1, x0:x1]
    gh = info['guideheight']
    background = ndi.grey_closing(local, size=max(9, round(gh * .8)))
    ink = np.maximum(background - local, 0) > info['contrast_threshold']
    nontext, _ = _repeated_edge_disks(ink, gh, (x0, y0, x1, y1), gray.shape)
    ink &= ~nontext
    labels, _ = ndi.label(ink, structure=np.ones((3, 3)))
    centers = np.asarray(info['row_centers_source_y']) - y0
    separators = np.asarray(info['separators_source_y']) - y0
    spaces = np.diff(centers, axis=0)
    row_spacing = np.vstack([spaces[0], np.minimum(spaces[:-1], spaces[1:]), spaces[-1]])
    yy = np.arange(local.shape[0])[:, None]
    initial = np.full(local.shape, -1, int)
    for i in range(len(centers)):
        initial[(yy >= separators[i]) & (yy <= separators[i + 1])] = i
    owner = initial.copy()
    for audit in info['reassigned_components']:
        owner[labels == audit['label']] = audit['assigned_row']
    bounds = np.asarray([d['recovered_x_bounds'] for d in info['leading_extent']])
    split_mask = np.zeros_like(ink)
    audits = []
    affected = set()
    regions = ndi.find_objects(labels)
    for base in info['seam_intersection_components']:
        lab = base['label']
        by, bx = regions[lab - 1]
        component = labels[by, bx] == lab
        before = owner[by, bx][component]
        audit = {'label': lab, 'bbox_xyxy': base['bbox_xyxy'],
                 'pixels': int(component.sum()),
                 'initial_row_counts': _votes(initial[by, bx][component]),
                 'before_row_counts': _votes(before), 'split': False,
                 'method': 'base_curved_ownership'}
        if by.start == 0 or bx.start == 0 or by.stop == local.shape[0] or bx.stop == local.shape[1]:
            audit['reason'] = 'clipped_component_keeps_base_ownership'
        else:
            partition, gate = _partition_component(
                component, centers[:, bx] - by.start, row_spacing[:, bx], gh,
                (x0 + bx.start, y0 + by.start))
            audit.update(gate)
            if partition is None:
                audit['reason'] = 'fewer_than_two_substantial_row_cores'
            else:
                py, px = np.where(component)
                proposed = partition[py, px]
                outside = ((px + bx.start < bounds[proposed, 0]) |
                           (px + bx.start >= bounds[proposed, 1]))
                audit['proposed_pixels_outside_row_x_bounds'] = int(outside.sum())
                if outside.any():
                    audit['reason'] = 'split_would_lose_pixels_outside_existing_row_extent'
                else:
                    owner[by, bx][component] = proposed
                    split_mask[by, bx] |= component
                    affected.update(int(i) for i in np.r_[before, proposed] if i >= 0)
                    audit.update(split=True, method='multirow_core_geodesic_partition',
                                 reason='distinct_supported_row_bodies_share_one_component')
        audit['after_row_counts'] = _votes(owner[by, bx][component])
        audits.append(audit)
    # A neighboring crop's historical halo may overlap a newly split pixel
    # even when none of that component was assigned to its row previously.
    for i, row in enumerate(info['lines']):
        a, b, c, d = row['bbox_xyxy']
        if split_mask[b-y0:d-y0, a-x0:c-x0].any():
            affected.add(i)
    pad = info['padding_px']
    halo_overlap = 0
    for i in sorted(affected):
        left, right = bounds[i]
        xmask = (np.arange(local.shape[1]) >= left) & (np.arange(local.shape[1]) < right)
        keep = (owner == i) & xmask[None, :]
        assigned = ink & keep
        halo = ndi.binary_dilation(assigned, iterations=max(1, round(gh * .025))) & xmask[None, :]
        halo_overlap += int(np.count_nonzero(halo & split_mask & (owner != i)))
        # Halo can retain gray background, but cannot duplicate another row's
        # explicitly partitioned foreground at a shared connecting neck.
        keep |= halo & ~(split_mask & (owner != i))
        py, px = np.where(assigned)
        if len(py):
            cy0 = max(0, int(py.min()) - pad); cy1 = min(local.shape[0], int(py.max()) + pad + 1)
            cx0 = max(0, int(px.min()) - pad); cx1 = min(local.shape[1], int(px.max()) + pad + 1)
        else:
            cy0 = max(0, int(separators[i].min()) - pad); cy1 = min(local.shape[0], int(separators[i + 1].max()) + pad + 1)
            cx0 = int(left); cx1 = int(right)
        source = image[y0 + cy0:y0 + cy1, x0 + cx0:x0 + cx1]
        selection = keep[cy0:cy1, cx0:cx1]
        crops[i] = np.where(selection[..., None], source, 1) if image.ndim == 3 else np.where(selection, source, 1)
        info['lines'][i].update(bbox_xyxy=[x0 + cx0, y0 + cy0, x0 + cx1, y0 + cy1],
                                ink_pixels=int(assigned.sum()), has_support=bool(assigned.any()))
    if split_mask.any():
        draw = ImageDraw.Draw(overlay)
        boundary = split_mask & (ndi.maximum_filter(owner, size=3) != ndi.minimum_filter(owner, size=3))
        py, px = np.where(boundary)
        for y, x in zip(py, px):
            draw.point((int(x + x0), int(y + y0)), fill=(0, 220, 220))
    info.update(component_ownership=audits, ownership_rle=_rle(owner), analysis_ink_rle=_rle(ink),
                ownership_coordinate_frame='roi_xyxy; row IDs refer to the supplied ordered guides',
                split_component_count=sum(a['split'] for a in audits),
                split_component_pixels=int(split_mask.sum()),
                affected_crop_indices=sorted(affected),
                split_halo_foreign_ink_suppressed=halo_overlap,
                halo_policy='base halos retained except explicitly split foreground cannot enter another row',
                missing_line_indices=[d['line_index'] for d in info['lines'] if not d['has_support']],
                supported_line_count=sum(d['has_support'] for d in info['lines']))
    return crops, info, overlay
