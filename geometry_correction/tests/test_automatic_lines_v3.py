"""Whole-row background review must abstain when paper evidence is weak."""
from copy import deepcopy

import numpy as np
from PIL import Image
import pytest

from geometry_correction import automatic_lines_v3 as detector


def _fixture(*, confident=True, short=False, faint=False, edge=False):
    image = np.full((640, 600), .52, np.float32)
    image[100:560, 80:560] = .95
    centers = [75, 150, 230, 310, 390, 470, 585]
    if edge:
        centers[1], centers[-2] = 104, 556
    rows = []
    quads = []
    for i, y in enumerate(centers):
        x0, x1 = (120, 190) if short and i == 5 else (120, 500)
        tone = .88 if faint and i in (1, 5) else .18
        for x in range(x0, x1, 22):
            image[y-6:y+7, x:x+2] = tone
            image[y-6:y+7, x+6:x+8] = tone
            image[y+5:y+7, x:x+8] = tone
        quad = [[x0, y-9], [x1, y-9], [x1, y+9], [x0, y+9]]
        quads.append(quad)
        rows.append({'analysis_line_center_y': y,
                     'glyph_chain_support': [{'x0': x0, 'x1': x1, 'kept': True}],
                     'source_quad': quad})
    paper = {'corners_xy': [[80, 100], [559, 100], [559, 559], [80, 559]],
             'supported_sides': 4, 'region_fit': .98, 'border_contact': False}
    details = {'policy': 'test_candidate_proposer', 'rows': rows, 'rejected_rows': [],
               'analysis_shape': [640, 600], 'image_shape': [640, 600], 'contrast_threshold': .04,
               'typical_component_height': 14, 'analysis_angle_degrees': 0.,
               'status': 'ok', 'detected_line_count': len(rows),
               'page_support': {'status': 'paper_supported' if confident else 'full_frame_fallback',
                                'selected': paper, 'candidates': [paper, deepcopy(paper)]}}
    details['page_support']['candidates'][1]['corners_xy'][0][0] += 2
    return image, quads, details


def _run(monkeypatch, image, quads, details):
    frozen_image = image.copy()
    frozen_details = deepcopy(details)
    monkeypatch.setattr(detector.automatic_lines_v2, 'propose_guides',
                        lambda incoming: (quads, details, Image.new('RGB', (600, 640))))
    result = detector.propose_guides(image)
    np.testing.assert_array_equal(image, frozen_image)
    assert details == frozen_details
    return result


def test_confident_paper_removes_only_outer_candidates_and_preserves_guides(monkeypatch):
    image, quads, details = _fixture()
    kept, audit, overlay = _run(monkeypatch, image, quads, details)
    assert kept == quads[1:-1]
    assert audit['final_row_candidate_indices'] == [1, 2, 3, 4, 5]
    assert audit['original_candidate_rows'] == details['rows']
    assert [r['candidate_index'] for r in audit['candidate_review'] if not r['accepted']] == [0, 6]
    assert all(r['reason'] == 'foreground_outside_confident_paper_interior'
               for r in audit['candidate_review'] if not r['accepted'])
    assert overlay.size == (600, 640)


@pytest.mark.parametrize('edge,short,faint', [(True, False, False), (False, True, True)])
def test_real_boundary_intersecting_and_faint_short_rows_survive(monkeypatch, edge, short, faint):
    image, quads, details = _fixture(edge=edge, short=short, faint=faint)
    kept, audit, _ = _run(monkeypatch, image, quads, details)
    assert quads[1] in kept and quads[5] in kept
    assert audit['candidate_review'][1]['accepted']
    assert audit['candidate_review'][5]['accepted']


def test_wrong_paper_polygon_cannot_drop_several_real_rows(monkeypatch):
    image, quads, details = _fixture()
    bad = deepcopy(details['page_support']['selected'])
    bad['corners_xy'] = [[80, 350], [559, 350], [559, 559], [80, 559]]
    details['page_support']['selected'] = bad
    kept, audit, _ = _run(monkeypatch, image, quads, details)
    assert kept == quads
    assert audit['background_row_review']['confident_row_agreement'] is False


def test_sparse_rows_abstain_even_with_confident_paper(monkeypatch):
    image, quads, details = _fixture()
    indices = [0, 1, 2]
    quads = [quads[i] for i in indices]
    details['rows'] = [details['rows'][i] for i in indices]
    kept, audit, _ = _run(monkeypatch, image, quads, details)
    assert kept == quads
    assert audit['background_row_review']['supported_row_count'] == 2


def _texture_backing(image, y):
    # Varied bright backing survives background closing, unlike dark ink on paper.
    image[y-20:y+21, 120:300] = .55
    image[y-20:y+21, 300:500] = .85
    for x in range(120, 500, 22):
        image[y-6:y+7, x:x+2] = .1
        image[y+5:y+7, x:x+8] = .1


def test_fallback_requires_outside_all_papers_and_strong_texture_outlier(monkeypatch):
    image, quads, details = _fixture(confident=False)
    # One outside candidate and five supported rows meet the conservative agreement.
    quads, details['rows'] = quads[:-1], details['rows'][:-1]
    _texture_backing(image, 75)
    kept, audit, _ = _run(monkeypatch, image, quads, details)
    assert kept == quads[1:]
    assert audit['candidate_review'][0]['texture_outlier']
    assert audit['candidate_review'][0]['reason'] == 'outside_all_plausible_papers_and_texture_outlier'


@pytest.mark.parametrize('change', ['one_paper', 'uniform_background', 'paper_contains_candidate'])
def test_fallback_abstains_if_either_independent_evidence_is_missing(monkeypatch, change):
    image, quads, details = _fixture(confident=False)
    quads, details['rows'] = quads[:-1], details['rows'][:-1]
    if change != 'uniform_background':
        _texture_backing(image, 75)
    if change == 'one_paper':
        details['page_support']['candidates'] = details['page_support']['candidates'][:1]
    if change == 'paper_contains_candidate':
        details['page_support']['candidates'][1]['corners_xy'][0][1] = 40
        details['page_support']['candidates'][1]['corners_xy'][1][1] = 40
    kept, _, _ = _run(monkeypatch, image, quads, details)
    assert kept == quads


def test_empty_foreground_does_not_count_as_evidence_for_rejection(monkeypatch):
    image, quads, details = _fixture()
    image[60:90] = .52
    kept, audit, _ = _run(monkeypatch, image, quads, details)
    assert quads[0] in kept
    assert audit['candidate_review'][0]['band_foreground_pixels'] == 0


@pytest.mark.parametrize('bad', [np.ones((20, 30, 4)), np.full((20, 30), np.nan),
                                 np.full((20, 30), 255., np.float32)])
def test_original_input_validation_is_retained(bad):
    with pytest.raises(ValueError):
        detector.propose_guides(bad)


def test_actual_blank_and_single_row_keep_status_and_no_ocr_inputs():
    image = np.full((200, 300), .95, np.float32)
    kept, audit, _ = detector.propose_guides(image)
    assert kept == [] and audit['status'] == 'no_rows'
    assert audit['candidate_review'] == [] and audit['final_row_candidate_indices'] == []
    for x in range(30, 240, 20):
        image[85:101, x:x+2] = .2
        image[85:101, x+7:x+9] = .2
        image[99:101, x:x+9] = .2
    old, _, _ = detector.automatic_lines_v2.propose_guides(image)
    kept, audit, _ = detector.propose_guides(image)
    assert kept == old and len(kept) == 1 and audit['status'] == 'single_row'
    assert audit['background_row_review']['manual_inputs_used'] is False


def test_raster_protected_ink_is_kept_during_whole_row_review(monkeypatch):
    from geometry_correction.paper_domain import _rle
    image,quads,details=_fixture()
    mask=np.zeros(image.shape,bool);mask[100:560,80:560]=True
    protection=np.zeros(image.shape,bool);protection[60:91]=image[60:91]<.3
    details['page_support']['selected']={'support_kind':'raster_domain',
        'raster_mask_rle':_rle(mask),'crossing_text_protection_rle':_rle(protection)}
    kept,audit,_=_run(monkeypatch,image,quads,details)
    assert quads[0] in kept and quads[-1] not in kept
    assert audit['candidate_review'][0]['paper_interior_foreground_fraction']==1.
    assert audit['background_row_review']['policy']=='raster_paper_core_or_independently_protected_text_v1'


def _mixed_raster_fixture():
    from geometry_correction.paper_domain import _rle
    image, quads, details = _fixture()
    _texture_backing(image, 75)
    mask = np.zeros(image.shape, bool)
    mask[100:560, 80:560] = True
    mask[50:95, 400:560] = True  # Only a minority of this edge row is on paper.
    coverage = {'passed': True, 'chain_reviews': [
        {'bbox_xyxy': [120, y-6, 500, y+7], 'evidence': 'compact_median_residual'}
        for y in (150, 230, 310, 390, 470)]}
    details['page_support']['selected'] = {
        'support_kind': 'raster_domain', 'raster_mask_rle': _rle(mask),
        'crossing_text_protection_rle': _rle(np.zeros_like(mask)),
        'full_text_coverage': coverage}
    return image, quads, details


def test_mixed_raster_edge_texture_without_independent_text_is_rejected(monkeypatch):
    image, quads, details = _mixed_raster_fixture()
    kept, audit, _ = _run(monkeypatch, image, quads, details)
    row = audit['candidate_review'][0]
    assert .1 < row['paper_interior_foreground_fraction'] < .5
    assert row['texture_outlier']
    assert quads[0] not in kept and kept == quads[1:-1]
    assert row['reason'] == 'mixed_paper_boundary_texture_without_independent_text'
    assert row['mixed_boundary_review']['independent_text_overlap_indices'] == []
    assert row['mixed_boundary_review']['rejected']


@pytest.mark.parametrize('evidence', ['compact_median_residual', 'compact_median_residual_04'])
def test_recognized_strong_or_weak_edge_text_vetoes_mixed_row_rejection(monkeypatch, evidence):
    image, quads, details = _mixed_raster_fixture()
    paper = details['page_support']['selected']
    paper['full_text_coverage']['chain_reviews'].append(
        {'bbox_xyxy': [120, 69, 500, 82], 'evidence': evidence})
    kept, audit, _ = _run(monkeypatch, image, quads, details)
    row = audit['candidate_review'][0]
    assert row['texture_outlier'] and row['paper_interior_foreground_fraction'] < .5
    assert quads[0] in kept
    assert row['mixed_boundary_review']['independent_text_overlap_indices']


def test_recognized_bbox_mapping_uses_raster_grid_not_source_image_grid(monkeypatch):
    from geometry_correction.paper_domain import _rle
    image, quads, details = _mixed_raster_fixture()
    paper = details['page_support']['selected']
    mask = np.zeros((320, 300), bool)
    mask[50:280, 40:280] = True
    mask[25:48, 200:280] = True
    paper['raster_mask_rle'] = _rle(mask)
    paper['crossing_text_protection_rle'] = _rle(np.zeros_like(mask))
    paper['full_text_coverage']['chain_reviews'] = [
        {'bbox_xyxy': [60, 34, 250, 42], 'evidence': 'compact_median_residual_04'}]
    kept, audit, _ = _run(monkeypatch, image, quads, details)
    assert quads[0] in kept
    box = audit['background_row_review']['independent_text_chain_bounds'][0]['analysis_bbox_xyxy']
    np.testing.assert_array_equal(box, [119.5, 67.5, 499.5, 83.5])
    assert audit['candidate_review'][0]['mixed_boundary_review']['independent_text_overlap_indices'] == [0]


def test_long_faint_text_across_a_texture_shadow_edge_keeps_its_original_guide(monkeypatch):
    image, quads, details = _mixed_raster_fixture()
    image[55:96, 120:300] = .60
    image[55:96, 300:500] = .88
    for x in range(120, 500, 22):
        image[69:82, x:x+2] -= .05
        image[80:82, x:x+8] -= .05
    details['page_support']['selected']['full_text_coverage']['chain_reviews'].append(
        {'bbox_xyxy': [120, 69, 500, 82], 'evidence': 'compact_median_residual_04'})
    kept, audit, _ = _run(monkeypatch, image, quads, details)
    row = audit['candidate_review'][0]
    assert .1 < row['paper_interior_foreground_fraction'] < .5 and row['texture_outlier']
    assert row['mixed_boundary_review']['long_candidate']
    assert quads[0] in kept and row['mixed_boundary_review']['independent_text_overlap_indices']


def test_unrecognized_short_weak_row_is_outside_new_long_boundary_guard(monkeypatch):
    from geometry_correction.paper_domain import _rle
    image, quads, details = _mixed_raster_fixture()
    image[55:96, 120:500] = .52
    image[55:96, 120:144] = .60
    image[55:96, 144:164] = .88
    for x in (124, 140, 156):
        image[69:82, x:x+2] -= .05
    quads[0] = [[120, 66], [164, 66], [164, 84], [120, 84]]
    details['rows'][0]['source_quad'] = quads[0]
    details['rows'][0]['glyph_chain_support'] = [{'x0': 120, 'x1': 164, 'kept': True}]
    mask = np.zeros(image.shape, bool);mask[100:560, 80:560] = True;mask[55:96, 154:164] = True
    paper = details['page_support']['selected'];paper['raster_mask_rle'] = _rle(mask)
    kept, audit, _ = _run(monkeypatch, image, quads, details)
    row = audit['candidate_review'][0]
    assert .1 < row['paper_interior_foreground_fraction'] < .5 and row['texture_outlier']
    assert quads[0] in kept and not row['mixed_boundary_review']['long_candidate']


@pytest.mark.parametrize('missing', ['texture', 'coverage_inventory', 'empty_inventory', 'unpassed_coverage'])
def test_mixed_row_guard_abstains_without_each_independent_evidence(monkeypatch, missing):
    image, quads, details = _mixed_raster_fixture()
    if missing == 'texture':
        image[55:96, 120:500] = .52
        for x in range(120, 500, 22):
            image[69:82, x:x+2] = .1
    elif missing == 'coverage_inventory':
        details['page_support']['selected'].pop('full_text_coverage')
    elif missing == 'empty_inventory':
        details['page_support']['selected']['full_text_coverage']['chain_reviews'] = []
    else:
        details['page_support']['selected']['full_text_coverage']['passed'] = False
    kept, audit, _ = _run(monkeypatch, image, quads, details)
    assert quads[0] in kept
    assert not audit['candidate_review'][0]['mixed_boundary_review']['rejected']


def test_original_quad_path_is_unchanged_for_the_same_mixed_texture(monkeypatch):
    image, quads, details = _fixture()
    _texture_backing(image, 75)
    paper = details['page_support']['selected']
    paper['corners_xy'][0][1] = 50
    # Slanted real-paper evidence partly includes the textured candidate.
    paper['corners_xy'][1][1] = 100
    kept, audit, _ = _run(monkeypatch, image, quads, details)
    assert quads[0] in kept
    assert not audit['candidate_review'][0]['mixed_boundary_review']['raster_evidence_available']


def _local_only_fixture():
    from geometry_correction.paper_domain import _rle
    image,quads,details=_fixture(confident=False)
    _texture_backing(image,75)
    union=np.zeros(image.shape,bool);union[100:560,80:560]=True
    exterior=np.zeros_like(union);exterior[40:100]=True
    zero=_rle(np.zeros_like(union));dense=np.zeros_like(union)
    for y in (150,230,310,390,470):dense[y-6:y+7,120:500]=True
    local={'authorization':'whole_candidate_review_only','raster_mask_rle':_rle(union),
           'certified_exterior_rle':_rle(exterior),'certified_boundary_rle':zero,
           'crossing_text_protection_rle':zero,'independent_compact_text_veto_rle':zero,
           'independent_dense_text_support_rle':_rle(dense),
           'full_text_coverage':{'passed':True,'chain_reviews':[
               {'bbox_xyxy':[120,y-6,500,y+7],'evidence':'compact_median_residual_04'}
               for y in (150,230,310,390,470)]}}
    details['page_support']={'status':'full_frame_fallback','candidates':[],
                             'raster_domain_review':{'reason':'scale_disagreement','local_exterior_evidence':local}}
    return image,quads,details,local


def test_local_exterior_only_rejects_certified_whole_candidate_without_crop_authority(monkeypatch):
    image,quads,details,_=_local_only_fixture()
    monkeypatch.setattr(detector,'margin_object_evidence',lambda image:(np.zeros(image.shape[:2],bool),{}))
    kept,audit,_=_run(monkeypatch,image,quads,details)
    assert quads[0] not in kept and quads[-1] in kept
    assert kept==quads[1:]
    assert audit['candidate_review'][0]['reason']=='fully_explained_by_bounded_margin_evidence'
    assert audit['background_row_review']['paper_candidates']==[]
    assert not audit['background_row_review']['confident_page_support']


@pytest.mark.parametrize('counterexample',['short_I','weak_prefix','horizontal_writing','unexplained_component'])
def test_local_margin_review_preserves_short_weak_or_unexplained_writing(monkeypatch,counterexample):
    from geometry_correction.paper_domain import _rle
    image,quads,details,local=_local_only_fixture()
    if counterexample=='short_I':
        details['rows'][0]['glyph_chain_support']=[{'kept':True,'x0':120,'x1':126}]
    elif counterexample=='weak_prefix':
        image[70:79,155:157]=.495
        veto=np.zeros(image.shape,bool);veto[70:79,155:157]=True
        local['independent_compact_text_veto_rle']=_rle(veto)
    elif counterexample=='horizontal_writing':
        local['full_text_coverage']['chain_reviews'].append({'bbox_xyxy':[120,69,500,82],'evidence':'compact_median_residual_04'})
    else:
        exterior=np.zeros(image.shape,bool);exterior[40:100]=True;exterior[69:82,120:130]=False
        local['certified_exterior_rle']=_rle(exterior)
    monkeypatch.setattr(detector,'margin_object_evidence',lambda image:(np.zeros(image.shape[:2],bool),{}))
    kept,audit,_=_run(monkeypatch,image,quads,details)
    assert quads[0] in kept and audit['candidate_review'][0]['accepted']


def test_local_exterior_keeps_overwide_weak_bridge_to_body_without_hole_seeds(monkeypatch):
    image,quads,details,local=_local_only_fixture()
    # A weak vertical/horizontal source CC is too wide/tall for compact witnesses,
    # but reaches genuine body ink. The column helper deliberately has no seeds.
    image[74:150,285:287]-=.055
    image[148:150,120:287]-=.055
    image[110:111]-=.025
    monkeypatch.setattr(detector,'margin_object_evidence',lambda image:(np.zeros(image.shape[:2],bool),{}))
    kept,audit,_=_run(monkeypatch,image,quads,details)
    assert quads[0] in kept
    assert audit['candidate_review'][0]['bounded_margin_review']['compact_or_crossing_text_conflict']
    assert audit['background_row_review']['whole_source_weak_graph']['protected_labels']
    import json
    json.dumps(audit)


def test_missing_independent_dense_core_abstains_instead_of_assuming_empty_text(monkeypatch):
    from geometry_correction.paper_domain import _rle
    image,quads,details,local=_local_only_fixture()
    local['independent_dense_text_support_rle']=_rle(np.zeros(image.shape,bool))
    monkeypatch.setattr(detector,'margin_object_evidence',lambda image:(np.zeros(image.shape[:2],bool),{}))
    kept,audit,_=_run(monkeypatch,image,quads,details)
    assert kept==quads
    assert not audit['background_row_review']['local_exterior_candidate_review_only']


@pytest.mark.parametrize('computed',[False,True])
def test_helper_dense_not_evaluated_differs_from_authoritative_empty(monkeypatch,computed):
    from geometry_correction.paper_domain import _rle
    image,quads,details,_=_local_only_fixture()
    audit={'independent_dense_text_source_mask_rle':_rle(np.zeros(image.shape,bool)),
           'independent_text_review':{'analysis_shape':list(image.shape)} if computed else {}}
    monkeypatch.setattr(detector,'margin_object_evidence',lambda image:(np.zeros(image.shape[:2],bool),audit))
    kept,review,_=_run(monkeypatch,image,quads,details)
    assert (quads[0] in kept)==computed
    assert review['background_row_review']['local_exterior_candidate_review_only'] is not computed


def test_partly_explained_compact_component_keeps_complete_original_source_CC(monkeypatch):
    from geometry_correction.paper_domain import _rle
    image,quads,details,local=_local_only_fixture()
    image[70:79,155:157]=.495
    points=np.zeros(image.shape,bool);points[70:79,155:157]=True
    local['independent_compact_text_points_rle']=_rle(points)
    local['independent_compact_text_veto_rle']=_rle(points)
    objects=np.zeros_like(points);objects[70:74,155:157]=True
    monkeypatch.setattr(detector,'margin_object_evidence',lambda image:(objects,{}))
    kept,audit,_=_run(monkeypatch,image,quads,details)
    assert quads[0] in kept
    assert not any(r['entire_original_compact_component_explained_by_objects'] for r in audit['background_row_review']['compact_object_component_priority'])


@pytest.mark.parametrize('source_shape',[(8,8),(7,11)])
@pytest.mark.parametrize('missing_point',[False,True])
def test_compact_object_identity_uses_original_points_not_lifted_cells(source_shape,missing_point):
    from skimage.transform import resize
    points=np.zeros((4,4),bool);points[1:3,1:3]=True
    objects=np.zeros(source_shape,bool)
    yy,xx=np.nonzero(points)
    sy=np.floor((yy+.5)*source_shape[0]/4).astype(int)
    sx=np.floor((xx+.5)*source_shape[1]/4).astype(int)
    objects[sy,sx]=True
    if missing_point:objects[sy[0],sx[0]]=False
    # Most nearest-neighbor lifted cell pixels have no physical object identity.
    lifted=resize(points,source_shape,order=0,preserve_range=True,anti_aliasing=False).astype(bool)
    assert (lifted&~objects).any()
    veto,reviews=detector._compact_object_priority(points,objects,source_shape)
    assert reviews[0]['original_compact_ink_points']==4
    assert reviews[0]['object_covered_ink_points']==(3 if missing_point else 4)
    assert reviews[0]['entire_original_compact_component_explained_by_objects'] is not missing_point
    assert bool(veto.any()) is missing_point
    if missing_point:assert veto[lifted].all()


@pytest.mark.parametrize('outside_contrast',[None,.055,.08,.58])
def test_object_antialias_explanation_neutralizes_only_certified_source_pixels(outside_contrast):
    from scipy import ndimage as ndi
    from skimage.transform import resize
    gray=np.full((120,160),.7);yy,xx=np.indices(gray.shape)
    objects=(xx-40)**2+(yy-40)**2<=9**2
    gray[objects]=.12
    if outside_contrast is not None:gray[34:47,49:52]=.7-outside_contrast
    original=gray.copy();small=resize(gray,(60,80),anti_aliasing=True,preserve_range=True)
    points=ndi.median_filter(small,size=5)-small>=.04
    residual=detector._object_neutralized_residual(gray,objects,points.shape)
    veto,reviews=detector._compact_object_priority(points,objects,gray.shape,neutralized_residual=residual)
    assert np.array_equal(gray,original)
    assert any(not r['geometric_point_coverage_complete'] for r in reviews)
    if outside_contrast is None:
        assert not veto.any()
        assert any(r['explained_only_by_certified_object_antialias'] for r in reviews)
    else:
        assert veto.any()
        assert any(r['object_covered_ink_points']<r['original_compact_ink_points']
                   and r['after_object_neutralization_points_at_existing_04_floor']>0
                   and not r['entire_original_compact_component_explained_by_objects'] for r in reviews)
        # Weak outside strokes share an original component with the object rim;
        # a strong stroke may instead remain a separate median-residual CC.
        if outside_contrast<.1:
            assert any(0<r['object_covered_ink_points']<r['original_compact_ink_points']
                       and r['after_object_neutralization_points_at_existing_04_floor']>0 for r in reviews)


def test_object_antialias_explanation_cannot_override_source_writing_protection():
    points=np.zeros((4,4),bool);points[1:3,1:3]=True
    objects=np.zeros((8,8),bool);objects[3,3]=True
    protected=np.zeros((8,8),bool);protected[5,5]=True
    veto,reviews=detector._compact_object_priority(points,objects,(8,8),
        neutralized_residual=np.zeros(points.shape),protected=protected)
    assert veto.any() and reviews[0]['actual_source_writing_protection_intersection']
    assert not reviews[0]['explained_only_by_certified_object_antialias']
    assert not reviews[0]['entire_original_compact_component_explained_by_objects']


def test_row_only_uncertainty_cannot_reverse_original_mixed_paper_rejection():
    from geometry_correction.paper_domain import _rle
    gray,_,details=_mixed_raster_fixture()
    baseline,_=detector._review_candidates(gray,details)
    protection=np.zeros(gray.shape,bool);protection[65:86,120:500]=True
    audit={'row_review_object_authorization':'whole_candidate_review_only',
           'row_review_object_mask_rle':_rle(np.zeros(gray.shape,bool)),
           'row_review_writing_protection_rle':_rle(protection)}
    with_uncertainty,_=detector._review_candidates(gray,details,
        margin_objects=(np.zeros(gray.shape,bool),audit))
    assert not baseline[0]['accepted']
    assert baseline[0]['reason']=='mixed_paper_boundary_texture_without_independent_text'
    assert [r['accepted'] for r in with_uncertainty]==[r['accepted'] for r in baseline]
    assert with_uncertainty[0]['reason']==baseline[0]['reason']
    assert with_uncertainty[0]['mixed_boundary_review']['rejected']
    assert with_uncertainty[0]['bounded_margin_review']['shared_writing_protection_conflict']


def _edge_continuation_scene():
    from scipy import ndimage as ndi
    gray=np.full((200,260),.25);gray[50:190,60:240]=.8
    gray[50:190,59:61]=.1;gray[49:51,60:240]=.1
    foreground=ndi.grey_closing(gray,size=31)-gray>.1
    boundary=np.zeros(gray.shape,bool);boundary[49:51,60:240]=True;boundary[65:190,59:61]=True
    whole=np.zeros(gray.shape,bool);whole[45:75,50:85]=True
    text=np.zeros(gray.shape,bool);text[100:114,120:123]=True
    return gray,foreground,boundary,whole,text


def test_short_true_edge_continuation_has_connected_parent_and_broad_side_step():
    gray,foreground,boundary,whole,text=_edge_continuation_scene()
    result,reviews=detector._boundary_continuations(gray,foreground,whole,boundary,boundary,[[1,0]],text)
    assert result[51:65,59:61].all()
    assert any(r['accepted'] and r['supported_fraction']>=.7 for r in reviews)


@pytest.mark.parametrize('kind',['I','ruling'])
def test_connected_interior_I_or_printed_rule_has_no_paper_mat_broad_step(kind):
    from scipy import ndimage as ndi
    gray,_,boundary,whole,text=_edge_continuation_scene()
    if kind=='I':
        gray[55:76,77:79]=.1;gray[60:61,60:79]=.1
        whole[:]=False;whole[52:80,75:84]=True
    else:
        gray[75:76,60:180]=.1;whole[:]=False;whole[72:79,65:180]=True
    foreground=ndi.grey_closing(gray,size=31)-gray>.1
    result,reviews=detector._boundary_continuations(gray,foreground,whole,boundary,boundary,[[1,0]],text)
    assert not result.any()
    assert not any(r['accepted'] for r in reviews)


def test_short_edge_support_span_uses_pixel_cells_not_only_center_distance():
    gray,foreground,boundary,whole,text=_edge_continuation_scene()
    boundary[50:190,59:61]=True;boundary[75:79,59:61]=False
    whole[:]=False;whole[70:85,55:65]=True
    result,reviews=detector._boundary_continuations(gray,foreground,whole,boundary,boundary,[[1,.03]],text)
    assert result[75:79,59:61].all()
    assert any(r['accepted'] and r['pixel_support_axis_span_px']>=3 for r in reviews)


def _global_object_fixture():
    from geometry_correction.paper_domain import _rle
    image,quads,details=_fixture()
    quads=quads[1:-1];details['rows']=details['rows'][1:-1]
    details['page_support']['selected']['broad_side_contrast']=[.43]*4
    image[100:560,80:82]=.18
    image[450:492,100:540]=.95
    yy,xx=np.indices(image.shape);circle=(xx-110)**2+(yy-470)**2<=8**2
    image[circle]=.18
    objects=(xx-110)**2+(yy-470)**2<=11**2
    quad=[[70,450],[565,450],[565,490],[70,490]];quads[-1]=quad
    details['rows'][-1].update(source_quad=quad,glyph_chain_support=[{'kept':True,'x0':70,'x1':565}])
    dense=np.zeros(image.shape,bool);dense[120:440,115:505]=image[120:440,115:505]<.3
    audit={'row_review_object_authorization':'whole_candidate_review_only',
           'row_review_object_mask_rle':_rle(objects),'row_review_writing_protection_rle':_rle(np.zeros_like(objects)),
           'independent_dense_text_source_mask_rle':_rle(dense),'independent_text_review':{'body_evaluated':True}}
    return image,quads,details,audit


def test_certified_objects_and_global_paper_edge_review_need_no_local_exterior(monkeypatch):
    image,quads,details,objects=_global_object_fixture()
    monkeypatch.setattr(detector,'margin_object_evidence',lambda image:(np.zeros(image.shape[:2],bool),objects))
    kept,audit,_=_run(monkeypatch,image,quads,details)
    assert kept==quads[:-1]
    assert not audit['background_row_review']['local_exterior_candidate_review_only']
    assert audit['background_row_review']['global_paper_margin_object_review_only']
    assert audit['candidate_review'][-1]['reason']=='fully_explained_by_certified_margin_objects_and_paper_edges'
    import json
    json.dumps(audit)


@pytest.mark.parametrize('counterexample',['faint_short_I','wide_weak_bridge','evaluated_empty_core','no_verified_global_paper'])
def test_global_object_row_review_preserves_writing_or_missing_evidence(monkeypatch,counterexample):
    from geometry_correction.paper_domain import _rle
    image,quads,details,objects=_global_object_fixture()
    if counterexample=='faint_short_I':image[464:478,200:202]-=.055
    elif counterexample=='wide_weak_bridge':
        image[390:479,200:202]-=.055;image[390:392,120:202]-=.055
    elif counterexample=='evaluated_empty_core':objects['independent_dense_text_source_mask_rle']=_rle(np.zeros(image.shape,bool))
    else:details['page_support']={'status':'full_frame_fallback','candidates':[]}
    monkeypatch.setattr(detector,'margin_object_evidence',lambda image:(np.zeros(image.shape[:2],bool),objects))
    kept,audit,_=_run(monkeypatch,image,quads,details)
    assert quads[-1] in kept
    assert audit['candidate_review'][-1]['accepted']
