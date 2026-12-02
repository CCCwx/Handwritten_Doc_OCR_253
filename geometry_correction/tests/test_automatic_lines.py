"""Automatic-row scoring must retain count and reading-order failures."""

from copy import deepcopy
import json

import numpy as np
import pytest

from geometry_correction.line_matching import match_lines, matched_line_metrics, page_metrics


def box(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def test_thin_rows_agree_with_loose_guides_without_an_iou_half_gate():
    references = [box(10, 10, 110, 30), box(10, 50, 110, 70)]
    predictions = [box(10, 18, 110, 22), box(10, 58, 110, 62)]
    result = match_lines(predictions, references)

    assert result["true_positives"] == 2
    assert result["precision"] == result["recall"] == result["f1"] == 1
    assert [m["polygon_iou"] for m in result["matches"]] == pytest.approx([.2, .2])
    json.dumps(result, allow_nan=False)


def test_sloped_quads_match_their_own_bands_without_mutation():
    references = np.array([[[10, 10], [110, 30], [110, 50], [10, 30]],
                           [[10, 50], [110, 70], [110, 90], [10, 70]]], float)
    predictions = references.copy()
    predictions[:, :, 1] += 2
    before_refs, before_preds = references.copy(), predictions.copy()
    result = match_lines(predictions, references)
    assert [(m["reference_index"], m["prediction_index"]) for m in result["matches"]] == [(0, 0), (1, 1)]
    assert result["mean_matched_polygon_iou"] == pytest.approx(9 / 11)
    np.testing.assert_array_equal(references, before_refs)
    np.testing.assert_array_equal(predictions, before_preds)


def test_sheared_quad_agrees_with_itself_even_when_top_and_bottom_x_ranges_do_not_overlap():
    guide = [[[0, 0], [10, 1], [30, 11], [20, 10]]]
    matching = match_lines(guide, guide)
    assert matching["true_positives"] == 1
    assert matching["matches"][0]["vertical_overlap"] == pytest.approx(1)
    assert matching["matches"][0]["polygon_iou"] == pytest.approx(1)


def test_ordered_matcher_abstains_instead_of_reordering_or_forcing_count_matches():
    references = [box(10, 10, 110, 30), box(10, 50, 110, 70)]
    reversed_rows = match_lines(references[::-1], references)
    assert reversed_rows["true_positives"] == 1
    assert reversed_rows["false_positives"] == reversed_rows["false_negatives"] == 1
    elsewhere = [box(200, 10, 300, 30), box(200, 50, 300, 70)]
    rejected = match_lines(elsewhere, references)
    assert rejected["count_exact"] is True
    assert rejected["true_positives"] == 0 and rejected["precision"] == rejected["recall"] == 0


def test_merge_and_split_hints_do_not_hide_missing_or_extra_rows():
    references = [box(10, 10, 110, 30), box(10, 50, 110, 70)]
    merged = match_lines([box(10, 10, 110, 70)], references)
    assert merged["true_positives"] == 1 and merged["false_negatives"] == 1
    assert merged["merge_candidates"] == [{"prediction_index": 0, "reference_indices": [0, 1]}]
    split = match_lines([box(10, 10, 55, 30), box(60, 10, 110, 30)], references[:1])
    assert split["true_positives"] == 1 and split["false_positives"] == 1
    assert split["precision"] == .5 and split["recall"] == 1
    assert split["split_candidates"] == [{"reference_index": 0, "prediction_indices": [0, 1]}]


def test_no_proposals_keep_full_page_and_physical_line_deletion_denominators():
    references = ["a", "bc"]
    matching = match_lines([], [box(10, 10, 110, 30), box(10, 50, 110, 70)])
    assert matching["unmatched_reference_indices"] == [0, 1]
    assert matching["false_negatives"] == 2 and matching["false_positives"] == 0
    page = page_metrics(references, [])
    lines = matched_line_metrics(references, [], matching)
    assert page["char_errors"] == page["char_count"] == 4  # Page includes the interline space.
    assert lines["char_errors"] == lines["char_count"] == 3
    assert page["word_errors"] == page["word_count"] == 2


def test_extra_predictions_are_insertions_in_both_metrics_and_cer_is_not_capped():
    guides = [box(10, 10, 110, 30), box(10, 50, 110, 70)]
    matching = match_lines(guides + [box(10, 90, 110, 110)], guides)
    references, predictions = ["a", "bc"], ["a", "bc", "extra"]
    page = page_metrics(references, predictions)
    lines = matched_line_metrics(references, predictions, matching)
    assert matching["unmatched_prediction_indices"] == [2]
    assert page["char_errors"] == 6 and page["char_count"] == 4
    assert lines["char_errors"] == 5 and lines["char_count"] == 3
    assert page["cer"] > 1 and lines["cer"] > 1
    assert page["word_errors"] == lines["word_errors"] == 1


def test_page_score_ignores_geometry_matching_and_preserves_prediction_reading_order():
    references = ["alpha", "beta"]
    good = page_metrics(references, ["alpha", "beta"])
    reversed_rows = page_metrics(references, ["beta", "alpha"])
    assert good["char_errors"] == 0
    assert reversed_rows["char_errors"] > 0 and reversed_rows["word_errors"] == 2


def test_supplemental_alignment_cannot_drop_an_extra_prediction():
    guide = [box(10, 10, 110, 30)]
    matching = match_lines(guide + [box(10, 50, 110, 70)], guide)
    tampered = deepcopy(matching)
    tampered["alignment"] = [entry for entry in tampered["alignment"] if entry["prediction_index"] != 1]
    with pytest.raises(ValueError, match="discarded"):
        matched_line_metrics(["alpha"], ["alpha", "extra"], tampered)


@pytest.mark.parametrize("bad", [[[]], np.zeros((1, 4, 2)), [[[0, 0], [10, 0], [10, np.nan], [0, 10]]]])
def test_matching_rejects_invalid_quadrilaterals(bad):
    with pytest.raises(ValueError):
        match_lines(bad, [box(10, 10, 110, 30)])


def _synthetic_page(row_baselines):
    image = np.full((200, 300), .95, np.float32)
    for baseline in row_baselines:
        for x in range(30, 231, 25):
            image[baseline - 14:baseline + 1, x:x + 2] = .2
            image[baseline - 14:baseline + 1, x + 7:x + 9] = .2
            image[baseline - 1:baseline + 1, x:x + 9] = .2
        image[baseline + 9:baseline + 10, 10:290] = .65
    return image


@pytest.mark.parametrize("rgb,uint8", [(False, False), (True, True)])
def test_detector_finds_ordered_rows_from_only_pixels_and_preserves_the_image(rgb, uint8):
    from geometry_correction.automatic_lines import propose_guides

    image = _synthetic_page([50, 100, 150])
    if rgb:
        image = np.repeat(image[..., None], 3, axis=-1)
    if uint8:
        image = np.rint(image * 255).astype(np.uint8)
    before = image.copy()
    quads, details, overlay = propose_guides(image)

    assert len(quads) == details["detected_line_count"] == 3
    assert details["status"] == "ok" and details["automatic"]
    assert details["manual_inputs_used"] is False
    centers = np.mean(np.asarray(quads), axis=1)[:, 1]
    assert np.all(np.diff(centers) > 0)
    np.testing.assert_allclose(centers, [43, 93, 143], atol=3)
    assert overlay.size == (300, 200)
    np.testing.assert_array_equal(image, before)


def test_detector_reports_blank_and_single_row_without_inventing_a_count():
    from geometry_correction.automatic_lines import propose_guides

    blank, empty, _ = propose_guides(np.ones((200, 300), np.float32))
    assert blank == [] and empty["status"] == "no_rows" and empty["detected_line_count"] == 0
    single, details, _ = propose_guides(_synthetic_page([100]))
    assert len(single) == details["detected_line_count"] == 1
    assert details["status"] == "single_row"


@pytest.mark.parametrize("image", [np.full((20, 30), np.nan), np.ones((20, 30, 4)),
                                    np.full((20, 30), 255., np.float32)])
def test_detector_rejects_invalid_image_contracts(image):
    from geometry_correction.automatic_lines import propose_guides

    with pytest.raises(ValueError):
        propose_guides(image)


def test_prepare_keeps_every_proposal_when_joint_isolation_fails_without_using_truth_or_ocr(tmp_path, monkeypatch):
    from PIL import Image
    from framework.io import write_image, write_json
    from geometry_correction import automatic_study as study

    image = _synthetic_page([50, 100, 150])
    write_image(tmp_path / "prepared.png", image)
    write_image(tmp_path / "source.png", image)
    geometries = {name: {"H_input_to_output": np.eye(3).tolist(), "status": "identity"}
                  for name in ("raw", "v1", "v2")}
    for name in geometries:
        write_image(tmp_path / "geometry" / name / "sample" / "restored.png", image)
    row = {"sample_id": "sample", "page_id": "page", "capture_condition": "clear",
           "input": "prepared.png", "prepared_sha256": study.sha256(tmp_path / "prepared.png"),
           "source_input": "source.png", "source_sha256": study.sha256(tmp_path / "source.png"),
           "prepared_size": [300, 200], "geometry": geometries,
           "lines": ["first reference", "second reference"]}
    write_json(tmp_path / "manifest.json", {"records": [row]})
    write_json(tmp_path / "manual-control.json", {"records": []})
    predicted = [box(25, 30, 245, 55), box(25, 80, 245, 105), box(25, 130, 245, 155)]
    calls = []

    def image_only_proposals(full_image):
        calls.append(full_image.shape)
        return predicted, {"status": "ok", "detected_line_count": 3,
                           "automatic": True, "manual_inputs_used": False}, Image.new("RGB", (300, 200))

    def unsupported_joint_isolation(body, guides):
        assert len(guides) == 3
        raise ValueError("Unsupported synthetic row separation")

    def forbidden(*args, **kwargs):
        raise AssertionError("Preparation must not use reference matching or load OCR")

    monkeypatch.setattr(study, "propose_guides", image_only_proposals)
    monkeypatch.setattr(study, "isolate_lines", unsupported_joint_isolation)
    monkeypatch.setattr(study, "FixedTrOCR", forbidden)
    monkeypatch.setattr(study, "match_lines", forbidden)
    output = study.build(tmp_path)
    records = json.loads((output / "plan.json").read_text())["records"]

    assert calls == [(200, 300, 3)] * 3  # Complete page pixels for each frozen geometry.
    assert len(records) == 3
    for record in records:
        assert record["status"] == "ok"
        assert record["reference"] == row["lines"]
        assert len(record["guides_page_xy"]) == len(record["crop_paths"]) == len(record["crop_keys"]) == 3
        assert record["unavailable_detection_indices"] == []
        assert record["isolation_failure"] == "Unsupported synthetic row separation"
        assert "bbox" in record["extraction_mode"]
        assert record["expected_count_used"] is False
        assert record["manual_guides_used_for_detection"] is False
        assert all(path is not None and (tmp_path / path).is_file() for path in record["crop_paths"])
