"""Repeated margin evidence must be independent of proposed row counts/bodies."""
import numpy as np
from PIL import Image, ImageDraw
import pytest
import json

from geometry_correction.margin_objects import margin_object_evidence


def _page(kind='holes', *, partial=False, faint=False, connected=False):
    page = Image.new('RGB', (420, 520), (235, 235, 235))
    pen = ImageDraw.Draw(page)
    for y in (120, 165, 210, 255):
        for x in range(105, 365, 18):
            pen.line([(x, y-7), (x, y+7), (x+7, y+7), (x+7, y-7)], fill=(25, 25, 25), width=2)
    ys = (120, 165, 210, 255) if kind == 'bullets' else range(45, 485, 40)
    for y in ys:
        if kind == 'loops':
            pen.ellipse((31, y-9, 49, y+9), outline=(20, 20, 20), width=2)
        elif kind == 'dots':
            pen.ellipse((38, y-2, 42, y+2), fill=(20, 20, 20))
        elif kind == 'single':
            if y == 165: pen.ellipse((31, y-9, 49, y+9), fill=(20, 20, 20))
        else:
            pen.ellipse((31, y-9, 49, y+9), fill=(20, 20, 20))
    if partial:
        pen.ellipse((31, 196, 49, 214), fill=(235, 235, 235))
        pen.arc((31, 196, 49, 214), 65, 295, fill=(20, 20, 20), width=4)
    if faint:
        pen.line((73, 158, 73, 172), fill=(221, 221, 221), width=2)
    if connected:
        pen.line((40, 165, 112, 165), fill=(20, 20, 20), width=2)
    return np.asarray(page).copy()


def test_filled_column_uses_independent_text_and_off_text_continuation():
    image = _page()
    before = image.copy()
    mask, audit = margin_object_evidence(image)
    assert audit['accepted_columns'] and len(audit['accepted_components']) >= 3
    assert mask[45, 40] and mask[205, 40]
    assert not mask[:, 70:].any()
    assert audit['independent_text_review']['strong_chain_count'] > 0
    assert audit['independent_text_coordinate_frame'] == 'source_half_open_xyxy'
    json.dumps(audit,allow_nan=False)
    encoded=audit['mask_rle']
    decoded=np.repeat([v for n,v in encoded['runs']],[n for n,v in encoded['runs']]).reshape(encoded['shape'])
    np.testing.assert_array_equal(decoded.astype(bool),mask)
    np.testing.assert_array_equal(image, before)


def test_partial_C_requires_a_certified_filled_column():
    mask, audit = margin_object_evidence(_page(partial=True))
    assert mask[205, 32]
    assert any(c['kind'] == 'partial_in_certified_column' for c in audit['accepted_components'])
    loops, info = margin_object_evidence(_page('loops'))
    assert not loops.any() and not info['accepted_columns']


def test_bullets_loops_small_dots_and_single_marks_abstain():
    for kind in ('bullets', 'loops', 'dots', 'single'):
        mask, audit = margin_object_evidence(_page(kind))
        assert not mask.any(), kind
        assert not audit['accepted_columns'], kind


def test_connected_body_component_and_faint_prefix_are_never_whitened():
    image = _page(faint=True, connected=True)
    mask, audit = margin_object_evidence(image)
    assert not mask[155:176, 31:115].any()
    assert not mask[158:173, 73:75].any()
    assert any(c['reason'] == 'intersects_independent_text' for c in audit['rejected_components'])


def test_no_independent_body_never_certifies_a_margin_column():
    page = Image.new('RGB', (420, 520), (235, 235, 235))
    pen = ImageDraw.Draw(page)
    for y in range(45, 485, 40):pen.ellipse((31, y-9, 49, y+9), fill=(20, 20, 20))
    mask, audit = margin_object_evidence(np.asarray(page))
    assert not mask.any() and audit['reason'] == 'no_independent_text_core'


def test_full_width_faint_bridge_vetoes_complete_partial_object():
    image = _page(partial=True)
    weak = Image.fromarray(image.copy());pen = ImageDraw.Draw(weak)
    pen.line((32, 205, 365, 205), fill=(221, 221, 221), width=2)
    image = np.minimum(image, np.asarray(weak))
    mask, audit = margin_object_evidence(image)
    assert not mask[194:217, 29:52].any()
    assert any(c['reason'] == 'whole_weak_component_connected_to_text' for c in audit['rejected_components'])


@pytest.mark.parametrize('kind', ['I', 'dot'])
def test_unassociated_faint_I_or_dot_in_object_halo_vetoes_removal(kind):
    image = _page(partial=True)
    if kind == 'I':image[201:210, 45] = 221
    else:image[205, 45] = 221
    mask, audit = margin_object_evidence(image)
    assert not mask[194:217, 29:52].any()
    assert any('weak_component' in c['reason'] for c in audit['rejected_components'])


@pytest.mark.parametrize('kind', ['partial_C', 'heavy_round_first_glyph'])
def test_column_aligned_glyph_next_to_real_word_is_protected(kind):
    image = _page(partial=kind == 'partial_C')
    y = 205 if kind == 'partial_C' else 165
    page = Image.fromarray(image);pen = ImageDraw.Draw(page)
    for x in range(58, 130, 18):
        pen.line([(x,y-7),(x,y+7),(x+7,y+7),(x+7,y-7)],fill=(20,20,20),width=2)
    mask, audit = margin_object_evidence(np.asarray(page))
    assert not mask[y-12:y+13, 29:53].any()
    assert audit['accepted_columns']


def test_weak_point025_ruling_does_not_create_a_text_bridge():
    image = _page(partial=True)
    weak = Image.fromarray(image.copy());pen = ImageDraw.Draw(weak)
    pen.line((32,205,365,205),fill=(229,229,229),width=1)
    image = np.minimum(image,np.asarray(weak))
    mask,audit = margin_object_evidence(image)
    assert mask[205,32]


def test_equivalent_RGB8_and_normalized_float32_have_same_evidence_identity():
    image=_page()
    _,integer=margin_object_evidence(image)
    _,floating=margin_object_evidence(image.astype(np.float32)/255)
    assert integer['source_rgb_key']==floating['source_rgb_key']
    assert integer['source_float32_key']==floating['source_float32_key']


def test_three_component_C_and_short_word_near_column_needs_no_four_glyph_chain():
    image=_page();page=Image.fromarray(image);pen=ImageDraw.Draw(page)
    pen.ellipse((31,316,49,334),fill=(235,235,235))
    pen.arc((31,316,49,334),65,295,fill=(20,20,20),width=4)
    for x in (58,76):pen.line([(x,318),(x,332),(x+7,332),(x+7,318)],fill=(20,20,20),width=2)
    mask,audit=margin_object_evidence(np.asarray(page))
    assert not mask[313:337,29:53].any()
    assert any(c['reason']=='nearby_unassociated_weak_component' for c in audit['rejected_components'])


def test_attached_faint_I_appendage_without_a_text_chain_vetoes_object():
    image=_page(partial=True)
    weak=Image.fromarray(image);pen=ImageDraw.Draw(weak)
    pen.line([(32,205),(27,205),(27,188)],fill=(221,221,221),width=2)
    image=np.minimum(image,np.asarray(weak))
    mask,audit=margin_object_evidence(image)
    assert not mask[194:217,29:52].any()
    assert any('weak' in c['reason'] for c in audit['rejected_components'])


def test_wide_connected_faint_glyph_row_is_not_a_permitted_vertical_network():
    image=_page();page=Image.fromarray(image);pen=ImageDraw.Draw(page)
    pen.ellipse((31,316,49,334),fill=(235,235,235))
    pen.arc((31,316,49,334),65,295,fill=(20,20,20),width=4)
    image=np.asarray(page).copy();weak=Image.fromarray(image);pen=ImageDraw.Draw(weak)
    for x in range(58,366,18):
        pen.line([(x,318),(x,332),(x+7,332),(x+7,318)],fill=(221,221,221),width=2)
    pen.line((32,325,365,325),fill=(221,221,221),width=1)
    image=np.minimum(image,np.asarray(weak))
    mask,audit=margin_object_evidence(image)
    assert not mask[313:337,29:53].any()
    assert any(c['reason'] in ('unrecognized_horizontal_weak_body','whole_weak_component_connected_to_text')
               for c in audit['rejected_components'])


def test_only_a_confined_vertical_multiseed_network_may_leave_one_footprint():
    image=_page();weak=Image.fromarray(image);pen=ImageDraw.Draw(weak)
    pen.line((32,45,32,445),fill=(221,221,221),width=2)
    image=np.minimum(image,np.asarray(weak))
    mask,audit=margin_object_evidence(image)
    assert mask[205,40]
    assert any(c.get('certified_weak_networks') for c in audit['accepted_components'])
    assert not mask[:,70:].any()


def _review_mask(audit,field='row_review_object_mask_rle'):
    encoded=audit[field]
    return np.repeat([v for n,v in encoded['runs']],[n for n,v in encoded['runs']]).reshape(encoded['shape']).astype(bool)


def test_row_physical_seed_role_is_explicit_and_does_not_expand_whitening():
    image=_page();page=Image.fromarray(image);pen=ImageDraw.Draw(page)
    # An attached broad edge fragment makes cleanup uncertain; the separate
    # physical-disk explanation remains usable only for whole-row review.
    pen.rectangle((20,20,40,32),fill=(20,20,20));pen.line((32,30,40,45),fill=(20,20,20),width=1)
    mask,audit=margin_object_evidence(np.asarray(page))
    review=_review_mask(audit)
    assert audit['row_review_object_authorization']=='whole_candidate_review_only'
    assert review[205,40]
    assert not review[:,70:].any()
    assert audit['mask_rle'] and review.shape==mask.shape
    json.dumps(audit,allow_nan=False)


@pytest.mark.parametrize('kind',['shortword','wideweak','thinI','dot'])
def test_row_object_role_never_claims_nearby_writing(kind):
    image=_page();page=Image.fromarray(image);pen=ImageDraw.Draw(page)
    if kind=='shortword':
        for x in (58,76):pen.line([(x,318),(x,332),(x+7,332),(x+7,318)],fill=(20,20,20),width=2)
    elif kind=='wideweak':
        for x in range(58,366,18):pen.line([(x,318),(x,332),(x+7,332),(x+7,318)],fill=(221,221,221),width=2)
        pen.line((32,325,365,325),fill=(221,221,221),width=1)
    elif kind=='thinI':pen.line([(32,325),(27,325),(27,308)],fill=(221,221,221),width=2)
    else:pen.point((52,325),fill=(221,221,221))
    # Preserve genuinely faint drawn pixels where they meet a dark disk.
    image=np.minimum(image,np.asarray(page))
    _,audit=margin_object_evidence(image);review=_review_mask(audit)
    if kind=='dot':
        # This one-pixel point lies outside the observed physical object; it
        # must not be claimed by its explanation. It cannot certify that an
        # entire nearby disk is writing rather than a margin object.
        assert not review[325,52]
        return
    assert not review[313:337,29:53].any(),kind
    assert _review_mask(audit,'row_review_writing_protection_rle')[313:337,29:53].any(),kind


def test_looped_letters_or_periodic_bullets_have_no_row_object_authority():
    for kind in ('loops','bullets','dots','single'):
        _,audit=margin_object_evidence(_page(kind))
        assert not _review_mask(audit).any(),kind


@pytest.mark.parametrize('writing',['none','shortword','wideweak','thinI'])
def test_role_guard_retains_writing_when_observer_authorizes_disks(writing,monkeypatch):
    import geometry_correction.margin_objects as module
    def physical_disks(gray,seeds,spacing):
        # Isolate the consumer's independent writing veto from native-lobe
        # certification, which has separate source-image/negative tests. In
        # particular, this solid synthetic spine has no complete native rim.
        observed=[];mask=np.zeros(gray.shape,bool)
        for y in (325,365,405,445):
            a,b,c,d=30,y-10,51,y+11;Y,X=np.ogrid[b:d,a:c]
            mask[b:d,a:c]=((X-40)/9.5)**2+((Y-y)/9.5)**2<=1
            observed.append(dict(center_xy=[40,y],radius_xy=[9.5,9.5],footprint_bbox_xyxy=[a,b,c,d],
                                 inner_annulus_contrast=.8,inner_dark_fraction=1.))
        return mask,dict(observed_lobes=observed,radius_xy=[9.5,9.5],reason='test_physical_authorization')
    monkeypatch.setattr(module,'observed_terminal_lobes',physical_disks)
    image=_page();page=Image.fromarray(image);pen=ImageDraw.Draw(page)
    pen.rectangle((20,306,65,485),fill=(235,235,235))
    pen.rectangle((26,314,36,475),fill=(30,30,30))
    for y in (325,365,405,445):pen.ellipse((31,y-9,49,y+9),fill=(20,20,20))
    image=np.asarray(page).copy();weak=Image.fromarray(image);pen=ImageDraw.Draw(weak)
    if writing=='shortword':
        for x in (58,76):pen.line([(x,318),(x,332),(x+7,332),(x+7,318)],fill=(20,20,20),width=2)
    elif writing=='wideweak':
        for x in range(58,366,18):pen.line([(x,318),(x,332),(x+7,332),(x+7,318)],fill=(221,221,221),width=2)
        pen.line((32,325,365,325),fill=(221,221,221),width=1)
    elif writing=='thinI':pen.line([(48,325),(54,325),(54,308)],fill=(221,221,221),width=2)
    _,audit=margin_object_evidence(np.minimum(image,np.asarray(weak)));row=_review_mask(audit)
    if writing=='none':assert row[325,40],audit['row_review_terminal_columns']
    else:assert not row[313:338,29:55].any(),writing
    if writing=='wideweak':
        assert any(r['reason']=='wide_horizontal_possible_weak_writing'
                   for r in audit['row_review_object_reviews'])


@pytest.mark.parametrize('dot_shape',['none','zigzag','square'])
def test_original_dot_identity_is_not_inferred_from_a_cut_frame_fragment(dot_shape):
    image=_page();page=Image.fromarray(image);pen=ImageDraw.Draw(page)
    pen.line((32,45,32,445),fill=(221,221,221),width=2)
    pen.line((48,325,53,325),fill=(221,221,221),width=1)
    dots={'none':(), 'zigzag':((53,320),(53,321),(54,321),(54,322)),
          'square':((53,320),(54,320),(53,321),(54,321))}
    for point in dots[dot_shape]:pen.point(point,fill=(221,221,221))
    image=np.minimum(image,np.asarray(page));_,audit=margin_object_evidence(image)
    row=_review_mask(audit)
    assert bool(row[325,40]) is (dot_shape=='none')
    if dot_shape!='none':
        assert _review_mask(audit,'row_review_writing_protection_rle')[320:323,53:55].any()
