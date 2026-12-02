"""Dense coordinate and pinned-prompt checks; no checkpoints or real models."""

import json

import numpy as np
import pytest

from geometry_correction.dense_sampling import render_dense, sample_dense_body
from geometry_correction.transforms import map_points


def grid(height=50, width=60):
    yy, xx = np.indices((height, width), dtype=float)
    return np.stack([xx, yy], axis=-1)


def box(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def guides():
    return np.array([box(8, 6, 50, 12), box(8, 22, 50, 28), box(8, 38, 50, 44)], float)


def ramp(height, width, rgb=False):
    yy, xx = np.indices((height, width))
    values = (.1 + .002 * xx + .001 * yy).astype(np.float32)
    return np.stack([values, values * .8, values * .6], axis=-1) if rgb else values


@pytest.mark.parametrize("rgb", [False, True])
def test_dense_native_identity_is_exact_on_supported_pixel_centers_without_mutation(rgb):
    image, backward, rows = ramp(100, 120, rgb), grid(), guides()
    before_image, before_grid, before_rows = image.copy(), backward.copy(), rows.copy()
    body, local, info, support = sample_dense_body(image, backward, (60, 50), rows)
    x0, y0 = info["roi_xyxy"][:2]
    yy, xx = np.indices(body.shape[:2])
    native_x, native_y = xx + x0, yy + y0
    qx, qy = (native_x + .5) / 2 - .5, (native_y + .5) / 2 - .5
    valid = ((qx >= 0) & (qx <= 59) & (qy >= 0) & (qy <= 49)
             & (native_x >= 0) & (native_x <= 119) & (native_y >= 0) & (native_y <= 99))
    np.testing.assert_array_equal(support == 1, valid)
    np.testing.assert_array_equal(body[valid], image[native_y[valid], native_x[valid]])
    assert (body[~valid] == 1).all()
    np.testing.assert_allclose(local, rows * 2 + .5 - [x0, y0], atol=1e-12)
    assert info["sampling_passes"] == 1 and info["mapping_kind"] == "backward_dense"
    np.testing.assert_array_equal(image, before_image)
    np.testing.assert_array_equal(backward, before_grid)
    np.testing.assert_array_equal(rows, before_rows)
    json.dumps(info, allow_nan=False)


def test_fractional_prepared_coordinates_use_the_native_half_pixel_lift():
    backward = grid() + [.25, -.125]
    image = ramp(150, 120)  # Unequal x/y source-to-prepared ratios.
    body, _, info, support = sample_dense_body(image, backward, (60, 50), guides(), density_mode="samegrid")
    x0, y0 = info["roi_xyxy"][:2]
    yy, xx = np.indices(body.shape)
    nx = (xx + x0 + .25 + .5) * 2 - .5
    ny = (yy + y0 - .125 + .5) * 3 - .5
    interior = (support == 1) & (nx > 8) & (nx < 111) & (ny > 8) & (ny < 141)
    assert interior.sum() > 100
    np.testing.assert_allclose(body[interior], (.1 + .002 * nx + .001 * ny)[interior], atol=2e-6, rtol=0)


def test_known_projective_field_round_trips_at_sample_centers_and_renders_the_ramp():
    transform = np.array([[.95, .03, 2], [.01, 1.02, 1], [.0004, .0002, 1]])
    output_points = grid(48, 58)
    backward = map_points(output_points.reshape(-1, 2), np.linalg.inv(transform)).reshape(48, 58, 2)
    rows = np.array([box(8, 8, 48, 18), box(8, 26, 48, 38)], float)
    image = ramp(100, 120)
    body, _, info, support = sample_dense_body(image, backward, (60, 50), rows, density_mode="samegrid")
    yy, xx = np.indices(body.shape)
    output = map_points(np.column_stack([xx.ravel(), yy.ravel()]), info["tile_to_output_prepared"])
    prepared = map_points(output, np.linalg.inv(transform))
    native = (prepared + .5) * 2 - .5
    interior = ((support.ravel() == 1) & (native[:, 0] > 8) & (native[:, 0] < 111)
                & (native[:, 1] > 8) & (native[:, 1] < 91))
    assert interior.sum() > 100
    np.testing.assert_allclose(map_points(prepared[interior], transform), output[interior], atol=1e-10)
    expected = .1 + .002 * native[:, 0] + .001 * native[:, 1]
    np.testing.assert_allclose(body.ravel()[interior], expected[interior], atol=2e-6, rtol=0)


@pytest.mark.parametrize("rgb", [False, True])
def test_full_proposal_renderer_and_samegrid_body_use_identical_rgb_sampling(rgb):
    image, backward = ramp(50, 60, rgb), grid() + [.35, .2]
    prepared, prepared_support, _ = render_dense(image, backward)
    body, _, info, support = sample_dense_body(image, backward, (60, 50), guides(), density_mode="samegrid")
    x0, y0 = info["roi_xyxy"][:2]
    np.testing.assert_array_equal(prepared, body[-y0:50 - y0, -x0:60 - x0])
    np.testing.assert_array_equal(prepared_support, support[-y0:50 - y0, -x0:60 - x0])


def test_partial_invalid_and_out_of_source_pixels_are_white_without_discarding_guides():
    backward = grid()
    backward[10:15, 12:18] = np.nan
    backward[:, 28:36, 0] += 500
    rows = np.array([box(6, 5, 12, 10), box(29, 22, 34, 28)], float)
    body, local, info, support = sample_dense_body(ramp(100, 120), backward, (60, 50), rows)
    assert len(local) == len(info["guide_support"]) == len(rows)
    assert info["invalid_nonfinite_field_samples"] > 0
    assert info["invalid_native_source_samples"] > 0
    assert info["guide_support"][0]["supported_pixels"] > 0
    assert info["guide_support"][1]["supported_pixels"] == 0
    assert info["unsupported_guide_indices"] == [1]
    assert (body[support == 0] == 1).all()
    json.dumps(info, allow_nan=False)


@pytest.mark.parametrize("kind", ["reflection", "constant"])
def test_finite_folds_and_zero_jacobians_are_sampled_and_flagged_without_cleanup(kind):
    backward = grid()
    if kind == "reflection":
        backward[..., 0] = 59 - backward[..., 0]
    else:
        backward[:] = [20, 20]
    image = ramp(50, 60)
    restored, support, info = render_dense(image, backward)
    np.testing.assert_array_equal(support, 1)
    expected = image[:, ::-1] if kind == "reflection" else np.full_like(image, image[20, 20])
    np.testing.assert_array_equal(restored, expected)
    assert info["jacobian_nonpositive_fraction"] == 1
    assert info["jacobian_negative_fraction"] == (1 if kind == "reflection" else 0)


@pytest.mark.parametrize("bad", [np.full((5, 6, 2), np.nan), np.zeros((5, 6, 3)), np.zeros((5, 6, 2), np.uint8)])
def test_dense_renderer_rejects_malformed_or_wholly_nonfinite_fields(bad):
    with pytest.raises(ValueError):
        render_dense(ramp(50, 60), bad)


def test_dense_output_limits_are_checked_before_interpolation_allocations(monkeypatch):
    from geometry_correction import dense_sampling

    def forbidden(*args, **kwargs):
        raise AssertionError("Oversized output reached source interpolation")
    monkeypatch.setattr(dense_sampling.ndi, "spline_filter", forbidden)
    with pytest.raises(ValueError, match="limits"):
        sample_dense_body(ramp(50, 60), grid(), (60, 50), [box(0, 0, 10000, 10000)])


@pytest.mark.parametrize("probability,expected", [(0., 0), (100 / 255, 100), (1., 255)])
def test_pinned_mbd_preprocessing_uses_rgb_and_preserves_exact_threshold_100(probability, expected):
    import torch
    from geometry_correction.docres_geometry import infer_mask

    class ConstantMask:
        def __call__(self, tensor):
            self.input = tensor.clone()
            return torch.full((1, 1, 448, 448), probability, dtype=torch.float32)
    bgr = np.full((30, 40, 3), [10, 60, 200], np.uint8)
    before = bgr.copy()
    model = ConstantMask()
    mask = infer_mask(bgr, model)
    assert mask.dtype == np.uint8 and mask.shape == (30, 40)
    np.testing.assert_array_equal(mask, expected)
    np.testing.assert_allclose(model.input[0, :, 200, 200].numpy(), np.array([200, 60, 10]) / 255, atol=1e-7)
    np.testing.assert_array_equal(bgr, before)


def test_zero_docres_residual_keeps_official_256_and_width_height_conventions():
    import torch
    from geometry_correction.docres_geometry import predict_grid

    class ZeroResidual:
        def __call__(self, tensor):
            self.input = tensor.clone()
            return torch.zeros((1, 3, 256, 256), dtype=torch.float32)
    bgr = np.full((30, 40, 3), [10, 60, 200], np.uint8)
    mask = np.full((30, 40), 255, np.uint8)
    mask[:, :10] = 0
    before, before_mask = bgr.copy(), mask.copy()
    model = ZeroResidual()
    backward, prompt = predict_grid(bgr, mask, model)
    assert prompt.dtype == np.float64 and backward.dtype == np.float32
    assert prompt[0, 255, 0] == 255 / 256
    np.testing.assert_allclose(model.input[0, :3, 200, 200].numpy(), np.array([10, 60, 200]) / 255, atol=1e-7)
    np.testing.assert_array_equal(model.input[0, :3, 0, 0].numpy(), 0)
    np.testing.assert_allclose(backward[15, 20], [20.5 - 40 / 512, 15.5 - 30 / 512], atol=1e-5)
    assert not np.allclose(backward, grid(30, 40))
    np.testing.assert_array_equal(bgr, before)
    np.testing.assert_array_equal(mask, before_mask)


def test_analytic_control_field_contains_inverse_pixel_xy_without_normalization():
    from geometry_correction.docres_study import inverse_field

    transform = np.array([[.95, .03, 2], [.01, 1.02, 1], [.0004, .0002, 1]])
    field = inverse_field(transform, (19, 25, 3))
    output = grid(19, 25)
    expected = map_points(output.reshape(-1, 2), np.linalg.inv(transform))
    assert field.shape == (19, 25, 2) and field.dtype == np.float32
    np.testing.assert_allclose(field.reshape(-1, 2), expected, rtol=0, atol=2e-6)


def test_prepare_retains_failed_ml_references_and_all_three_controls_without_real_models(tmp_path, monkeypatch):
    from PIL import Image
    from framework.io import write_image, write_json
    from geometry_correction import docres_study as study
    from geometry_correction.line_matching import page_metrics

    image = ramp(50, 60, rgb=True)
    write_image(tmp_path / "prepared.png", image)
    write_image(tmp_path / "source.png", image)
    geometries = {name: {"H_input_to_output": np.eye(3).tolist(), "output_shape": [50, 60, 3], "status": "identity"}
                  for name in ("raw", "v1", "v2")}
    references = ["alpha", "beta"]
    write_json(tmp_path / "manifest.json", {"records": [{
        "sample_id": "sample", "page_id": "page", "capture_condition": "clear",
        "input": "prepared.png", "prepared_sha256": study.sha256(tmp_path / "prepared.png"),
        "source_input": "source.png", "source_sha256": study.sha256(tmp_path / "source.png"),
        "prepared_size": [60, 50], "geometry": geometries, "lines": references}]})
    calls = {"constructor": 0, "forward": 0, "proposal": 0}

    class FailingDocRes:
        def __init__(self, *args, **kwargs):
            calls["constructor"] += 1
            self.metadata = {"num_threads": 4}
        def run_with_artifacts(self, full_image):
            assert full_image.shape == (50, 60, 3)
            calls["forward"] += 1
            raise RuntimeError("Synthetic learned-grid failure")

    def no_rows(full_image):
        assert full_image.shape == (50, 60, 3)
        calls["proposal"] += 1
        return [], {"status": "no_rows", "detected_line_count": 0}, Image.new("RGB", (60, 50))

    def forbidden(*args, **kwargs):
        raise AssertionError("Preparation must not load OCR")

    monkeypatch.setattr(study, "DocResGeometry", FailingDocRes)
    monkeypatch.setattr(study, "propose_guides", no_rows)
    monkeypatch.setattr(study, "FixedTrOCR", forbidden)
    records = study.prepare(tmp_path, tmp_path / "unused-source", tmp_path / "unused-main", tmp_path / "unused-mbd")

    assert calls == {"constructor": 1, "forward": 1, "proposal": 3}
    assert [r["geometry"] for r in records] == ["raw", "v1", "v2", "docres"]
    assert [r["status"] for r in records] == ["no_lines", "no_lines", "no_lines", "error"]
    for record in records:
        assert record["reference"] == references and record["reference_line_count"] == 2
        assert record["crop_paths"] == record["crop_keys"] == record["guides_page_xy"] == []
        assert record["detected_line_count"] == 0
        assert record["expected_count_used"] is record["manual_guides_used_for_detection"] is False
    assert records[-1]["error"] == "Synthetic learned-grid failure"
    failed_metric = page_metrics(records[-1]["reference"], [])
    assert failed_metric["char_errors"] == failed_metric["char_count"] == 10
    assert failed_metric["word_errors"] == failed_metric["word_count"] == 2
