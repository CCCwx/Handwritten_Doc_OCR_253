"""Generic page evidence and body-ink safety checks for region proposals."""

import numpy as np
import pytest
from skimage.transform import ProjectiveTransform

from geometry_correction import GeometryConfig, GeometryModule, map_points
from geometry_correction.regions import region_candidates
from geometry_correction.study import mapped_line_crops
from geometry_correction.transforms import image_corners, valid_mask, warp_image


def page_scene(corners, faint=False):
    page = np.full((300, 220), .72 if faint else .92, np.float32)
    if faint:
        page[38:280:26, 10:210] = .60
    lines = []
    for y in (58, 112, 166, 220):
        for x in range(28, 190, 18):
            page[y:y + 10, x:x + 3] = .12
            page[y + 7:y + 10, x:x + 10] = .12
        lines.append([[24, y - 4], [197, y - 4], [197, y + 14], [24, y + 14]])
    project = ProjectiveTransform()
    assert project.estimate(image_corners(page.shape), corners)
    background = np.full((420, 460), .69 if faint else .18, np.float32)
    if faint:
        background[18:22] = .25
        background[:, 13:18] = .30
        background[:, 441:446] = .80
    projected = warp_image(page, project.params, background.shape)
    support = valid_mask(page.shape, project.params, background.shape) > 0
    background[support] = projected[support]
    return background, [map_points(line, project.params) for line in lines]


def assert_safe_output(image, truth, lines):
    original = image.copy()
    result = GeometryModule(GeometryConfig(output_long_side=420)).run(image)
    np.testing.assert_array_equal(image, original)
    assert result.diagnostics["status"] in {"rectified", "skipped"}
    if result.diagnostics["status"] == "rectified":
        detected = np.asarray(result.diagnostics["corners_input_xy"])
        assert np.max(np.linalg.norm(detected - truth, axis=1)) < 9, result.diagnostics
    else:
        np.testing.assert_array_equal(result.image, image)
        np.testing.assert_array_equal(result.diagnostics["H_input_to_output"], np.eye(3))
    crops, missing = mapped_line_crops(result.image, lines, result.diagnostics["H_input_to_output"])
    assert missing == [], result.diagnostics
    assert all(np.count_nonzero(crop < .3) >= 20 for crop in crops)
    return result


def test_strong_converging_page_has_outer_region_proposal_and_preserves_lines():
    truth = np.array([[200., 50.], [260., 50.], [420., 370.], [40., 370.]])
    image, lines = page_scene(truth)
    left, right = truth[3] - truth[0], truth[2] - truth[1]
    convergence = np.degrees(np.arccos(np.dot(left, right) / np.linalg.norm(left) / np.linalg.norm(right)))
    assert convergence > 35
    candidates = list(region_candidates(image))
    assert 1 <= len(candidates) <= 4
    assert min(np.max(np.linalg.norm(c["corners"] - truth, axis=1)) for c in candidates) < 9
    result = assert_safe_output(image, truth, lines)
    assert result.diagnostics["status"] == "rectified", result.diagnostics


def test_faint_ruled_page_with_external_seam_and_clutter_is_correct_or_skipped():
    truth = np.array([[90., 58.], [360., 72.], [394., 374.], [53., 371.]])
    image, lines = page_scene(truth, faint=True)
    assert_safe_output(image, truth, lines)


@pytest.mark.parametrize("rgb", [False, True])
def test_blank_frame_has_no_region_and_remains_identity(rgb):
    image = np.full((180, 160, 3) if rgb else (180, 160), .72, np.float32)
    assert list(region_candidates(image)) == []
    result = GeometryModule().run(image)
    assert result.diagnostics["status"] == "skipped"
    np.testing.assert_array_equal(result.image, image)
    np.testing.assert_array_equal(result.diagnostics["H_input_to_output"], np.eye(3))


def test_clipped_corner_does_not_become_a_complete_page():
    truth = np.array([[-28., 55.], [360., 70.], [395., 370.], [45., 370.]])
    image, lines = page_scene(truth)
    result = GeometryModule(GeometryConfig(output_long_side=420)).run(image)
    assert result.diagnostics["status"] == "skipped", result.diagnostics
    np.testing.assert_array_equal(result.image, image)
    np.testing.assert_array_equal(result.diagnostics["H_input_to_output"], np.eye(3))
    crops, missing = mapped_line_crops(result.image, lines, result.diagnostics["H_input_to_output"])
    assert missing == []
    assert all(np.count_nonzero(crop < .3) >= 20 for crop in crops)


def test_full_detector_does_not_crop_ink_on_a_page_bulge():
    image = np.full((340, 280), .2, np.float32)
    image[50:301, 40:241] = .9
    image[125:190, 25:40] = .9
    image[150:160, 30:35] = .1
    ink = [[[29, 149], [36, 149], [36, 160], [29, 160]]]
    result = GeometryModule(GeometryConfig(output_long_side=340)).run(image)
    assert result.diagnostics["status"] in {"rectified", "skipped"}
    if result.diagnostics["status"] == "skipped":
        np.testing.assert_array_equal(result.image, image)
        np.testing.assert_array_equal(result.diagnostics["H_input_to_output"], np.eye(3))
    crops, missing = mapped_line_crops(result.image, ink, result.diagnostics["H_input_to_output"])
    assert missing == [], result.diagnostics
    assert np.count_nonzero(crops[0] < .3) >= 20


@pytest.mark.parametrize("bulge_height", [35, 45, 55])
def test_short_page_bulge_cannot_be_cut_off_with_its_ink(bulge_height):
    image = np.full((340, 280), .2, np.float32)
    image[50:301, 40:241] = .9
    top = 158 - bulge_height // 2
    image[top:top + bulge_height, 25:40] = .9
    image[153:163, 30:35] = .1
    original = image.copy()
    ink = [[[29, 152], [36, 152], [36, 164], [29, 164]]]

    result = GeometryModule(GeometryConfig(output_long_side=340)).run(image)
    np.testing.assert_array_equal(image, original)
    assert result.diagnostics["status"] in {"rectified", "skipped"}
    if result.diagnostics["status"] == "skipped":
        np.testing.assert_array_equal(result.image, original)
        np.testing.assert_array_equal(result.diagnostics["H_input_to_output"], np.eye(3))
    crops, missing = mapped_line_crops(result.image, ink, result.diagnostics["H_input_to_output"])
    assert missing == [], result.diagnostics
    assert np.count_nonzero(crops[0] < .3) >= 20
