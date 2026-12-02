"""Independent full-frame ink must prevent an interior shadow boundary crop."""
import numpy as np
import pytest

from geometry_correction.regions import text_boundary_witnesses, text_boundary_conflict


def scene(background=.9, rows=(60, 115)):
    image = np.full((240, 280), background, np.float32)
    for y in rows:
        for x in range(40, 216, 15):
            image[y:y+12, x:x+3] = background-.25
            image[y+9:y+12, x:x+9] = background-.25
    return image


@pytest.mark.parametrize('background', [.9, .35])
def test_interior_boundary_crossing_two_text_rows_is_vetoed_even_on_dark_paper(background):
    image = scene(background)
    witnesses = text_boundary_witnesses(image)
    evidence = text_boundary_conflict([[74, 20], [250, 20], [250, 220], [74, 220]], witnesses)
    assert evidence['conflict']
    assert evidence['crossed_text_chain_count'] >= 2
    assert evidence['manual_inputs_used'] is False


def test_outer_quad_containing_full_rows_is_not_vetoed():
    evidence = text_boundary_conflict([[20, 20], [250, 20], [250, 220], [20, 220]],
                                      text_boundary_witnesses(scene()))
    assert not evidence['conflict']
    assert evidence['crossed_text_chain_count'] == 0


def test_unrelated_external_marks_cannot_veto_an_intact_page():
    image = scene()
    image[25:35, 5:12] = .1
    image[175:187, 260:267] = .1
    evidence = text_boundary_conflict([[20, 20], [250, 20], [250, 220], [20, 220]],
                                      text_boundary_witnesses(image))
    assert not evidence['conflict']


def test_one_crossed_row_abstains_from_the_independent_multiline_guard():
    evidence = text_boundary_conflict([[74, 20], [250, 20], [250, 220], [74, 220]],
                                      text_boundary_witnesses(scene(rows=(60,))))
    assert not evidence['conflict']


def test_long_ruling_and_filled_holes_are_not_text_crossing_evidence():
    image = np.full((240, 280), .9, np.float32)
    image[59:61, 10:270] = .1
    image[114:116, 10:270] = .1
    yy, xx = np.indices(image.shape)
    for y in (60, 115, 170):
        image[(xx-74)**2 + (yy-y)**2 <= 7**2] = .1
    evidence = text_boundary_conflict([[74, 20], [250, 20], [250, 220], [74, 220]],
                                      text_boundary_witnesses(image))
    assert not evidence['conflict']
