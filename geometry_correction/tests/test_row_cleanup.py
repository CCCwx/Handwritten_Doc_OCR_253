"""Fixed-crop clutter removal must conserve every unselected original pixel."""
from copy import deepcopy

import numpy as np
from PIL import Image, ImageDraw
import pytest
from scipy import ndimage as ndi

from geometry_correction.row_cleanup import clean_crops, _rgb_key


def _decode(rle):
    return np.repeat([v for n, v in rle['runs']], [n for n, v in rle['runs']]).reshape(rle['shape']).astype(bool)


def _fixture(*, holes=False, bullets=False, edge_ink=False, weak=False):
    page = Image.new('RGB', (600, 640), (110, 125, 130))
    draw = ImageDraw.Draw(page)
    draw.rectangle((70, 40, 549, 619), fill=(242, 242, 242))
    centers = [100, 160, 220, 280]
    for y in centers:
        for x in range(150, 500, 22):
            draw.line([(x, y-7), (x, y+7), (x+8, y+7), (x+8, y-7)], fill=(30, 40, 35), width=2)
    if holes:
        for y in range(70, 600, 45):
            draw.ellipse((90, y-9, 108, y+9), fill=(15, 15, 15))
    if bullets:
        for y in centers:
            draw.ellipse((90, y-7, 104, y+7), fill=(15, 15, 15))
    if edge_ink:
        draw.line([(61, 153), (61, 167), (80, 167), (80, 153)], fill=(25, 25, 25), width=2)
    image = np.asarray(page, dtype=np.float32) / 255
    boxes = [[0, y-20, 525, y+21] for y in centers]
    crops = [image[y0:y1, x0:x1].copy() for x0, y0, x1, y1 in boxes]
    guides = [[[x0, y0], [x1-1, y0], [x1-1, y1-1], [x0, y1-1]] for x0, y0, x1, y1 in boxes]
    paper = {'corners_xy': [[70, 40], [549, 40], [549, 619], [70, 619]]}
    detector = {'analysis_shape': [640, 600], 'typical_component_height': 14., 'contrast_threshold': .04,
                'rows': [{'source_quad': q, 'glyph_chain_support': [{'x0': 140, 'x1': 505, 'ink_pixels': 1000, 'kept': True}]} for q in guides],
                'background_row_review': {'confident_page_support': not weak,
                                          'confident_row_agreement': not weak,
                                          'fallback_row_agreement': False,
                                          'paper_candidates': [paper]}}
    isolation = {'lines': [{'bbox_xyxy': b} for b in boxes], 'component_ownership': []}
    return image, guides, crops, isolation, detector


def _assert_contract(image, crops, output, info):
    assert len(crops) == len(output) == info['row_count']
    for old, new, row in zip(crops, output, info['lines']):
        trim = row['left_trim_px']
        old8 = old if old.dtype == np.uint8 else np.rint(old * 255).astype(np.uint8)
        mask = _decode(row['actual_removed_mask_rle'])
        white = 255 if old.dtype == np.uint8 else 1
        whitened = np.where(mask[..., None], white, old) if old.ndim == 3 else np.where(mask, white, old)
        np.testing.assert_array_equal(new, whitened[:, trim:])
        assert list(new.shape) == row['output_shape']
        box = row['source_bbox_xyxy']
        assert row['ocr_source_bbox_xyxy'] == [box[0] + trim, box[1], box[2], box[3]]
        assert row['whitening_output_rgb_key'] == _rgb_key(whitened)
        new8 = whitened if whitened.dtype == np.uint8 else np.rint(whitened * 255).astype(np.uint8)
        difference = np.any(old8 != new8, axis=2) if old.ndim == 3 else old8 != new8
        mask = _decode(row['actual_removed_mask_rle'])
        np.testing.assert_array_equal(difference, mask)
        np.testing.assert_array_equal(old[~mask], whitened[~mask])
        assert np.all(new8[mask] == 255)
        old_white = np.all(old8 == 255, axis=2) if old.ndim == 3 else old8 == 255
        assert not np.any(old_white & mask)
        reasons = [_decode(r['mask_rle']) for r in row['removed_reason_masks']]
        assert not np.any(reasons[0] & reasons[1])
        np.testing.assert_array_equal(reasons[0] | reasons[1], mask)
        assert row['removed_pixels'] == int(mask.sum()) == sum(r['pixels'] for r in row['removed_reason_masks'])
        assert row['input_rgb_key'] == _rgb_key(old) and row['output_rgb_key'] == _rgb_key(new)


def test_confident_paper_whitens_only_outside_base_crops_without_mutation():
    args = _fixture()
    image, guides, crops, isolation, detector = args
    before = deepcopy(args)
    output, info, overlay = clean_crops(*args)
    _assert_contract(image, crops, output, info)
    for old, new, row in zip(crops, output, info['lines']):
        mask = _decode(row['actual_removed_mask_rle'])
        assert np.all(np.where(mask[..., None], 1, old)[:, :65] == 1)
        start = max(75, row['left_trim_px'])
        np.testing.assert_array_equal(old[:, start:], new[:, start-row['left_trim_px']:])
    np.testing.assert_array_equal(image, before[0])
    assert guides == before[1] and isolation == before[3] and detector == before[4]
    for a, b in zip(crops, before[2]):
        np.testing.assert_array_equal(a, b)
    assert overlay.size == (600, 640)


def test_true_connected_stroke_crossing_paper_edge_survives_in_full():
    args = _fixture(edge_ink=True)
    old = args[2][1]
    output, info, _ = clean_crops(*args)
    ink = np.all(old == np.array([25, 25, 25], np.float32) / 255, axis=2)
    assert ink[:, :67].any()
    np.testing.assert_array_equal(output[1][ink], old[ink])
    assert info['paper_cleanup']['protected_crossing_components']
    _assert_contract(args[0], args[2], output, info)


def test_repeated_filled_margin_holes_with_off_text_continuation_are_removed():
    args = _fixture(holes=True)
    output, info, _ = clean_crops(*args)
    assert len(info['punch_holes']['accepted_labels']) >= 3
    assert any(r['removed_reason_masks'][1]['pixels'] > 0 for r in info['lines'])
    for old, new in zip(args[2], output):
        trim = old.shape[1] - new.shape[1]
        np.testing.assert_array_equal(old[:, 135:], new[:, 135-trim:])
    _assert_contract(args[0], args[2], output, info)


def test_a_faint_stroke_cannot_be_whitened_only_by_punch_hole_dilation():
    args=list(_fixture(holes=True));image=args[0].copy()
    image[160:162,99:500]=np.minimum(image[160:162,99:500],228/255)
    args[0]=image;args[2]=[image[b[1]:b[3],b[0]:b[2]].copy() for b in [d['bbox_xyxy'] for d in args[3]['lines']]]
    output,info,_=clean_crops(*args);row=info['lines'][1]
    assert row['left_trim_px']==0 and info['punch_holes']['weak_nonobject_halo_pixels_preserved']>0
    weak=np.all(np.isclose(args[2][1],228/255),axis=2)
    np.testing.assert_array_equal(output[1][weak],args[2][1][weak])
    _assert_contract(args[0],args[2],output,info)


def test_conflicting_legacy_body_abstains_with_a_standalone_prefix_outside_paper():
    args=list(_fixture(holes=True));image=args[0].copy()
    image[93:108,60:62]=.18
    _replace_image(args,image)
    args[4]['rows'][0]['glyph_chain_support'].append({'x0':60,'x1':61,'ink_pixels':30,'kept':True})
    args[4]['rows'][-1]['source_quad']=[[0,260],[524,260],[524,639],[0,639]]
    output,info,_=clean_crops(*args)
    assert not info['paper_cleanup']['active']
    assert info['paper_cleanup']['reason']=='paper_boundary_conflicts_with_supported_text_body'
    assert not info['trimmed_line_count']
    np.testing.assert_array_equal(output[0][:,60:62],args[2][0][:,60:62])
    _assert_contract(args[0],args[2],output,info)


@pytest.mark.parametrize('kind',['short_C_word','wide_faint_word'])
def test_partial_C_followed_by_writing_is_not_new_hole_cleanup_authority(kind):
    args=list(_fixture(holes=True));page=Image.fromarray(np.rint(args[0]*255).astype(np.uint8));pen=ImageDraw.Draw(page)
    pen.ellipse((90,151,108,169),fill=(242,242,242))
    pen.arc((90,151,108,169),65,295,fill=(15,15,15),width=4)
    if kind=='short_C_word':
        for x in (118,136):pen.line([(x,153),(x,167),(x+7,167),(x+7,153)],fill=(25,25,25),width=2)
    else:
        for x in range(118,516,18):pen.line([(x,153),(x,167),(x+7,167),(x+7,153)],fill=(228,228,228),width=2)
        pen.line((91,160,517,160),fill=(228,228,228),width=1)
    _replace_image(args,np.asarray(page,dtype=np.float32)/255)
    output,info,_=clean_crops(*args)
    assert info['lines'][1]['left_trim_px']==0
    np.testing.assert_array_equal(output[1][:,88:148],args[2][1][:,88:148])
    _assert_contract(args[0],args[2],output,info)


@pytest.mark.parametrize('kind', ['bullets', 'open_O', 'single_disk', 'small_dots'])
def test_letters_bullets_and_dots_cannot_be_a_hole_column(kind):
    args = list(_fixture(bullets=kind == 'bullets'))
    page = Image.fromarray(np.rint(args[0] * 255).astype(np.uint8))
    pen = ImageDraw.Draw(page)
    if kind == 'open_O':
        for y in range(70, 600, 45):pen.ellipse((90, y-9, 108, y+9), outline=(15, 15, 15), width=2)
    if kind == 'single_disk':pen.ellipse((90, 151, 108, 169), fill=(15, 15, 15))
    if kind == 'small_dots':
        for y in range(70, 600, 45):pen.ellipse((96, y-2, 100, y+2), fill=(15, 15, 15))
    args[0] = np.asarray(page, dtype=np.float32) / 255
    args[2] = [args[0][b[1]:b[3], b[0]:b[2]].copy() for b in [d['bbox_xyxy'] for d in args[3]['lines']]]
    output, info, _ = clean_crops(*args)
    assert info['punch_holes']['accepted_labels'] == []
    for old, new, row in zip(args[2], output, info['lines']):
        mark = np.all(old[:, 85:115] == np.array([15, 15, 15], np.float32) / 255, axis=2)
        if mark.any():
            assert row['left_trim_px'] == 0
            assert row['gutter_slice']['reason'] == 'unexplained_visible_prefix_ink'
            np.testing.assert_array_equal(old[:, 85:115], new[:, 85:115])
    _assert_contract(args[0], args[2], output, info)


def test_uncertain_paper_keeps_original_pixels():
    args = _fixture(weak=True)
    output, info, _ = clean_crops(*args)
    assert not info['paper_cleanup']['active']
    assert info['removed_pixels_sum_over_crops'] == 0
    for a, b in zip(args[2], output):np.testing.assert_array_equal(a, b)


def test_accepted_split_component_bbox_is_protected_from_both_reasons():
    args = list(_fixture(holes=True))
    args[3]['component_ownership'] = [{'split': True, 'bbox_xyxy': [0, 80, 115, 121]}]
    output, info, _ = clean_crops(*args)
    np.testing.assert_array_equal(output[0][:, :115], args[2][0][:, :115])
    assert info['protected_split_component_bboxes_xyxy'] == [[0, 80, 115, 121]]


def test_zero_and_single_rows_abstain_with_explicit_same_shape_audits():
    image, guides, crops, isolation, detector = _fixture(holes=True)
    out, info, _ = clean_crops(image, [], [], None, detector)
    assert out == [] and info['lines'] == []
    out, info, _ = clean_crops(image, guides[:1], crops[:1], None, detector)
    np.testing.assert_array_equal(out[0], crops[0])
    assert info['removed_pixels_sum_over_crops'] == 0 and not info['active_multirow_review']


def test_already_white_bytes_are_excluded_from_actual_removal_masks():
    args = list(_fixture())
    for crop in args[2]:crop[:, :10] = .9999
    output, info, _ = clean_crops(*args)
    assert all(not _decode(row['actual_removed_mask_rle'])[:, :10].any() for row in info['lines'])
    _assert_contract(args[0], args[2], output, info)


def test_bbox_shape_disagreement_is_rejected_before_uncontrolled_crop_changes():
    args = list(_fixture())
    args[2][0] = args[2][0][1:]
    with pytest.raises(ValueError, match='shape'):
        clean_crops(*args)


@pytest.mark.parametrize('bad', [np.full((41, 525, 3), np.nan),
                                  np.full((41, 525, 3), 1.01),
                                  np.ones((41, 525)), np.ones((41, 525, 4))])
def test_invalid_crop_values_or_channels_cannot_be_hidden_by_rgb_quantization(bad):
    args = list(_fixture())
    args[2][0] = bad
    with pytest.raises(ValueError, match='finite normalized'):
        clean_crops(*args)


def test_missing_kept_body_chain_abstains_instead_of_inventing_a_margin():
    args = list(_fixture(holes=True))
    args[4]['rows'][0]['glyph_chain_support'] = []
    output, info, _ = clean_crops(*args)
    assert not info['active_multirow_review']
    assert info['paper_cleanup']['reason'] == 'unsupported_text_body_abstention'
    for old, new in zip(args[2], output):
        np.testing.assert_array_equal(old, new)


def _replace_image(args, image):
    args[0] = image
    args[2] = [image[b[1]:b[3], b[0]:b[2]].copy()
               for b in [line['bbox_xyxy'] for line in args[3]['lines']]]


def test_shadow_edge_mistaken_for_paper_cannot_shave_faint_existing_text():
    args = list(_fixture())
    shaded = args[0].copy()
    shaded[:, :230] *= .48
    shaded = ndi.gaussian_filter(shaded, (1.2, 1.2, 0))
    _replace_image(args, shaded)
    # The detector found right-hand text, but its bright-region polygon is an
    # internal illumination edge, not the physical page boundary.
    bad = args[4]['background_row_review']['paper_candidates'][0]
    bad['corners_xy'][0][0] = bad['corners_xy'][3][0] = 210
    output, info, _ = clean_crops(*args)
    assert info['paper_cleanup']['reason'] == 'paper_boundary_conflicts_with_supported_text_body'
    assert not info['paper_cleanup']['active']
    for old, new in zip(args[2], output):
        np.testing.assert_array_equal(old, new)


def test_long_cloth_edge_cannot_get_whole_component_protection_from_paper_noise():
    args = list(_fixture())
    image = args[0].copy()
    image[45:615, 62:76] = .1
    _replace_image(args, image)
    output, info, _ = clean_crops(*args)
    assert all(np.all(crop[:, 62:66] == 1) for crop in output)
    review = info['paper_cleanup']['crossing_component_review']
    assert any(r['credible_interior_pixels'] >= 3 and not r['protected']
               and not r['bounded_glyph_or_word'] and r['body_support_pixels'] == 0 for r in review)


def test_faint_near_edge_punctuation_and_detached_prefix_keep_their_halos():
    args = list(_fixture(edge_ink=True))
    image = args[0].copy()
    image[40:620, 60:70] = .95
    image[158:163, 66:77] = .82
    _replace_image(args, image)
    output, info, _ = clean_crops(*args)
    # Includes original gray foreground plus the surrounding same-source halo.
    np.testing.assert_array_equal(output[1][18:23, 66:77], args[2][1][18:23, 66:77])
    for y, x in [(20, 65), (20, 77), (17, 70), (23, 70)]:
        np.testing.assert_array_equal(output[1][y, x], args[2][1][y, x])
    assert any(r['bounded_glyph_or_word'] and r['protected']
               for r in info['paper_cleanup']['crossing_component_review'])


def test_confirmed_hole_gutter_is_an_exact_slice_after_unchanged_whitening():
    args = _fixture(holes=True)
    output, info, _ = clean_crops(*args)
    _assert_contract(args[0], args[2], output, info)
    assert info['trimmed_line_count'] == 4
    assert not info['same_crop_shapes_and_source_bboxes']
    assert info['same_crop_slots_and_base_source_bboxes'] and not info['resampled']
    assert all(r['left_trim_px'] == 133 for r in info['lines'])
    for i, crop in enumerate(output):
        np.testing.assert_array_equal(crop[:, 150-133:], args[2][i][:, 150:])


@pytest.mark.parametrize('kind', ['I', 'dot', 'O'])
@pytest.mark.parametrize('holes', [False, True])
def test_unknown_visible_prefix_ink_vetoes_gutter_slice(kind, holes):
    args = list(_fixture(holes=holes))
    page = Image.fromarray(np.rint(args[0] * 255).astype(np.uint8))
    pen = ImageDraw.Draw(page)
    if kind == 'I':pen.line((122, 92, 122, 107), fill=(30, 30, 30), width=2)
    if kind == 'dot':pen.rectangle((121, 98, 123, 100), fill=(90, 90, 90))
    if kind == 'O':pen.ellipse((117, 92, 130, 107), outline=(30, 30, 30), width=2)
    _replace_image(args, np.asarray(page, dtype=np.float32) / 255)
    output, info, _ = clean_crops(*args)
    assert info['lines'][0]['left_trim_px'] == 0
    assert info['lines'][0]['gutter_slice']['reason'] == 'unexplained_visible_prefix_ink'
    np.testing.assert_array_equal(output[0][:, 117:131], args[2][0][:, 117:131])
    _assert_contract(args[0], args[2], output, info)


def test_every_possible_kept_chain_limits_cut_including_isolated_prefix():
    args = list(_fixture(holes=True))
    image = args[0].copy();image[92:108, 122:125] = .12
    _replace_image(args, image)
    args[4]['rows'][0]['glyph_chain_support'].append(
        {'x0': 120, 'x1': 127, 'ink_pixels': 48, 'kept': True})
    output, info, _ = clean_crops(*args)
    row = info['lines'][0]
    assert row['gutter_slice']['minimum_possible_text_chain_left'] == 120
    assert row['left_trim_px'] == 113
    np.testing.assert_array_equal(output[0][:, 122-113:125-113], args[2][0][:, 122:125])
    _assert_contract(args[0], args[2], output, info)


def test_explained_clutter_cannot_hide_credible_prefix_in_the_same_kept_chain():
    args = list(_fixture(holes=True))
    image = args[0].copy();image[92:108, 122:125] = .25
    _replace_image(args, image)
    args[4]['rows'][0]['glyph_chain_support'].append(
        {'x0': 10, 'x1': 126, 'ink_pixels': 50, 'kept': True})
    output, info, _ = clean_crops(*args)
    row = info['lines'][0]
    mixed = row['gutter_slice']['kept_chain_reviews'][1]
    assert mixed['visible_ink_pixels'] > mixed['unexplained_ink_pixels'] > 0
    assert mixed['possible_text'] and row['left_trim_px'] == 0
    np.testing.assert_array_equal(output[0][:, 122:125], args[2][0][:, 122:125])
    _assert_contract(args[0], args[2], output, info)


def test_protected_split_prefix_vetoes_a_gutter_cut_even_outside_main_chain():
    args = list(_fixture(holes=True))
    args[3]['component_ownership'] = [{'split': True, 'bbox_xyxy': [121, 80, 129, 121]}]
    output, info, _ = clean_crops(*args)
    assert info['lines'][0]['left_trim_px'] == 0
    assert info['lines'][0]['gutter_slice']['reason'] == 'protected_crossing_or_split_prefix'
    _assert_contract(args[0], args[2], output, info)


def test_a_hole_crossing_the_candidate_cut_forces_abstention():
    args = list(_fixture(holes=True))
    args[4]['rows'][0]['glyph_chain_support'][0]['x0'] = 114
    output, info, _ = clean_crops(*args)
    assert info['lines'][0]['left_trim_px'] == 0
    assert info['lines'][0]['gutter_slice']['reason'] == 'accepted_hole_is_not_entirely_left_of_cut'
    _assert_contract(args[0], args[2], output, info)


@pytest.mark.parametrize('grayscale,uint8', [(False, False), (True, False),
                                           (False, True), (True, True)])
def test_slice_preserves_gray_rgb_and_byte_float_source_samples(grayscale, uint8):
    args = list(_fixture(holes=True))
    image = args[0]
    if grayscale:image = (image @ [.299, .587, .114]).astype(np.float32)
    if uint8:image = np.rint(image * 255).astype(np.uint8)
    _replace_image(args, image)
    output, info, _ = clean_crops(*args)
    assert info['trimmed_line_count'] == 4
    assert all(a.dtype == b.dtype for a, b in zip(args[2], output))
    _assert_contract(args[0], args[2], output, info)


def test_actual_paper_exterior_prefix_can_authorize_slice_without_punch_holes():
    args = _fixture()
    output, info, _ = clean_crops(*args)
    assert info['punch_holes']['accepted_labels'] == []
    assert info['trimmed_line_count'] == 4
    assert all(row['left_trim_px'] == 133 for row in info['lines'])
    for row in info['lines']:
        assert row['gutter_slice']['trigger_sources'] == ['paper_exterior_prefix']
        assert row['gutter_slice']['actual_paper_exterior_pixels_in_prefix'] > 0
    _assert_contract(args[0], args[2], output, info)


def test_right_only_paper_cleanup_cannot_authorize_a_left_slice():
    args = list(_fixture())
    for i, row in enumerate(args[3]['lines']):
        row['bbox_xyxy'][2] = 600
        args[1][i][1][0] = args[1][i][2][0] = 599
    _replace_image(args, args[0])
    for crop in args[2]:crop[:, :140] = 1
    output, info, _ = clean_crops(*args)
    assert info['paper_cleanup']['active']
    assert all(row['removed_pixels'] > 0 for row in info['lines'])
    for row in info['lines']:
        assert row['left_trim_px'] == 0
        assert row['gutter_slice']['actual_paper_exterior_pixels_in_prefix'] == 0
        assert row['gutter_slice']['reason'] == 'no_nonwhite_hole_or_paper_exterior_support_in_discarded_prefix'
    _assert_contract(args[0], args[2], output, info)


def test_no_visible_gutter_clutter_preserves_original_crop_sampling():
    args = list(_fixture())
    for crop in args[2]:crop[:, :135] = 1
    output, info, _ = clean_crops(*args)
    assert info['trimmed_line_count'] == 0 and info['removed_pixels_sum_over_crops'] == 0
    for old, new in zip(args[2], output):
        np.testing.assert_array_equal(old, new)


def test_an_isolated_short_prefix_without_holes_is_not_silently_dropped():
    args = list(_fixture())
    image = args[0].copy()
    image[95:105, 116:119] = .18
    image[95:98, 116:124] = .18
    image[98:106, 126:129] = .18
    image[103:106, 126:134] = .18
    _replace_image(args, image)
    output, info, _ = clean_crops(*args)
    assert info['lines'][0]['left_trim_px'] == 0
    assert info['lines'][0]['gutter_slice']['reason'] == 'unexplained_visible_prefix_ink'
    np.testing.assert_array_equal(output[0][:, 116:134], args[2][0][:, 116:134])
    _assert_contract(args[0], args[2], output, info)


@pytest.mark.parametrize('kind', ['I', 'dot'])
def test_kept_prefix_inside_paper_edge_band_still_limits_cut(kind):
    args = list(_fixture())
    image = args[0].copy()
    if kind == 'I':image[92:108, 72:74] = .15
    else:image[98:101, 72:74] = .22
    _replace_image(args, image)
    args[4]['rows'][0]['glyph_chain_support'].append(
        {'x0': 72, 'x1': 73, 'ink_pixels': 32 if kind == 'I' else 6, 'kept': True})
    output, info, _ = clean_crops(*args)
    row = info['lines'][0]
    assert row['gutter_slice']['minimum_possible_text_chain_left'] == 72
    assert row['left_trim_px'] <= 65
    trim = row['left_trim_px']
    np.testing.assert_array_equal(output[0][:, 72-trim:74-trim], args[2][0][:, 72:74])
    _assert_contract(args[0], args[2], output, info)
