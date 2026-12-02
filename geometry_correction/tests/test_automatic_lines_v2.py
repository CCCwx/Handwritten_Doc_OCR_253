"""Image-only region/ruling guards, independent of captured texts or OCR."""
import sys
from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageDraw
import pytest

from geometry_correction.automatic_lines_v2 import _hole_support, _weighted_height
from geometry_correction.line_extent import _long_rule_grid
from geometry_correction.text_region import page_support


def _letters(image, baseline, start=100, stop=500):
    for x in range(start, stop, 25):
        image[baseline-14:baseline+1, x:x+2] = .2
        image[baseline-14:baseline+1, x+7:x+9] = .2
        image[baseline-1:baseline+1, x:x+9] = .2


def _identity_extent(image, quads, **kwargs):
    assert kwargs['allowed_mask'].shape == image.shape[:2]
    return np.asarray(quads), {'test_extent_identity': True}


def _region_only_detector(monkeypatch, image):
    # Extent ownership has its own tests; isolate page/ruling policy here.
    monkeypatch.setitem(sys.modules, 'geometry_correction.line_extent',
                        SimpleNamespace(extend_line_extents=_identity_extent))
    from geometry_correction.automatic_lines_v2 import propose_guides
    return propose_guides(image)


def test_upper_glyph_scale_is_not_overwhelmed_by_many_tiny_ruling_dots():
    dots=[(i,0,0,2,3,6) for i in range(2000)]
    glyphs=[(2000+i,i*15,0,i*15+9,15,40) for i in range(20)]
    assert _weighted_height(dots+glyphs) == 15


def test_many_dotted_rules_do_not_become_text_rows(monkeypatch):
    image=np.full((800,600),.95,np.float32)
    for baseline in (100,180,260):_letters(image,baseline)
    for y in range(350,770,12):
        for x in range(30,570,8):image[y:y+3,x:x+2]=.3
    before=image.copy()
    quads,details,_=_region_only_detector(monkeypatch,image)
    assert len(quads)==3
    assert details['rejected_rows']
    assert details['minimum_tall_components']==3
    np.testing.assert_array_equal(image,before)


def test_confident_paper_support_rejects_outer_texture_before_projection(monkeypatch):
    image=np.full((600,600),.6,np.float32)
    image[80:520,80:520]=.96
    for baseline in (170,270,370):_letters(image,baseline)
    for baseline in (40,560):_letters(image,baseline,start=10,stop=590)
    quads,details,_=_region_only_detector(monkeypatch,image)
    assert details['page_support']['status']=='paper_supported'
    assert len(quads)==3
    assert all(100 < np.mean(q,axis=0)[1] < 450 for q in quads)


def test_full_white_and_ambiguous_frames_fall_back_without_fixed_center_crop():
    image=np.ones((150,220),np.float32)
    mask,details=page_support(image)
    assert mask.all() and details['status']=='full_frame_fallback'
    assert details['manual_inputs_used'] is False


def test_repeated_large_filled_punch_holes_do_not_remove_outline_letters():
    page=Image.new('L',(320,280),242);draw=ImageDraw.Draw(page)
    for y in (40,110,180):draw.ellipse((8,y,40,y+32),fill=20)
    gray=np.asarray(page,dtype=np.float32)/255
    allowed,details=_hole_support(gray,14)
    assert len(details['rejected_bboxes_xyxy'])==3
    assert not allowed[56,24]
    outline=Image.new('L',(320,280),242);draw=ImageDraw.Draw(outline)
    for y in (40,110,180):draw.ellipse((8,y,40,y+32),outline=20,width=2)
    allowed,_=_hole_support(np.asarray(outline,dtype=np.float32)/255,14)
    assert allowed.all()


def test_projected_hole_fringe_is_removed_even_when_center_is_outside_paper_support():
    page=Image.new('L',(320,280),242);draw=ImageDraw.Draw(page)
    for y in (40,110,180):draw.ellipse((8,y,32,y+24),fill=20)
    support=np.zeros((280,320),bool);support[:,29:]=True
    allowed,details=_hole_support(np.asarray(page,dtype=np.float32)/255,22,support)
    assert len(details['rejected_bboxes_xyxy'])==3
    assert not allowed[52,30]


def test_remote_tall_page_edge_fragment_cannot_anchor_a_text_row(monkeypatch):
    image=np.full((220,600),.95,np.float32)
    _letters(image,100,start=70,stop=280)
    image[83:105,570:572]=.2
    for x in range(300,560,12):image[100:103,x:x+2]=.3
    quads,details,_=_region_only_detector(monkeypatch,image)
    assert len(quads)==1
    assert np.max(np.asarray(quads)[...,0])<350
    assert details['rows'][0]['glyph_anchor_chain_count']>=2


def test_separated_substantial_word_groups_both_define_the_row_hull(monkeypatch):
    image=np.full((220,600),.95,np.float32)
    _letters(image,100,start=45,stop=200)
    _letters(image,100,start=390,stop=555)
    quads,details,_=_region_only_detector(monkeypatch,image)
    assert len(quads)==1
    assert np.min(np.asarray(quads)[...,0])<45
    assert np.max(np.asarray(quads)[...,0])>549
    support=details['rows'][0]['glyph_chain_support']
    assert len(support)==2 and all(c['substantial'] and c['kept'] for c in support)


def test_connected_word_chain_is_not_dropped_for_having_one_component(monkeypatch):
    image=np.full((220,600),.95,np.float32)
    _letters(image,100,start=280,stop=550)
    image[86:101,45:47]=.2
    image[86:101,72:74]=.2
    for y in (86,92,99):image[y:y+2,45:74]=.2
    quads,details,_=_region_only_detector(monkeypatch,image)
    assert len(quads)==1 and np.min(np.asarray(quads)[...,0])<45
    assert any(c['components']==1 and c['substantial'] and c['kept']
               for c in details['rows'][0]['glyph_chain_support'])


def test_no_substantial_chain_conservatively_keeps_separated_row_support(monkeypatch):
    image=np.full((220,600),.95,np.float32)
    for x in range(45,555,80):_letters(image,100,start=x,stop=x+1)
    quads,details,_=_region_only_detector(monkeypatch,image)
    assert len(quads)==1
    assert np.min(np.asarray(quads)[...,0])<45
    assert np.max(np.asarray(quads)[...,0])>529
    assert details['rows'][0]['glyph_chain_fallback_all']
    assert all(c['kept'] for c in details['rows'][0]['glyph_chain_support'])


def test_word_connected_to_a_large_page_fold_still_extends_validated_row(monkeypatch):
    page=Image.new('L',(600,340),153);draw=ImageDraw.Draw(page)
    draw.rectangle((60,50,559,299),fill=245)
    for x in list(range(120,221,25))+list(range(300,521,25)):
        draw.line([(x,156),(x,170),(x+8,170),(x+8,156)],fill=51,width=2)
    draw.line((100,80,100,260),fill=51,width=2)
    draw.line([(100,170)]+[(x,170+(5 if (x//5)%2 else 0)) for x in range(105,231,5)],fill=51,width=2)
    draw.line((540,80,540,260),fill=51,width=2)
    image=np.asarray(page,dtype=np.float32)/255
    quads,details,_=_region_only_detector(monkeypatch,image)
    assert len(quads)==1 and details['page_support']['status']=='paper_supported'
    assert np.min(np.asarray(quads)[...,0])<120
    assert np.max(np.asarray(quads)[...,0])<530
    assert details['rows'][0]['oversized_fragment_extensions']
    assert details['oversized_fragment_policy']['axes']=='horizontal_only'


def test_large_connected_glyphs_do_not_set_the_spacing_of_crowded_small_rows(monkeypatch):
    image=np.full((240,600),.95,np.float32)
    for i,baseline in enumerate(range(40,141,20)):
        for x in range(250,560,18):
            image[baseline-8:baseline+1,x]=.2
            image[baseline-8:baseline+1,x+6]=.2
            image[baseline,x:x+7]=.2
        for x in (20,100,180):
            x+=22*(i%2)
            image[baseline-17:baseline+1,x:x+2]=.2
            image[baseline-17:baseline+1,x+16:x+18]=.2
            for y in (baseline-16,baseline-11,baseline-6,baseline-1):image[y:y+2,x:x+18]=.2
    quads,details,_=_region_only_detector(monkeypatch,image)
    assert len(quads)==6
    assert details['typical_component_height']==18
    assert details['projection_component_height']==9
    assert details['projection_minimum_peak_distance']<20


def test_punch_holes_cannot_inflate_scale_and_erase_small_real_glyph_rows(monkeypatch):
    page=Image.new('L',(320,300),242);draw=ImageDraw.Draw(page)
    for y in range(12,280,32):
        draw.ellipse((8,y,24,y+16),fill=25)
        draw.rectangle((14,y+6,16,y+10),fill=242)
    image=np.asarray(page,dtype=np.float32).copy()/255
    for baseline in (70,130,190):
        for x in range(70,280,18):
            image[baseline-6:baseline+1,x]=.2
            image[baseline-6:baseline+1,x+6]=.2
            image[baseline,x:x+7]=.2
    quads,details,_=_region_only_detector(monkeypatch,image)
    assert len(quads)==3
    assert details['typical_component_height']<=8
    assert len(details['punch_holes']['rejected_bboxes_xyxy'])>=6


@pytest.mark.parametrize('image',[np.full((20,30),np.nan),np.ones((20,30,4)),np.full((20,30),255.,np.float32)])
def test_v2_keeps_image_contract_validation(image):
    from geometry_correction.automatic_lines_v2 import propose_guides
    with pytest.raises(ValueError):propose_guides(image)


@pytest.mark.parametrize('uint8_rgb',[False,True])
def test_actual_extent_integration_preserves_blank_and_single_row_contract(uint8_rgb):
    from geometry_correction.automatic_lines_v2 import propose_guides
    blank,details,_=propose_guides(np.ones((200,300),np.float32))
    assert blank==[] and details['detected_line_count']==0
    image=np.full((200,300),.95,np.float32)
    _letters(image,100,start=30,stop=240)
    if uint8_rgb:image=np.rint(np.repeat(image[...,None],3,axis=2)*255).astype(np.uint8)
    before=image.copy()
    quads,details,overlay=propose_guides(image)
    assert len(quads)==1 and details['status']=='single_row'
    assert details['extent']['policy']
    assert overlay.size==(300,200)
    np.testing.assert_array_equal(image,before)


@pytest.mark.parametrize('shadowed', [False, True])
def test_dark_paper_and_shadow_side_keep_complete_glyph_rows(monkeypatch, shadowed):
    image=np.full((320,600),.95,np.float32)
    for baseline in (70,150,230):_letters(image,baseline,start=45,stop=555)
    if shadowed:
        image[:,:280]*=.35
    else:
        image*=.35
    before=image.copy()
    quads,details,_=_region_only_detector(monkeypatch,image)
    assert len(quads)==3
    assert all(np.min(np.asarray(q)[:,0])<45 and np.max(np.asarray(q)[:,0])>549 for q in quads)
    np.testing.assert_array_equal(image,before)


def test_dark_paper_keeps_real_rows_without_punch_holes_or_dotted_ruling_rows(monkeypatch):
    page=Image.new('L',(320,420),89);draw=ImageDraw.Draw(page)
    for y in range(12,400,40):draw.ellipse((8,y,24,y+16),fill=7)
    image=np.asarray(page,dtype=np.float32).copy()/255
    for baseline in (80,150,220):
        for x in range(70,280,18):
            image[baseline-9:baseline+1,x:x+2]=.03
            image[baseline-9:baseline+1,x+6:x+8]=.03
            image[baseline-1:baseline+1,x:x+8]=.03
    for y in range(285,405,10):
        for x in range(45,300,8):image[y:y+3,x:x+2]=.04
    quads,details,_=_region_only_detector(monkeypatch,image)
    assert len(quads)==3
    assert all(np.min(np.asarray(q)[:,0])>45 for q in quads)
    assert len(details['punch_holes']['rejected_bboxes_xyxy'])>=6


@pytest.mark.parametrize('angle',[0,3.5,5,7.25,8])
def test_dark_regular_table_grid_is_not_promoted_to_text_rows(monkeypatch,angle):
    image=np.full((400,600),.32,np.float32)
    image[20:380:20,20:580]=.05
    image[20:380,20:580:20]=.05
    if angle:
        from scipy.ndimage import rotate
        image=rotate(image,angle,reshape=False,order=0,cval=.32)
    quads,details,_=_region_only_detector(monkeypatch,image)
    assert quads==[] and details['detected_line_count']==0
    assert details['grid_ruling']['active']
    assert len(details['grid_ruling']['tracks'])>=3


def test_dark_remote_edge_fragment_cannot_enlarge_a_valid_word_chain(monkeypatch):
    image=np.full((220,600),.35,np.float32)
    _letters(image,100,start=70,stop=280)
    image[83:105,570:572]=.03
    quads,details,_=_region_only_detector(monkeypatch,image)
    assert len(quads)==1
    assert np.max(np.asarray(quads)[...,0])<350


def test_shadowed_narrow_I_and_small_ink_remain_with_a_supported_word_chain(monkeypatch):
    image=np.full((220,600),.95,np.float32)
    _letters(image,100,start=75,stop=550)
    image[85:101,45:47]=.2
    image[98:101,63:65]=.2
    image[:,:280]*=.35
    before=image.copy()
    quads,details,_=_region_only_detector(monkeypatch,image)
    assert len(quads)==1
    assert np.min(np.asarray(quads)[...,0])<45
    assert any(c['kept'] and c['x0']==45 for c in details['rows'][0]['glyph_chain_support'])
    np.testing.assert_array_equal(image,before)


@pytest.mark.parametrize('tracks',[1,2])
def test_one_or_two_long_folds_do_not_trigger_parallel_rule_family(tracks):
    ink=np.zeros((400,600),bool)
    for x in range(60,60+tracks*120,120):ink[20:380,x:x+2]=True
    for y in (80,160,240):ink[y:y+2,20:400]=True
    before=ink.copy()
    removed,details=_long_rule_grid(ink,max_glyph_height=45)
    assert not removed.any() and not details['active']
    np.testing.assert_array_equal(ink,before)


def test_rule_family_does_not_remove_short_narrow_I_components():
    ink=np.zeros((400,600),bool)
    for x in (40,80,120):ink[20:380,x:x+2]=True
    for y in (80,160,240):ink[y:y+2,20:160]=True
    ink[150:170,175:177]=True
    before=ink.copy()
    removed,details=_long_rule_grid(ink,max_glyph_height=45)
    assert details['active'] and not removed[150:170,175:177].any()
    np.testing.assert_array_equal(ink,before)


def test_remote_rule_directions_cannot_supply_each_others_grid_evidence():
    ink=np.zeros((400,600),bool)
    for x in (80,400,460,520):ink[20:380,x:x+2]=True
    for y in (80,160,240):ink[y:y+2,20:250]=True
    before=ink.copy()
    removed,details=_long_rule_grid(ink,max_glyph_height=45)
    assert not removed.any() and not details['active']
    np.testing.assert_array_equal(ink,before)


def test_dark_row_of_short_narrow_stems_keeps_original_row_eligibility(monkeypatch):
    image=np.full((220,600),.35,np.float32)
    for x in range(45,555,20):image[85:101,x:x+2]=.05
    before=image.copy()
    quads,details,_=_region_only_detector(monkeypatch,image)
    assert len(quads)==1 and details['status']=='single_row'
    assert np.min(np.asarray(quads)[...,0])<45
    assert np.max(np.asarray(quads)[...,0])>546
    assert not details['grid_ruling']['active']
    np.testing.assert_array_equal(image,before)
