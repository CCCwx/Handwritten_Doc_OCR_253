"""Pixel/assignment checks for manually guided OCR preparation; no model required."""

import numpy as np
import pytest

from geometry_correction.line_extraction import isolate_lines
from geometry_correction.transforms import map_points


def _three_rows(rgb=False, uint8=False, biased=False):
    image = np.full((220, 260, 3) if rgb else (220, 260), .94, np.float32)
    colors = (np.array([[.08, .12, .16], [.18, .22, .26], [.28, .32, .36]], np.float32)
              if rgb else np.array([.12, .22, .32], np.float32))
    guides = []
    for i, baseline in enumerate((55, 100, 145)):
        for x in (30, 60, 90, 120, 150, 180):
            y = baseline + x // 35
            image[y - 10:y + 4, x:x + 8] = colors[i]
        # Detached dots and a connected descender must follow their own row.
        image[baseline - 18:baseline - 15, 62:65] = colors[i]
        bottom = baseline + (27 if i == 0 else 14)
        image[baseline + 8:bottom, 152:155] = colors[i]
        offset = (4, -4, 3)[i] if biased else 0
        guides.append([[18, baseline - 26 + offset], [225, baseline - 20 + offset],
                       [225, baseline + 34 + offset], [18, baseline + 28 + offset]])
    if uint8:
        image = np.rint(image * 255).astype(np.uint8)
        colors = np.rint(colors * 255).astype(np.uint8).astype(np.float32) / 255
    return image, np.asarray(guides, float), colors


def _color_pixels(image, value):
    equal = np.isclose(image, value, rtol=0, atol=1e-7)
    return equal.all(axis=-1) if image.ndim == 3 else equal


@pytest.mark.parametrize("rgb,uint8,biased", [(False, False, False), (True, False, True),
                                             (False, True, True), (True, True, False)])
def test_isolation_preserves_ordered_strokes_and_dots_without_neighbor_ink(rgb, uint8, biased):
    image, guides, colors = _three_rows(rgb, uint8, biased)
    original, original_guides = image.copy(), guides.copy()
    normalized = image.astype(np.float32) / 255 if uint8 else image
    crops, details, overlay = isolate_lines(image, guides)

    assert len(crops) == 3
    assert details["manual_roi_diagnostic"] is True
    assert details["resampled"] is False
    assert details["missing_line_indices"] == []
    assert details["supported_line_count"] == 3
    assert overlay.size == (image.shape[1], image.shape[0])
    for i, (crop, line) in enumerate(zip(crops, details["lines"])):
        assert line["line_index"] == i and line["has_support"]
        assert _color_pixels(crop, colors[i]).sum() == _color_pixels(normalized, colors[i]).sum()
        assert all(not _color_pixels(crop, colors[j]).any() for j in range(3) if j != i)
        x0, y0, x1, y1 = line["bbox_xyxy"]
        source = normalized[y0:y1, x0:x1]
        assert source.shape == crop.shape
        # Every output pixel is the corresponding source pixel or paper white.
        source_equal = np.isclose(crop, source, rtol=0, atol=1e-7)
        white = crop == 1
        if rgb:
            source_equal, white = source_equal.all(axis=-1), white.all(axis=-1)
        assert (source_equal | white).all()
    np.testing.assert_array_equal(image, original)
    np.testing.assert_array_equal(guides, original_guides)


def test_isolation_translated_body_roi_has_the_same_crops():
    image, guides, _ = _three_rows(rgb=True, biased=True)
    larger = np.full((260, 310, 3), .94, np.float32)
    larger[20:240, 25:285] = image
    shifted = guides + [25, 20]
    direct, _, _ = isolate_lines(larger, shifted)
    body, _, _ = isolate_lines(image, guides)
    for a, b in zip(direct, body):
        np.testing.assert_array_equal(a, b)


@pytest.mark.parametrize("invalid", ["one_row", "nonfinite", "out_of_frame", "unordered", "zero_height"])
def test_isolation_rejects_unsupported_guides(invalid):
    image, guides, _ = _three_rows()
    if invalid == "one_row":
        guides = guides[:1]
    elif invalid == "nonfinite":
        guides[0, 0, 0] = np.nan
    elif invalid == "out_of_frame":
        guides[0, 0, 0] = -1
    elif invalid == "unordered":
        guides = guides[::-1]
    else:
        guides[1, 2:] = guides[1, [1, 0]]
    with pytest.raises(ValueError):
        isolate_lines(image, guides)


def test_isolation_blank_and_low_range_uint8_do_not_invent_supported_ink():
    image, guides, _ = _three_rows()
    with pytest.raises(ValueError, match="contrast"):
        isolate_lines(np.ones_like(image), guides)
    # uint8 0/1 has contrast 1/255, unlike normalized floating-point 0/1.
    low_range = (image > .5).astype(np.uint8)
    with pytest.raises(ValueError, match="contrast"):
        isolate_lines(low_range, guides)


def test_isolation_keeps_an_empty_middle_row_in_its_original_position():
    image, guides, colors = _three_rows(biased=True)
    image[_color_pixels(image, colors[1])] = .94
    crops, details, _ = isolate_lines(image, guides)

    assert len(crops) == len(details["lines"]) == 3
    assert details["missing_line_indices"] == [1]
    assert details["supported_line_count"] == 2
    assert [line["has_support"] for line in details["lines"]] == [True, False, True]
    assert not any(_color_pixels(crops[1], color).any() for color in colors)
    for i in (0, 2):
        assert _color_pixels(crops[i], colors[i]).sum() == _color_pixels(image, colors[i]).sum()


def test_short_final_row_does_not_steal_the_long_previous_rows_curved_tail():
    image = np.full((220, 320), .94, np.float32)
    colors = (.12, .22, .32)
    for i, baseline in enumerate((55, 100, 145)):
        for x in range(30, 281 if i < 2 else 111, 25):
            y = baseline + (round(max(0, x - 100) * .25) if i == 1 else 0)
            image[y - 10:y + 4, x:x + 9] = colors[i]
        image[baseline - 18:baseline - 15, 42:45] = colors[i]
    # Ruling continues beyond the short final row's actual text and guide span.
    for y in (64, 115, 155):
        image[y:y + 1, 18:300] = .7
    guides = np.array([[[18, 30], [295, 30], [295, 80], [18, 80]],
                       [[18, 74], [295, 116], [295, 158], [18, 116]],
                       [[18, 120], [125, 120], [125, 170], [18, 170]]], float)
    crops, details, _ = isolate_lines(image, guides)

    assert details["missing_line_indices"] == [] and len(crops) == 3
    for i, crop in enumerate(crops):
        assert _color_pixels(crop, colors[i]).sum() == _color_pixels(image, colors[i]).sum()
        assert all(not _color_pixels(crop, colors[j]).any() for j in range(3) if j != i)


def test_native_resize_uses_pixel_cells_and_has_an_exact_inverse():
    from geometry_correction.line_sampling import native_to_prepared

    matrix = native_to_prepared((301, 203), (128, 87))
    scale = np.array([128 / 301, 87 / 203])
    points = np.array([[0, 0], [300, 202], [79.25, 163.5]])
    expected = (points + .5) * scale - .5
    np.testing.assert_allclose(map_points(points, matrix), expected, atol=1e-12)
    np.testing.assert_allclose(map_points(expected, np.linalg.inv(matrix)), points, atol=1e-12)


@pytest.mark.parametrize("rgb", [False, True])
def test_native_density_identity_preserves_original_pixel_grid(rgb):
    from geometry_correction.line_sampling import native_to_prepared, sample_body

    image, native_guides, _ = _three_rows(rgb=rgb)
    native_wh, prepared_wh = (260, 220), (130, 110)
    scale = native_to_prepared(native_wh, prepared_wh)
    guides = map_points(native_guides.reshape(-1, 2), scale).reshape(-1, 4, 2)
    before, before_guides = image.copy(), guides.copy()
    tile, local_guides, details, support = sample_body(image, np.eye(3), prepared_wh, guides)

    matrix = np.asarray(details["H_native_to_tile"])
    np.testing.assert_allclose(matrix[:2, :2], np.eye(2), atol=1e-12)
    np.testing.assert_allclose(matrix[2], [0, 0, 1], atol=1e-12)
    x0, y0 = np.rint(-matrix[:2, 2]).astype(int)
    np.testing.assert_allclose(matrix[:2, 2], [-x0, -y0], atol=1e-12)
    yy, xx = np.indices(tile.shape[:2])
    source_x, source_y = xx + x0, yy + y0
    expected_support = ((source_x >= 0) & (source_x < image.shape[1]) &
                        (source_y >= 0) & (source_y < image.shape[0]))
    np.testing.assert_array_equal(support == 1, expected_support)
    np.testing.assert_array_equal(tile[expected_support], image[source_y[expected_support], source_x[expected_support]])
    assert (tile[~expected_support] == 1).all()
    np.testing.assert_allclose(local_guides, native_guides - [x0, y0], atol=1e-12)
    assert details["sampling_passes"] == 1
    np.testing.assert_array_equal(image, before)
    np.testing.assert_array_equal(guides, before_guides)


def test_samegrid_sampling_has_the_forward_page_geometry_on_a_coordinate_ramp():
    from geometry_correction.line_sampling import native_to_prepared, sample_body

    yy, xx = np.indices((220, 260))
    image = (.2 + .001 * yy + .002 * xx).astype(np.float32)
    _, native_guides, _ = _three_rows()
    scale = native_to_prepared((260, 220), (130, 110))
    guides = map_points(native_guides.reshape(-1, 2), scale).reshape(-1, 4, 2)
    page_h = np.array([[1, .12, 4], [.03, 1, 5], [.0003, .0001, 1]])
    tile, local_guides, details, support = sample_body(image, page_h, (130, 110), guides,
                                                     density_mode="samegrid")
    y, x = np.indices(tile.shape[:2])
    source = map_points(np.column_stack([x.ravel(), y.ravel()]), details["H_tile_to_native"])
    source = source.reshape(*tile.shape[:2], 2)
    interior = ((source[..., 0] > 8) & (source[..., 0] < 251) &
                (source[..., 1] > 8) & (source[..., 1] < 211) & (support == 1))
    assert interior.sum() > 100
    expected = .2 + .002 * source[..., 0] + .001 * source[..., 1]
    np.testing.assert_allclose(tile[interior], expected[interior], rtol=0, atol=2e-6)
    composed = np.asarray(details["H_native_to_tile"]) @ np.linalg.inv(scale)
    np.testing.assert_allclose(local_guides.reshape(-1, 2),
                               map_points(guides.reshape(-1, 2), composed), atol=1e-10)
    prepared_to_tile = np.asarray(details["H_prepared_to_tile"])
    # Crop translation can change; the saved page transform must still be forward.
    residual = prepared_to_tile @ np.linalg.inv(page_h)
    residual /= residual[2, 2]
    np.testing.assert_allclose(residual[:2, :2], np.eye(2), atol=1e-12)
    np.testing.assert_allclose(residual[2], [0, 0, 1], atol=1e-12)


@pytest.mark.parametrize("invalid", ["nonfinite_h", "singular_h", "horizon", "source_support", "nonfinite_guides"])
def test_sampling_rejects_invalid_geometry_before_returning_a_tile(invalid):
    from geometry_correction.line_sampling import native_to_prepared, sample_body

    image, native_guides, _ = _three_rows()
    scale = native_to_prepared((260, 220), (130, 110))
    guides = map_points(native_guides.reshape(-1, 2), scale).reshape(-1, 4, 2)
    matrix = np.eye(3)
    if invalid == "nonfinite_h":
        matrix[0, 0] = np.nan
    elif invalid == "singular_h":
        matrix[0] = 0
    elif invalid == "horizon":
        matrix[2] = [.02, 0, -1]
    elif invalid == "source_support":
        guides[0, 0, 0] = -2
    else:
        guides[0, 0, 1] = np.inf
    with pytest.raises(ValueError):
        sample_body(image, matrix, (130, 110), guides)


def test_failed_line_slots_keep_the_full_denominator_and_summary_uses_error_counts():
    from geometry_correction.line_study import score_record, summarize

    base = {"protocol": "native_isolated", "geometry": "raw", "status": "ok",
            "capture_condition": "tilt_medium", "missing_line_indices": [1],
            "reference": ["alpha", "beta", "gamma"]}
    scored = score_record(base, ["alpha", "", "gamma"])
    assert scored["char_errors"] == 4 and scored["char_count"] == 14
    assert scored["word_errors"] == 1 and scored["word_count"] == 3
    with pytest.raises(ValueError, match="empty"):
        score_record(base, ["alpha", "beta", "gamma"])
    with pytest.raises(ValueError, match="slot"):
        score_record(base, ["alpha", "gamma"])

    failed = score_record({**base, "status": "error", "capture_condition": "clear",
                           "reference": ["x"], "missing_line_indices": [0]}, [""])
    summaries = summarize([failed, scored])
    all_rows = next(row for row in summaries if row["subset"] == "all11")
    tilts = next(row for row in summaries if row["subset"] == "five_tilts")
    assert all_rows["annotated_lines"] == 4 and all_rows["available_lines"] == 2
    assert all_rows["extraction_errors"] == 1
    assert all_rows["cer"] == pytest.approx(5 / 15)
    assert all_rows["wer"] == pytest.approx(2 / 4)
    assert tilts["captures"] == 1 and tilts["annotated_lines"] == 3
    assert tilts["char_errors"] == 4 and tilts["char_count"] == 14

