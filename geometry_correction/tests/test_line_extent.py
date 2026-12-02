"""Image-only endpoint recovery: no models, OCR, transcripts or capture IDs."""
import json

import numpy as np
import pytest

from geometry_correction.line_extent import extend_line_extents


def _quad(left, top, right, bottom):
    return [[left, top], [right, top], [right, bottom], [left, bottom]]


def _glyph(image, x, y, width=11, height=20):
    image[y:y + height, x:x + 2] = .10
    image[y:y + 2, x:x + width] = .10
    image[y + height - 2:y + height, x:x + width] = .10
    image[y:y + height, x + width - 2:x + width] = .10


def _fixture():
    image = np.ones((200, 420), np.float32)
    guides = np.array([_quad(80, 44, 250, 66), _quad(80, 96, 250, 114), _quad(80, 144, 250, 166)], float)
    for y in (45, 97, 145):
        for x in (90, 120, 150, 180, 210):
            _glyph(image, x, y, height=18)
    return image, guides


def _contains(quad, x, y):
    top = quad[0, 1] + (x - quad[0, 0]) * (quad[1, 1] - quad[0, 1]) / (quad[1, 0] - quad[0, 0])
    bottom = quad[3, 1] + (x - quad[3, 0]) * (quad[2, 1] - quad[3, 1]) / (quad[2, 0] - quad[3, 0])
    return quad[:, 0].min() <= x <= quad[:, 0].max() and top <= y <= bottom


def test_recovers_tall_leading_word_and_trailing_components_without_shrinking():
    image, guides = _fixture()
    _glyph(image, 35, 88, height=25)
    _glyph(image, 51, 95, height=18)
    _glyph(image, 263, 94, height=20)
    _glyph(image, 278, 96, height=18)
    grown, audit = extend_line_extents(image, guides, typical_height=18)
    assert grown.shape == guides.shape and len(audit['lines']) == 3
    assert _contains(grown[1], 35, 88) and _contains(grown[1], 288, 113)
    for row, old in zip(grown, guides):
        assert all(_contains(row, x, y) for x, y in old)
    assert audit['lines'][1]['changed']
    json.dumps(audit)  # Diagnostics must be directly serializable by the runner.


def test_dark_paper_component_evidence_recovers_owned_prefix_and_suffix():
    image,guides=_fixture()
    _glyph(image,35,88,height=25)
    _glyph(image,51,95,height=18)
    _glyph(image,263,94,height=20)
    _glyph(image,278,96,height=18)
    image*=.35
    before=image.copy()
    grown,audit=extend_line_extents(image,guides,typical_height=18)
    assert _contains(grown[1],35,88) and _contains(grown[1],288,113)
    assert audit['lines'][1]['changed']
    np.testing.assert_array_equal(image,before)


def test_neighbor_rows_and_far_below_last_row_cannot_supply_word_extents():
    image, guides = _fixture()
    _glyph(image, 40, 44, height=20)
    _glyph(image, 270, 180, height=18)
    grown, _ = extend_line_extents(image, guides, typical_height=18)
    assert grown[0, :, 0].min() < 40
    assert grown[1, :, 0].min() == guides[1, :, 0].min()
    assert grown[2, :, 0].max() == guides[2, :, 0].max()


def test_page_nontext_mask_prevents_readding_excluded_hole_or_background():
    image, guides = _fixture()
    _glyph(image, 35, 94, height=20)
    allowed = np.ones(image.shape, bool)
    allowed[:, :70] = False
    before = allowed.copy()
    grown, audit = extend_line_extents(image, guides, typical_height=18, allowed_mask=allowed)
    np.testing.assert_array_equal(allowed, before)
    assert grown[1, :, 0].min() == guides[1, :, 0].min()
    assert audit['allowed_mask_used']


def test_frame_fragments_cannot_chain_a_real_edge_word_to_the_image_border():
    image, guides = _fixture()
    _glyph(image, 35, 94, height=20)
    image[98:111, :2] = .10
    grown, audit = extend_line_extents(image, guides, typical_height=18)
    assert 0 < grown[1, :, 0].min() < 35
    assert audit['rejected_components'].get('frame_touching_fragment', 0) > 0


def test_ruling_and_multirow_connected_ink_do_not_extend_a_row():
    image, guides = _fixture()
    image[104:106, 252:410] = .10
    image[50:115, 40:43] = .10
    grown, audit = extend_line_extents(image, guides, typical_height=18)
    assert grown[1, :, 0].min() == guides[1, :, 0].min()
    assert grown[1, :, 0].max() <= 255
    assert audit['ruling_pixels_removed'] > 0


def test_growth_is_bounded_and_disconnected_distant_ink_is_not_borrowed():
    image, guides = _fixture()
    for x in (265, 290, 315, 340, 365, 395):
        _glyph(image, x, 96, height=18)
    grown, audit = extend_line_extents(image, guides, typical_height=18)
    assert grown[1, :, 0].max() <= guides[1, :, 0].max() + audit['maximum_growth_px']
    assert audit['lines'][1]['growth_capped_component_labels']
    blank, one = np.ones((100, 400), np.float32), np.array([_quad(80, 40, 220, 62)], float)
    _glyph(blank, 280, 41, height=20)
    unchanged, _ = extend_line_extents(blank, one, typical_height=18)
    np.testing.assert_array_equal(unchanged, one)


@pytest.mark.parametrize('rgb', [False, True])
@pytest.mark.parametrize('uint8', [False, True])
def test_gray_rgb_uint8_float_inputs_are_not_mutated(rgb, uint8):
    image, guides = _fixture()
    _glyph(image, 263, 96, height=18)
    if rgb:
        image = np.repeat(image[:, :, None], 3, axis=2)
    if uint8:
        image = np.rint(image * 255).astype(np.uint8)
    old_image, old_guides = image.copy(), guides.copy()
    grown, _ = extend_line_extents(image, guides, typical_height=18)
    np.testing.assert_array_equal(image, old_image)
    np.testing.assert_array_equal(guides, old_guides)
    assert grown[1, :, 0].max() > guides[1, :, 0].max()


def test_blank_empty_and_all_disallowed_support_preserve_slots():
    image, guides = _fixture()
    empty, audit = extend_line_extents(image, [])
    assert empty.shape == (0, 4, 2) and audit['row_count'] == 0
    for pixels, mask in [(np.ones_like(image), None), (image, np.zeros(image.shape, bool))]:
        grown, audit = extend_line_extents(pixels, guides, typical_height=18, allowed_mask=mask)
        np.testing.assert_array_equal(grown, guides)
        assert audit['changed_rows'] == 0


def test_extending_one_row_cannot_expose_crossing_extrapolated_neighbor_centers():
    image = np.ones((210, 420), np.float32)
    guides = np.array([[[80, 40], [250, 14.5], [250, 34.5], [80, 60]],
                       [[80, 60], [250, 85.5], [250, 105.5], [80, 80]],
                       _quad(80, 144, 250, 166)], float)
    _glyph(image, 4, 145, height=18)
    grown, audit = extend_line_extents(image, guides, typical_height=30)
    np.testing.assert_array_equal(grown, guides)
    assert any(line['refusal'] for line in audit['lines'])


def test_unsafe_combined_envelope_does_not_discard_an_already_safe_prefix():
    image = np.ones((190, 360), np.float32)
    guides = np.array([_quad(80, 44, 250, 74), _quad(80, 74, 250, 104),
                       _quad(80, 114, 250, 144)], float)
    for y in (50, 80, 124):
        for x in (90, 120, 150, 210):
            _glyph(image, x, y, height=18)
    # A mostly owned descender fits alone, but not together with the ascender.
    _glyph(image, 185, 61, height=12)
    image[71:83, 185:187] = .10
    without_prefix, _ = extend_line_extents(image, guides, typical_height=18)
    assert _contains(without_prefix[0], 185, 82)
    _glyph(image, 35, 37, height=18)
    original = image.copy()
    grown, audit = extend_line_extents(image, guides, typical_height=18)
    assert _contains(grown[0], 35, 37) and _contains(grown[0], 45, 54)
    assert not _contains(grown[0], 185, 82)
    for row, old in zip(grown, guides):
        assert all(_contains(row, x, y) for x, y in old)
    refused = audit['lines'][0]['rejected_expansion_components']
    assert any(c['reason'] == 'vertical_envelope_exceeds_row_corridor' for c in refused)
    assert not ({c['label'] for c in refused} &
                {c['label'] for c in audit['lines'][0]['accepted_components']})
    np.testing.assert_array_equal(image, original)
    json.dumps(audit)


def test_global_center_reversal_clears_the_accepted_component_inventory():
    image = np.ones((210, 420), np.float32)
    guides = np.array([[[80, 40], [250, 14.5], [250, 34.5], [80, 60]],
                       [[80, 60], [250, 85.5], [250, 105.5], [80, 80]],
                       _quad(80, 144, 250, 166)], float)
    _glyph(image, 4, 145, height=18)
    grown, audit = extend_line_extents(image, guides, typical_height=30)
    np.testing.assert_array_equal(grown, guides)
    assert all(not line['accepted_components'] for line in audit['lines'])
    assert any(c['reason'] in {'expansion_would_cross_row_centers',
                               'expanded_union_exposes_crossing_row_centers'}
               for line in audit['lines'] for c in line['rejected_expansion_components'])


def test_an_early_refused_component_cannot_bridge_to_unreachable_ink():
    image = np.ones((190, 360), np.float32)
    guides = np.array([_quad(80, 44, 250, 74), _quad(80, 74, 250, 104),
                       _quad(80, 114, 250, 144)], float)
    for y in (50, 80, 124):
        for x in (90, 120, 150, 210):
            _glyph(image, x, y, height=18)
    _glyph(image, 45, 49, height=12)
    image[30:50, 45:47] = .10  # Earliest CC exceeds the original corridor.
    _glyph(image, 65, 48, height=18)
    _glyph(image, 2, 49, height=18)  # Reachable only through the refused CC.
    grown, audit = extend_line_extents(image, guides, typical_height=18)
    row = audit['lines'][0]
    assert 50 < grown[0, :, 0].min() < 65
    assert any(c['x0'] == 45 and c['reason'] == 'vertical_envelope_exceeds_row_corridor'
               for c in row['rejected_expansion_components'])
    assert row['unreachable_component_count'] >= 1
    assert all(c['x0'] != 2 and c['x0'] != 45 for c in row['accepted_components'])


@pytest.mark.parametrize('fault', ['nan_image', 'range', 'nan_quad', 'outside', 'reversed', 'unordered', 'bad_mask', 'nan_height'])
def test_invalid_image_guides_mask_and_scale_raise_clean_errors(fault):
    image, guides = _fixture()
    kwargs = {'typical_height': 18}
    if fault == 'nan_image': image[0, 0] = np.nan
    if fault == 'range': image[0, 0] = 2
    if fault == 'nan_quad': guides[0, 0, 0] = np.nan
    if fault == 'outside': guides[0, 0, 0] = -1
    if fault == 'reversed': guides[0] = guides[0, [1, 0, 3, 2]]
    if fault == 'unordered': guides = guides[::-1]
    if fault == 'bad_mask': kwargs['allowed_mask'] = np.ones(image.shape, np.uint8)
    if fault == 'nan_height': kwargs['typical_height'] = np.nan
    with pytest.raises(ValueError):
        extend_line_extents(image, guides, **kwargs)
