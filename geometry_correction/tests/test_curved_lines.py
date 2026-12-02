"""Source-pixel and row-identity regression checks for curved extraction."""
import numpy as np
import pytest

from geometry_correction.curved_lines import isolate_lines, _repeated_edge_disks
from geometry_correction.line_extraction import isolate_lines as historical_isolation


def curved_page(rgb=False, uint8=False, short=False, disks=False):
    shape = (260, 540, 3) if rgb else (260, 540)
    image = np.full(shape, .94, np.float32)
    colors = (np.array([[.10, .12, .14], [.20, .22, .24], [.30, .32, .34]], np.float32)
              if rgb else np.array([.12, .22, .32], np.float32))
    guides = []
    for i, center in enumerate((75, 125, 175)):
        end = 225 if short and i == 2 else 480
        for x in range(70, end, 22):
            # The leading word is lifted almost one row relative to the body.
            y = center - round(34 * np.exp(-((x - 70) / 95) ** 2))
            image[y-8:y+5, x:x+7] = colors[i]
        left = 165 if i == 1 else 60
        guides.append([[left, center-15], [end+10, center-15],
                       [end+10, center+15], [left, center+15]])
    if disks:
        yy, xx = np.indices(image.shape[:2])
        for y in (48, 98, 148, 198):
            image[(xx-18)**2 + (yy-y)**2 <= 12**2] = .04
        guides[0][0][0] = guides[0][3][0] = 8
    if uint8:
        image = np.rint(image * 255).astype(np.uint8)
        colors = np.rint(colors * 255).astype(np.float32) / 255
    return image, np.asarray(guides, float), colors


def color_mask(image, color):
    result = np.isclose(image, color, rtol=0, atol=1e-7)
    return result.all(axis=-1) if image.ndim == 3 else result


def assert_source_grid(image, crops, info):
    normalized = image.astype(np.float32) / 255 if image.dtype == np.uint8 else image
    for crop, line in zip(crops, info['lines']):
        x0, y0, x1, y1 = line['bbox_xyxy']
        source = normalized[y0:y1, x0:x1]
        equal = np.isclose(crop, source, rtol=0, atol=1e-7)
        white = crop == 1
        if crop.ndim == 3:
            equal, white = equal.all(axis=-1), white.all(axis=-1)
        assert (equal | white).all()


@pytest.mark.parametrize('rgb,uint8,disks', [(False, False, False), (True, False, False),
                                           (False, True, True), (True, True, True)])
def test_curved_leading_strokes_stay_complete_in_their_own_row(rgb, uint8, disks):
    image, guides, colors = curved_page(rgb, uint8, disks=disks)
    before, original_guides = image.copy(), guides.copy()
    normalized = image.astype(np.float32) / 255 if uint8 else image
    crops, info, overlay = isolate_lines(image, guides)
    assert len(crops) == len(guides) == 3
    assert not info['manual_inputs_used'] and not info['resampled']
    assert info['missing_line_indices'] == []
    assert info['source_grid_policy'] == 'source_rgb_or_white_no_resampling'
    assert overlay.size == image.shape[:2][::-1]
    for i, crop in enumerate(crops):
        assert color_mask(crop, colors[i]).sum() == color_mask(normalized, colors[i]).sum()
        assert all(not color_mask(crop, color).any() for j, color in enumerate(colors) if j != i)
    assert info['leading_extent'][1]['changed']
    centers = np.asarray(info['row_centers_source_y'])
    separators = np.asarray(info['separators_source_y'])
    assert (np.diff(centers, axis=0) > 0).all()
    assert (np.diff(separators, axis=0) > 0).all()
    assert (centers > separators[:-1]).all() and (centers < separators[1:]).all()
    assert_source_grid(image, crops, info)
    np.testing.assert_array_equal(image, before)
    np.testing.assert_array_equal(guides, original_guides)


def test_fixture_exposes_historical_leading_word_loss():
    image, guides, colors = curved_page()
    old, _, _ = historical_isolation(image, guides)
    new, _, _ = isolate_lines(image, guides)
    total = color_mask(image, colors[1]).sum()
    assert color_mask(old[1], colors[1]).sum() < total
    assert color_mask(new[1], colors[1]).sum() == total


def test_short_last_row_cannot_borrow_the_previous_rows_tail():
    image, guides, colors = curved_page(short=True)
    crops, info, _ = isolate_lines(image, guides)
    assert info['missing_line_indices'] == []
    for i, crop in enumerate(crops):
        assert color_mask(crop, colors[i]).sum() == color_mask(image, colors[i]).sum()
        assert all(not color_mask(crop, color).any() for j, color in enumerate(colors) if i != j)


def test_blank_row_keeps_its_slot_without_other_rows_ink():
    image, guides, colors = curved_page()
    image[color_mask(image, colors[1])] = .94
    crops, info, _ = isolate_lines(image, guides)
    assert info['missing_line_indices'] == [1]
    assert len(crops) == 3 and not any(color_mask(crops[1], c).any() for c in colors)


def test_frame_fold_does_not_extend_a_row_but_its_real_leading_stroke_survives():
    image, guides, colors = curved_page()
    guides[0, [0, 3], 0] = 5  # The joint body ROI exposes the actual frame edge.
    guides[1, [0, 3], 0] = 100
    image[92:105, 45:52] = colors[1]  # A real leading stroke beyond its guide.
    image[88:110, 0:4] = .04        # A thin paper fold can be row-owned too.
    crops, info, _ = isolate_lines(image, guides)
    assert color_mask(crops[1], colors[1]).sum() == color_mask(image, colors[1]).sum()
    assert not color_mask(crops[1], .04).any()
    assert info['leading_extent'][1]['changed']
    assert info['leading_extent'][1]['recovered_x_bounds'][0] > 0
    assert info['leading_extent'][1]['limited_by_source_frame']


def test_clipped_analysis_roi_fragment_is_not_a_new_anchor_but_complete_nearby_word_is():
    body, guides, colors = curved_page()
    guides[0, [0, 3], 0] = 5
    guides[1, [0, 3], 0] = 100
    body[92:105, 45:52] = colors[1]
    image = np.full((260, 630), .94, np.float32)
    image[:, 45:585] = body
    guides += [45, 0]
    # The resulting analysis ROI starts at x=42; the full image has valid
    # pixels to its left, but the folded edge extends outside the chosen ROI.
    image[88:110, 40:46] = .04
    crops, info, _ = isolate_lines(image, guides)
    assert info['roi_xyxy'][0] == 42
    assert color_mask(crops[1], colors[1]).sum() == color_mask(image, colors[1]).sum()
    assert not color_mask(crops[1], .04).any()
    assert info['leading_extent'][1]['limited_by_analysis_roi']
    assert not info['leading_extent'][1]['limited_by_source_frame']
    assert info['leading_extent'][1]['changed']


def test_small_isolated_marker_cannot_pull_the_extent_beyond_real_glyphs():
    image, guides, colors = curved_page()
    guides[0, [0, 3], 0] = 5
    guides[1, [0, 3], 0] = 100
    image[92:105, 45:52] = colors[1]
    image[92:97, 15:27] = .04  # A separate short fragment before the first word.
    crops, info, _ = isolate_lines(image, guides)
    assert color_mask(crops[1], colors[1]).sum() == color_mask(image, colors[1]).sum()
    assert not color_mask(crops[1], .04).any()
    assert info['leading_extent'][1]['extent_anchor_rejections']['small_unsupported_external_anchor'] > 0


def test_narrow_tall_leading_stroke_is_still_a_valid_extent_anchor():
    image, guides, colors = curved_page()
    guides[0, [0, 3], 0] = 5
    guides[1, [0, 3], 0] = 100
    image[92:105, 45:52] = colors[1]
    image[88:104, 15:18] = colors[1]  # Narrow I-like stroke, not a solid disk.
    crops, info, _ = isolate_lines(image, guides)
    assert color_mask(crops[1], colors[1]).sum() == color_mask(image, colors[1]).sum()
    assert info['leading_extent'][1]['recovered_x_bounds'][0] <= 15


@pytest.mark.parametrize('rgb,uint8', [(False, False), (True, False),
                                     (False, True), (True, True)])
def test_dark_background_curve_prefix_keeps_owned_source_ink(rgb, uint8):
    image, guides, colors = curved_page(rgb=rgb)
    image *= .4
    colors *= .4
    if uint8:
        image = np.rint(image * 255).astype(np.uint8)
        colors = np.rint(colors * 255).astype(np.float32) / 255
    before = image.copy()
    normalized = image.astype(np.float32) / 255 if uint8 else image
    crops, info, _ = isolate_lines(image, guides)
    for i, crop in enumerate(crops):
        assert color_mask(crop, colors[i]).sum() == color_mask(normalized, colors[i]).sum()
        assert all(not color_mask(crop, color).any() for j, color in enumerate(colors) if i != j)
    assert info['leading_extent'][1]['changed']
    assert info['leading_component_brightness_policy']['absolute_background_minimum'] is None
    assert_source_grid(image, crops, info)
    np.testing.assert_array_equal(image, before)


def test_dark_small_texture_and_frame_fold_do_not_start_a_prefix_chain():
    image, guides, colors = curved_page()
    guides[0, [0, 3], 0] = 5
    guides[1, [0, 3], 0] = 100
    image[92:105, 45:52] = colors[1]
    image[92:97, 15:20] = image[92:97, 22:27] = .04
    image[88:110, 0:4] = .04
    image *= .4; colors *= .4
    crops, info, _ = isolate_lines(image, guides)
    assert color_mask(crops[1], colors[1]).sum() == color_mask(image, colors[1]).sum()
    assert not color_mask(crops[1], .016).any()
    assert info['leading_extent'][1]['recovered_x_bounds'][0] > 27
    assert info['leading_extent'][1]['limited_by_source_frame']


def test_dark_repeated_holes_cannot_supply_a_new_leading_extent():
    image, guides, colors = curved_page(disks=True)
    image *= .4; colors *= .4
    crops, info, _ = isolate_lines(image, guides)
    assert len(info['nontext_analysis']['rejected_bboxes_xyxy']) >= 3
    for i, crop in enumerate(crops):
        assert color_mask(crop, colors[i]).sum() == color_mask(image, colors[i]).sum()
        assert not color_mask(crop, .016).any()


def test_dark_tall_crossrow_clutter_cannot_pull_a_neighbors_prefix():
    image, guides, colors = curved_page()
    guides[0, [0, 3], 0] = 5
    image[96:188, 25:28] = .04
    image *= .4; colors *= .4
    crops, info, _ = isolate_lines(image, guides)
    for i in (1, 2):
        assert color_mask(crops[i], colors[i]).sum() == color_mask(image, colors[i]).sum()
        assert not color_mask(crops[i], .016).any()
    assert info['leading_extent'][1]['recovered_x_bounds'][0] > 28


@pytest.mark.parametrize('rgb,uint8,biased', [(False, False, False), (True, False, True),
                                           (False, True, True), (True, True, False)])
def test_straighter_rows_keep_detached_dots_descenders_and_all_source_pixels(rgb, uint8, biased):
    from geometry_correction.tests.test_line_processing import _three_rows
    image, guides, colors = _three_rows(rgb, uint8, biased)
    normalized = image.astype(np.float32) / 255 if uint8 else image
    crops, info, _ = isolate_lines(image, guides)
    assert info['missing_line_indices'] == []
    for i, crop in enumerate(crops):
        assert color_mask(crop, colors[i]).sum() == color_mask(normalized, colors[i]).sum()
        assert all(not color_mask(crop, color).any() for j, color in enumerate(colors) if i != j)
    assert_source_grid(image, crops, info)


@pytest.mark.parametrize('invalid', ['one_row', 'nan', 'outside', 'reverse', 'height'])
def test_invalid_guides_are_rejected(invalid):
    image, guides, _ = curved_page()
    if invalid == 'one_row': guides = guides[:1]
    elif invalid == 'nan': guides[0, 0, 0] = np.nan
    elif invalid == 'outside': guides[0, 0, 0] = -1
    elif invalid == 'reverse': guides = guides[::-1]
    else: guides[1, 2:] = guides[1, [1, 0]]
    with pytest.raises(ValueError): isolate_lines(image, guides)


@pytest.mark.parametrize('invalid', ['blank', 'nan', 'negative', 'too_high', 'integer', 'shape'])
def test_invalid_or_unsupported_image_is_rejected(invalid):
    image, guides, _ = curved_page()
    if invalid == 'blank': image[:] = 1
    elif invalid == 'nan': image[5, 5] = np.nan
    elif invalid == 'negative': image[5, 5] = -.1
    elif invalid == 'too_high': image[5, 5] = 1.1
    elif invalid == 'integer': image = (image * 255).astype(np.int32)
    else: image = image[..., None]
    with pytest.raises(ValueError): isolate_lines(image, guides)


def test_repeated_disks_are_analysis_nontext_but_one_disk_or_open_letters_are_not():
    yy, xx = np.indices((220, 300))
    ink = np.zeros((220, 300), bool)
    for y in (35, 85, 135): ink |= (xx-17)**2 + (yy-y)**2 <= 10**2
    # One solid round mark inside the text and one outlined O near the edge.
    ink |= (xx-150)**2 + (yy-85)**2 <= 10**2
    ring = ((xx-20)**2 + (yy-190)**2 <= 11**2) & ((xx-20)**2 + (yy-190)**2 > 8**2)
    ink |= ring
    mask, info = _repeated_edge_disks(ink, 30, (0, 0, 300, 220), ink.shape)
    assert len(info['rejected_bboxes_xyxy']) == 3
    assert mask[35, 17] and mask[85, 17] and mask[135, 17]
    assert not mask[85, 150] and not (mask & ring).any()
    single = ((xx-17)**2 + (yy-35)**2 <= 10**2)
    assert not _repeated_edge_disks(single, 30, (0, 0, 300, 220), single.shape)[0].any()
