"""Composition must preserve pixels, branch failures and full-page denominators.

These tests use small images and fake restoration modules, never neural models
or OCR. They exercise the image handoffs that make an order comparison valid.
"""

import numpy as np
import pytest
from PIL import Image

from framework.contracts import RestorationResult
from geometry_correction.line_matching import page_metrics


def _study():
    from framework import combination_study
    return combination_study


def _image():
    yy, xx = np.mgrid[:12, :16]
    return np.stack((.13 + xx * .011, .21 + yy * .013,
                     .17 + (xx + yy) * .007), axis=-1).astype(np.float32)


def _geometry(image):
    return {"H_input_to_output": np.eye(3).tolist(),
            "output_shape": list(image.shape), "status": "identity"}


class _Module:
    def __init__(self, operation, name):
        self.operation = operation
        self.name = name
        self.inputs = []

    def run(self, image):
        self.inputs.append(image.copy())
        output = self.operation(image)
        return RestorationResult(output, self.name, "fake", 0,
                                 {"fake_module": self.name})


def _box(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def _overlay(image):
    return Image.new("RGB", (image.shape[1], image.shape[0]), "white")


def test_noncommuting_orders_receive_actual_float_rgb_and_do_not_mutate_source():
    study = _study()
    image = _image()
    original = image.copy()
    shadow = _Module(lambda pixels: pixels * .5, "shadow")
    deblur = _Module(lambda pixels: pixels + .1, "deblur")

    nodes = study.restoration_graph(image, _geometry(image), shadow, deblur)

    assert set(nodes) == {"raw", "g", "gs", "gb", "gsb", "gbs"}
    assert all(node["status"] == "ok" for node in nodes.values())
    np.testing.assert_array_equal(image, original)
    np.testing.assert_array_equal(nodes["raw"]["image"], original)
    g = nodes["g"]["image"]
    np.testing.assert_allclose(g, original, atol=2e-6)
    np.testing.assert_allclose(nodes["gs"]["image"], g * .5, atol=1e-7)
    np.testing.assert_allclose(nodes["gb"]["image"], g + .1, atol=1e-7)
    np.testing.assert_allclose(nodes["gsb"]["image"], g * .5 + .1, atol=1e-7)
    np.testing.assert_allclose(nodes["gbs"]["image"], (g + .1) * .5, atol=1e-7)
    assert not np.array_equal(nodes["gsb"]["image"], nodes["gbs"]["image"])
    assert all(node["image"].shape == image.shape for node in nodes.values())
    assert all(node["image"].dtype == np.float32 for node in nodes.values())
    # The second module sees the first module's unquantized output. The
    # branch calls need not occur in a particular execution order.
    assert any(np.array_equal(value, nodes["gs"]["image"]) for value in deblur.inputs)
    assert any(np.array_equal(value, nodes["gb"]["image"]) for value in shadow.inputs)
    for method in ("gsb", "gbs"):
        stages = nodes[method]["stages"]
        assert [stage["name"] for stage in stages] == list(method)
        assert stages[-2]["output_array_sha256"] == stages[-1]["input_array_sha256"]


def test_a_mutating_module_cannot_overwrite_other_graph_branches_or_the_input():
    study = _study()
    image = _image()
    original = image.copy()

    def in_place_shadow(pixels):
        pixels *= .5
        return pixels

    shadow = _Module(in_place_shadow, "shadow")
    deblur = _Module(lambda pixels: pixels + .1, "deblur")
    nodes = study.restoration_graph(image, _geometry(image), shadow, deblur)

    np.testing.assert_array_equal(image, original)
    np.testing.assert_array_equal(nodes["raw"]["image"], original)
    np.testing.assert_allclose(nodes["g"]["image"], original, atol=2e-6)
    np.testing.assert_allclose(nodes["gb"]["image"], original + .1, atol=2e-6)
    assert nodes["gs"]["status"] == "error" and nodes["gs"]["image"] is None
    assert "mutated" in nodes["gs"]["error"]


@pytest.mark.parametrize("bad_operation", [
    lambda pixels: pixels[:-1],
    lambda pixels: np.full_like(pixels, np.nan),
    lambda pixels: np.full_like(pixels, 1.1),
])
def test_invalid_stage_output_fails_only_its_dependents_without_identity_fallback(bad_operation):
    study = _study()
    image = _image()
    shadow = _Module(bad_operation, "shadow")
    deblur = _Module(lambda pixels: pixels + .1, "deblur")
    nodes = study.restoration_graph(image, _geometry(image), shadow, deblur)

    for method in ("raw", "g", "gb"):
        assert nodes[method]["status"] == "ok"
    for method in ("gs", "gsb", "gbs"):
        assert nodes[method]["status"] == "error"
        assert nodes[method]["image"] is None and nodes[method]["error"]
    assert len(deblur.inputs) == 1  # No B(GS) call after GS has failed.


def test_solver_numerical_failure_is_a_recordable_branch_error():
    study = _study()
    image = _image()

    def numerical_failure(_):
        raise FloatingPointError("nonfinite RL iterate")

    shadow = _Module(lambda pixels: pixels * .5, "shadow")
    deblur = _Module(numerical_failure, "deblur")
    nodes = study.restoration_graph(image, _geometry(image), shadow, deblur)

    assert all(nodes[key]["status"] == "ok" for key in ("raw", "g", "gs"))
    assert all(nodes[key]["status"] == "error" for key in ("gb", "gsb", "gbs"))
    assert "nonfinite RL iterate" in nodes["gb"]["error"]
    assert len(shadow.inputs) == 1  # No S(GB) call on a failed parent.


def test_failed_geometry_keeps_raw_and_does_not_run_enhancements():
    study = _study()
    image = _image()
    geometry = _geometry(image)
    geometry["H_input_to_output"] = np.zeros((3, 3)).tolist()
    shadow = _Module(lambda pixels: pixels * .5, "shadow")
    deblur = _Module(lambda pixels: pixels + .1, "deblur")
    nodes = study.restoration_graph(image, geometry, shadow, deblur)

    assert nodes["raw"]["status"] == "ok"
    assert all(nodes[key]["status"] == "error" and nodes[key]["image"] is None
               for key in ("g", "gs", "gb", "gsb", "gbs"))
    assert not shadow.inputs and not deblur.inputs


@pytest.mark.parametrize('left_trim', [0, 3])
def test_detection_and_isolation_receive_the_final_enhanced_pixels(monkeypatch, left_trim):
    study = _study()
    final = _image()
    final[:3, :, 0] = .917  # A marker absent from the original photograph.
    before = final.copy()
    guides = [_box(1, 1, 14, 4), _box(1, 7, 14, 10)]
    seen = []

    def propose(image):
        seen.append(("detector", image.copy()))
        return guides, {"detected_line_count": 2, "manual_inputs_used": False}, _overlay(image)

    def isolate(image, proposed):
        seen.append(("isolation", image.copy()))
        np.testing.assert_array_equal(proposed, guides)
        return [image[1:5, 1:15].copy(), image[7:11, 1:15].copy()], {"missing_line_indices": []}, _overlay(image)

    def cleanup(image, proposed, crops, isolation, detector):
        seen.append(("cleanup", image.copy()))
        np.testing.assert_array_equal(proposed, guides)
        np.testing.assert_array_equal(crops[0], image[1:5, 1:15])
        np.testing.assert_array_equal(crops[1], image[7:11, 1:15])
        assert isolation['missing_line_indices'] == []
        assert detector['detected_line_count'] == 2
        return [crop[:, left_trim:].copy() for crop in crops], {'policy': study.CLEANUP_POLICY}, _overlay(image)

    monkeypatch.setattr(study, "propose_guides", propose)
    monkeypatch.setattr(study, "isolate_lines", isolate)
    monkeypatch.setattr(study, "clean_crops", cleanup)
    result = study.extract_final(final)

    assert result["extraction_mode"] == study.ISOLATION_POLICY
    assert len(result["guides"]) == len(result["crops"]) == 2
    np.testing.assert_array_equal(result['crops'][0], final[1:5, 1+left_trim:15])
    np.testing.assert_array_equal(result['crops'][1], final[7:11, 1+left_trim:15])
    assert [kind for kind, _ in seen] == ["detector", "isolation", "cleanup"]
    # A single final RGB quantization is allowed; both consumers must see
    # exactly those pixels, including the enhancement marker.
    expected = np.rint(final * 255).astype(np.uint8)
    for _, pixels in seen:
        consumed = pixels if pixels.dtype == np.uint8 else np.rint(pixels * 255).astype(np.uint8)
        np.testing.assert_array_equal(consumed, expected)
    np.testing.assert_array_equal(seen[0][1], seen[1][1])
    np.testing.assert_array_equal(seen[1][1], seen[2][1])
    np.testing.assert_array_equal(final, before)


@pytest.mark.parametrize("count,expected_mode", [(0, "no_rows"), (1, "single_detection_bbox")])
def test_zero_and_single_detection_never_invent_an_expected_count(monkeypatch, count, expected_mode):
    study = _study()
    final = _image()
    guides = [_box(1, 1, 14, 4)][:count]

    def propose(image):
        return guides, {"detected_line_count": count, "manual_inputs_used": False}, _overlay(image)

    def forbidden_isolation(*_):
        pytest.fail("Zero/single detections must not invent a second guide")

    monkeypatch.setattr(study, "propose_guides", propose)
    monkeypatch.setattr(study, "isolate_lines", forbidden_isolation)
    result = study.extract_final(final)
    assert result["extraction_mode"] == expected_mode
    assert len(result["guides"]) == len(result["crops"]) == count
    assert result['cleanup']['row_count'] == count
    assert not result['cleanup']['active_multirow_review']
    if count == 0:
        assert result["status"] == "no_lines"
    else:
        assert result["crops"][0] is not None


def test_joint_isolation_failure_keeps_every_detected_row_as_final_image_bbox(monkeypatch):
    study = _study()
    final = _image()
    guides = [_box(1, 0, 14, 2), _box(1, 4, 14, 6), _box(1, 8, 14, 10)]

    def propose(image):
        return guides, {"detected_line_count": 3}, _overlay(image)

    def fail_joint(image, proposed):
        raise ValueError("no feasible joint seam")

    monkeypatch.setattr(study, "propose_guides", propose)
    monkeypatch.setattr(study, "isolate_lines", fail_joint)
    result = study.extract_final(final)

    assert result["extraction_mode"] == "isolation_failed_bbox_all_rows"
    assert len(result["guides"]) == len(result["crops"]) == 3
    assert all(crop is not None and crop.size for crop in result["crops"])
    assert "no feasible joint seam" in str(result)


def test_summary_keeps_failed_pages_extra_rows_and_uncapped_page_errors():
    study = _study()
    records = []
    for index, (refs, preds, condition) in enumerate([
            (["a", "bc"], [], "tilt_medium"),
            (["a"], ["a", "extra"], "front")]):
        metric = page_metrics(refs, preds)
        records.append({"method": "g", "group": "real_existing", "page_id": f"p{index}",
                        "sample_id": f"s{index}", "capture_condition": condition,
                        "references": refs, "predictions": preds,
                        "reference_line_count": len(refs), "detected_line_count": len(preds),
                        "usable_crop_count": len(preds), "status": "error" if not preds else "ok",
                        "extraction_mode": "no_rows" if not preds else "frozen_v3_isolation",
                        **metric})

    rows = study.summarize(records)
    all_real = next(row for row in rows if row["subset"] == "real_all11" and row["method"] == "g")
    assert all_real["captures"] == 2
    assert all_real["char_count"] == 5  # Interline space is retained on the failed page.
    assert all_real["char_errors"] == 10  # 4 deletions plus " extra" insertion.
    assert all_real["word_count"] == 3 and all_real["word_errors"] == 3
    assert all_real["cer"] == 2
    assert all_real["failures"] == 1
    assert all_real["detected_lines"] == 2
    assert all_real["reference_lines"] == 3
    medium = next(row for row in rows if row["subset"] == "real_medium3" and row["method"] == "g")
    assert medium["captures"] == 1 and medium["char_count"] == medium["char_errors"] == 4
