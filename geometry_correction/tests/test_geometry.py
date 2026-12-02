import json
from dataclasses import replace

import numpy as np
import pytest
from skimage.transform import ProjectiveTransform

from framework import Pipeline
from geometry_correction import GeometryConfig, GeometryModule, map_points
from geometry_correction.transforms import canvas_transform, image_corners, order_corners, warp_image


def fixture_page(rgb=False):
    page = np.full((300, 220), .95, np.float32)
    for y in range(35, 270, 30):
        for x in range(25, 190, 18):
            page[y:y + 12, x:x + 3] = .1
            page[y + 9:y + 12, x:x + 10] = .1
    return np.stack([page, page * .98, page * .94], -1) if rgb else page


def scene(rgb=False):
    page = fixture_page(rgb)
    corners = np.array([[90., 35.], [360., 75.], [400., 355.], [50., 330.]])
    forward = ProjectiveTransform()
    assert forward.estimate(image_corners(page.shape), corners)
    return warp_image(page, forward.params, (400, 460), fill=.18), corners


def test_unordered_corners_and_annotation_round_trip():
    corners = np.array([[40., 30.], [240., 50.], [250., 310.], [20., 300.]])
    for permutation in ([2, 0, 3, 1], [3, 2, 1, 0]):
        np.testing.assert_allclose(order_corners(corners[permutation]), corners)
    matrix, inverse, shape = canvas_transform(corners, 300, 220 / 300)
    np.testing.assert_allclose(map_points(corners, matrix), image_corners(shape), atol=1e-6)
    points = np.array([[60., 60.], [130., 200.]])
    np.testing.assert_allclose(map_points(map_points(points, matrix), inverse), points, atol=1e-6)


@pytest.mark.parametrize("corners", [[[0, 0], [0, 0], [2, 2], [3, 3]],
                                     [[0, 0], [2, 0], [0, 2], [.2, .2]],
                                     [[0, 0], [np.nan, 0], [0, 2], [2, 2]]])
def test_invalid_corner_geometry_rejected(corners):
    with pytest.raises(ValueError):
        order_corners(corners)


@pytest.mark.parametrize("rgb", [False, True])
@pytest.mark.parametrize("method", ["contour", "confidence_guided"])
def test_detect_and_rectify_known_perspective(rgb, method):
    image, truth = scene(rgb)
    original = image.copy()
    config = GeometryConfig(method=method, output_long_side=300, aspect_ratio=220 / 300)
    result, artifacts = GeometryModule(config).run_with_artifacts(image)
    assert result.diagnostics["status"] == "rectified", result.diagnostics
    assert result.image.shape == ((300, 220, 3) if rgb else (300, 220))
    assert result.image.dtype == np.float32
    detected = np.array(result.diagnostics["corners_input_xy"])
    assert np.linalg.norm(detected - truth, axis=1).mean() < 5
    np.testing.assert_array_equal(image, original)
    assert artifacts["valid_mask"].mean() > .99
    assert artifacts["overlay"].shape == (400, 460, 3)
    json.dumps(result.diagnostics, allow_nan=False)
    if rgb:
        assert result.image[15, 15, 0] > result.image[15, 15, 1] > result.image[15, 15, 2]


def test_no_boundary_is_explicit_identity_and_strict_failure():
    image = np.ones((90, 70), np.float32)
    result = GeometryModule().run(image)
    np.testing.assert_array_equal(result.image, image)
    assert result.image is not image
    assert result.diagnostics["status"] == "skipped"
    assert result.diagnostics["reason"] == "no_quad"
    np.testing.assert_array_equal(result.diagnostics["H_input_to_output"], np.eye(3))
    with pytest.raises(ValueError, match="Page detection failed"):
        GeometryModule(GeometryConfig(on_failure="raise")).run(image)


def test_high_confidence_threshold_skips_instead_of_bad_crop():
    image, _ = scene()
    result = GeometryModule(GeometryConfig(confidence_threshold=1, fallback=False)).run(image)
    assert result.diagnostics["status"] == "skipped"
    assert result.diagnostics["reason"] == "low_confidence"


def test_pipeline_supports_changed_shape_and_identity():
    image, _ = scene()
    config = GeometryConfig(output_long_side=300, aspect_ratio=220 / 300)
    output, steps = Pipeline([GeometryModule(config), GeometryModule(GeometryConfig(method="none"))]).run(image)
    assert output.shape == (300, 220)
    assert [r.diagnostics["status"] for r in steps] == ["rectified", "identity"]


def test_downscaled_detection_returns_original_input_coordinates():
    image, truth = scene()
    large = np.repeat(np.repeat(image, 3, axis=0), 3, axis=1)
    result = GeometryModule(GeometryConfig(detection_max_side=300, output_long_side=300)).run(large)
    assert result.diagnostics["status"] == "rectified"
    detected = np.asarray(result.diagnostics["corners_input_xy"])
    assert np.linalg.norm(detected - truth * 3, axis=1).mean() / np.hypot(*large.shape) < .012


@pytest.mark.parametrize("kwargs", [{"aspect_ratio": 0}, {"confidence_threshold": np.nan},
                                     {"min_area_fraction": 0}, {"output_long_side": True},
                                     {"detection_max_side": 20}, {"fallback": "yes"}, {"method": "docres"}])
def test_invalid_configs(kwargs):
    with pytest.raises(ValueError):
        GeometryConfig(**kwargs)


@pytest.mark.parametrize("image", [np.zeros((10, 10), np.uint8), np.full((10, 10), np.nan),
                                    np.zeros((10, 10, 4), np.float32)])
def test_invalid_images(image):
    with pytest.raises(ValueError):
        GeometryModule().run(image)


@pytest.mark.parametrize("interior", ["ruled_line", "illumination_step"])
def test_ruled_line_cannot_replace_outer_page_boundary(monkeypatch, interior):
    from geometry_correction import detection
    monkeypatch.setattr(detection, "region_candidates", lambda *_: iter(()))
    image = np.full((340, 280), .2, np.float32)
    image[50:301, 40:241] = .9
    if interior == "ruled_line":
        image[140:143, 40:241] = .2
    else:
        image[50:141, 40:241] = .5
    false_corners = np.array([[40., 141.], [240., 141.], [240., 300.], [40., 300.]])
    monkeypatch.setattr(detection, "contour_candidates", lambda *_: iter([false_corners]))
    config = GeometryConfig(fallback=False)
    result = GeometryModule(config).run(image)
    assert result.diagnostics["status"] == "skipped"
    assert result.diagnostics["reason"] == "ambiguous_boundary"
    np.testing.assert_array_equal(result.image, image)
    # Keep the traditional baseline unchanged for an honest method comparison.
    baseline = GeometryModule(replace(config, method="contour")).run(image)
    assert baseline.diagnostics["status"] == "rectified"


def test_background_seam_cannot_complete_missing_page_corners(monkeypatch):
    from geometry_correction import detection
    monkeypatch.setattr(detection, "region_candidates", lambda *_: iter(()))
    from skimage.draw import polygon
    image = np.full((340, 280), .2, np.float32)
    image[40:, :] = .55
    page = np.array([[60., 90.], [220., 85.], [250., 300.], [35., 300.]])
    rr, cc = polygon(page[:, 1], page[:, 0], image.shape)
    image[rr, cc] = .9
    false_corners = np.array([[66., 40.], [214., 40.], [250., 300.], [35., 300.]])
    monkeypatch.setattr(detection, "contour_candidates", lambda *_: iter([false_corners]))
    result = GeometryModule(GeometryConfig(fallback=False)).run(image)
    assert result.diagnostics["status"] == "skipped"
    assert result.diagnostics["reason"] == "ambiguous_boundary"
    assert result.diagnostics["supported_corners"] < 3
    np.testing.assert_array_equal(result.image, image)


def test_textured_exterior_cannot_be_used_as_page_interior(monkeypatch):
    from geometry_correction import detection
    monkeypatch.setattr(detection, "region_candidates", lambda *_: iter(()))
    columns = .5 + .25 * np.sin(np.arange(280) * .6)
    image = np.tile(columns, (340, 1)).astype(np.float32)
    image[50:301, 40:241] = .9
    false_corners = np.array([[40., 20.], [240., 20.], [240., 300.], [40., 300.]])
    monkeypatch.setattr(detection, "contour_candidates", lambda *_: iter([false_corners]))
    result = GeometryModule(GeometryConfig(fallback=False)).run(image)
    assert result.diagnostics["status"] == "skipped"
    assert result.diagnostics["reason"] == "ambiguous_boundary"
    assert max(result.diagnostics["interior_texture"]) > .025
    np.testing.assert_array_equal(result.image, image)


def test_partly_supported_side_cannot_crop_page_bulge_and_ink(monkeypatch):
    from geometry_correction import detection
    monkeypatch.setattr(detection, "region_candidates", lambda *_: iter(()))
    image = np.full((340, 280), .2, np.float32)
    image[50:301, 40:241] = .9
    image[125:190, 25:40] = .9
    image[150:160, 30:35] = .1
    false_corners = np.array([[40., 50.], [240., 50.], [240., 300.], [40., 300.]])
    monkeypatch.setattr(detection, "contour_candidates", lambda *_: iter([false_corners]))
    config = GeometryConfig(fallback=False)
    result = GeometryModule(config).run(image)
    assert result.diagnostics["status"] == "skipped"
    assert result.diagnostics["reason"] == "ambiguous_boundary"
    # Strong median contrast and Canny support cannot excuse a missing side section.
    assert min(result.diagnostics["edge_support"]) >= config.min_edge_support
    assert min(result.diagnostics["boundary_contrast"]) >= .06
    assert min(result.diagnostics["boundary_transition_support"]) < .75
    np.testing.assert_array_equal(result.image, image)
    baseline = GeometryModule(replace(config, method="contour")).run(image)
    assert baseline.diagnostics["status"] == "rectified"
