import numpy as np
import pytest

from geometry_correction.connected_lines import isolate_lines, _partition_component
from geometry_correction.curved_lines import isolate_lines as previous_isolation


def decode(rle):
    return np.repeat([v for n, v in rle['runs']],
                     [n for n, v in rle['runs']]).reshape(rle['shape'])


def joined_page(rgb=False, uint8=False, connected=True):
    image = np.ones((220, 300, 3), np.float32)
    colors = np.array([[.08, .12, .16], [.17, .08, .12], [.12, .17, .08]], np.float32)
    rows = (42, 102, 162)
    for y, color in zip(rows, colors):
        for x in (45, 100, 155, 210):
            image[y-8:y+9, x:x+28] = color
    if connected:
        image[48:96, 112:115] = [.08, .08, .08]
    # Disconnected punctuation must continue to belong to the original row.
    image[27:30, 164:167] = colors[0]
    guides = np.array([[[35, y-13], [250, y-13], [250, y+13], [35, y+13]] for y in rows], float)
    if not rgb:
        image = image @ [.299, .587, .114]
    if uint8:
        image = np.rint(image * 255).astype(np.uint8)
    return image, guides, colors


def source_pixels(image, crops, info):
    source = image.astype(np.float32)
    if image.dtype == np.uint8:
        source /= 255
    for crop, row in zip(crops, info['lines']):
        x0, y0, x1, y1 = row['bbox_xyxy']
        actual = source[y0:y1, x0:x1]
        same = np.all(crop == actual, axis=2) if crop.ndim == 3 else crop == actual
        white = np.all(crop == 1, axis=2) if crop.ndim == 3 else crop == 1
        assert np.all(same | white)


@pytest.mark.parametrize('rgb,uint8', [(False, False), (True, False), (False, True), (True, True)])
def test_connected_word_bodies_keep_their_color_identity_and_every_foreground_pixel(rgb, uint8):
    image, guides, _ = joined_page(rgb, uint8)
    crops, info, _ = isolate_lines(image, guides)
    assert info['split_component_count'] == 1
    assert len(crops) == 3
    source_pixels(image, crops, info)
    owner = decode(info['ownership_rle'])
    ink = decode(info['analysis_ink_rle']).astype(bool)
    x0, y0, _, _ = info['roi_xyxy']
    accepted = [c for c in info['component_ownership'] if c['split']]
    assert len(accepted) == 1
    component = accepted[0]
    assert component['pixels'] == sum(component['after_row_counts'].values())
    # Entire known word rectangles remain in their own rows. The joining neck
    # has no ground-truth identity; it must still be assigned once, without loss.
    for row, y in enumerate((42, 102, 162)):
        for x in (45, 100, 155, 210):
            assert np.all(owner[y-8-y0:y+9-y0, x-x0:x+28-x0] == row)
    bx0, by0, bx1, by1 = component['bbox_xyxy']
    for y, x in zip(*np.where(ink[by0-y0:by1-y0, bx0-x0:bx1-x0])):
        sx, sy = int(x+bx0), int(y+by0)
        expected = int(owner[sy-y0, sx-x0])
        appearances = []
        for row, (crop, details) in enumerate(zip(crops, info['lines'])):
            a, b, c, d = details['bbox_xyxy']
            if a <= sx < c and b <= sy < d and np.any(crop[sy-b, sx-a] != 1):
                appearances.append(row)
        assert appearances == [expected]


def test_disconnected_rows_and_detached_dots_are_byte_identical_to_previous_policy():
    image, guides, _ = joined_page(rgb=True, connected=False)
    old, old_info, _ = previous_isolation(image, guides)
    new, info, _ = isolate_lines(image, guides)
    assert info['split_component_count'] == 0
    assert info['lines'] == old_info['lines']
    for a, b in zip(old, new):
        np.testing.assert_array_equal(a, b)


def test_single_body_with_a_long_narrow_descender_is_not_cut():
    component = np.zeros((95, 50), bool)
    component[12:29, 6:41] = True
    component[28:78, 31:34] = True
    centers = np.array([np.full(50, 20.), np.full(50, 75.)])
    spacing = np.full_like(centers, 55.)
    result, audit = _partition_component(component, centers, spacing, 30, (0, 0))
    assert result is None
    assert audit['core_rows'] == [0]


def test_small_lower_loop_is_not_evidence_for_a_second_word_body():
    component = np.zeros((95, 60), bool)
    component[12:29, 6:48] = True
    component[28:72, 34:37] = True
    component[69:73, 31:40] = True
    centers = np.array([np.full(60, 20.), np.full(60, 75.)])
    spacing = np.full_like(centers, 55.)
    result, audit = _partition_component(component, centers, spacing, 45, (0, 0))
    assert result is None
    assert audit['core_rows'] == [0]


def test_three_joined_bodies_are_partitioned_without_dropping_a_row():
    component = np.zeros((150, 60), bool)
    for y in (20, 70, 120):
        component[y-8:y+9, 10:45] = True
    component[20:121, 25:28] = True
    centers = np.array([np.full(60, y, float) for y in (20, 70, 120)])
    spacing = np.full_like(centers, 50.)
    result, audit = _partition_component(component, centers, spacing, 30, (3, 7))
    assert audit['core_rows'] == [0, 1, 2]
    assert np.all(result[component] >= 0)
    assert np.all(result[~component] == -1)
    for i, y in enumerate((20, 70, 120)):
        assert np.all(result[y-8:y+9, 10:45] == i)


def test_existing_extent_constraint_falls_back_without_removing_pixels():
    image, guides, _ = joined_page()
    # The second body's original guide excludes its right edge. Conservatively
    # keep the previous policy rather than claim a partition that cannot fit.
    guides[1, (1, 2), 0] = 110
    old, _, _ = previous_isolation(image, guides)
    crops, info, _ = isolate_lines(image, guides)
    rejected = [a for a in info['component_ownership'] if a.get('proposed_pixels_outside_row_x_bounds', 0)]
    assert rejected
    assert all(not a['split'] for a in rejected)
    for a, b in zip(old, crops):
        np.testing.assert_array_equal(a, b)
