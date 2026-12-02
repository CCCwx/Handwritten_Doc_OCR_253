"""Non-quad line support must keep real ink and reject interior shadow regions."""
import numpy as np
from PIL import Image, ImageDraw
import pytest
from scipy import ndimage as ndi
from skimage.transform import resize

from geometry_correction.paper_domain import raster_paper_candidate, candidate_mask, _text_coverage


def scene(*, dim=False):
    page=Image.new('RGB',(420,500),(70,80,100));pen=ImageDraw.Draw(page)
    polygon=[(40,30),(370,40),(390,430),(105,475),(25,420)]
    paper=95 if dim else 230;ink=25 if dim else 40
    pen.polygon(polygon,fill=(paper,paper,paper))
    for y in (120,170,220,270):
        for x in range(90,340,18):
            pen.line([(x,y-7),(x,y+7),(x+6,y+7),(x+6,y-7)],fill=(ink,ink,ink),width=2)
    # A detached narrow first glyph belongs to the sheet, not a fill-ratio veto.
    pen.line([(64,163),(64,177)],fill=(ink,ink,ink),width=2)
    return np.asarray(page,np.float32)/255,polygon


@pytest.mark.parametrize('dim',[False,True])
def test_five_sided_paper_retains_complete_text_and_single_I(dim):
    image,polygon=scene(dim=dim);original=image.copy()
    candidate,audit=raster_paper_candidate(image,padding=6)
    assert candidate is not None,audit
    assert candidate['support_kind']=='raster_domain'
    assert len(candidate['support_polygon_xy'])>=5
    mask=candidate_mask(image.shape[:2],candidate)
    assert mask[170,64] and mask[120,90] and mask[270,338]
    assert not mask[5,210] and not mask[490,210]
    assert audit['text_coverage']['passed']
    np.testing.assert_array_equal(image,original)


def test_mask_provenance_resizes_in_pixel_center_frame_without_quad_alias():
    image,_=scene();candidate,audit=raster_paper_candidate(image,padding=6)
    assert 'corners_xy' not in candidate
    mask=candidate_mask((333,280),candidate)
    native=candidate_mask(image.shape[:2],candidate)
    expected=resize(native,(333,280),order=0,anti_aliasing=False,preserve_range=True).astype(bool)
    np.testing.assert_array_equal(mask,expected)
    assert candidate['raster_mask_rle']['shape']==list(image.shape[:2])


def text_page():
    image=np.full((220,320),.8,np.float32)
    for y in (45,95,145):
        for x in range(35,280,18):
            image[y:y+14,x:x+2]=.18
            image[y+12:y+14,x:x+7]=.18
    return image


@pytest.mark.parametrize('mode',['whole_upper_row','half_words','single_glyph_prefix'])
def test_stable_interior_shadow_support_cannot_pass_by_majority_rows(mode):
    gray=text_page();mask=np.ones(gray.shape,bool)
    if mode=='whole_upper_row':mask[:75]=False
    elif mode=='half_words':mask[:,:155]=False
    else:
        gray[98:111,18:20]=.22
        mask[:, :25]=False
    audit,_=_text_coverage(gray,mask,padding=1)
    assert not audit['passed'],audit
    assert audit['conflicting_chains'] or audit.get('conflicting_prefix_components')


def test_no_text_or_no_boundary_abstains():
    for image in [np.ones((200,250,3),np.float32)*.8,np.zeros((200,250,3),np.float32)]:
        candidate,audit=raster_paper_candidate(image,padding=4)
        assert candidate is None


def test_candidate_mask_rejects_malformed_rle():
    with pytest.raises(ValueError):candidate_mask((30,40),{'raster_mask_rle':{'shape':[20,20],'runs':[[399,1]]}})


@pytest.mark.parametrize('mode',['upper_row','prefix'])
def test_low_contrast_text_above_detector_floor_blocks_an_internal_domain(mode):
    gray=text_page();mask=np.ones(gray.shape,bool)
    if mode=='upper_row':
        gray[40:65]=.8
        for x in range(35,280,18):
            gray[45:59,x:x+2]=.745
            gray[57:59,x:x+7]=.745
        mask[:75]=False
    else:
        gray[98:111,18:20]=.745
        mask[:,:25]=False
    audit,_=_text_coverage(gray,mask,padding=1)
    assert not audit['passed']
    assert any(r['evidence']=='compact_median_residual_04' and r['pixels_beyond_padding'] for r in audit['chain_reviews'])


def test_raster_support_integrates_without_modifying_source_pixels():
    from geometry_correction.text_region import page_support
    image,_=scene();before=image.copy()
    support,audit=page_support(image)
    assert audit['status']=='paper_supported' and audit.get('support_kind')=='raster_domain'
    assert support[170,64] and not support[5,210]
    np.testing.assert_array_equal(image,before)


def test_existing_quad_path_does_not_invoke_new_raster_fallback(monkeypatch):
    from geometry_correction import text_region
    image=np.full((300,300,3),.2,np.float32);image[30:270,40:260]=.9
    def unexpected(*args,**kwargs):raise AssertionError('Quad path should not use raster fallback')
    monkeypatch.setattr(text_region,'raster_paper_candidate',unexpected)
    mask,audit=text_region.page_support(image)
    assert audit['status']=='paper_supported' and 'raster_mask_rle' not in audit['selected']


def test_nonquad_hole_margin_never_indexes_polygon_as_four_corners():
    from geometry_correction.row_cleanup import _edge_distance
    candidate={'support_kind':'raster_domain','support_polygon_xy':[[30,20],[250,40],[270,260],[100,280],[20,250]],
               'verified_margin_edges':[{'points_xy':[[30,20],[20,250]],'side':0},
                                        {'points_xy':[[250,40],[270,260]],'side':1}]}
    distance,side=_edge_distance((40,100),[candidate],(300,300))
    assert side==0 and distance<15
    candidate['verified_margin_edges']=[]
    assert _edge_distance((40,100),[candidate],(300,300)) is None


def test_raster_weak_prefix_protection_also_vetoes_later_gutter_slice():
    from geometry_correction.paper_domain import _rle
    from geometry_correction.row_cleanup import clean_crops
    image=np.full((220,420),.2,np.float32);image[20:200,68:390]=.8
    rows=[];guides=[];crops=[];boxes=[]
    for y in (60,100,140):
        for x in range(110,340,18):
            image[y:y+14,x:x+2]=.18;image[y+12:y+14,x:x+7]=.18
        image[y+1:y+14,75:77]=.745
        quad=[[60,y-5],[355,y-5],[355,y+20],[60,y+20]];guides.append(quad)
        rows.append({'glyph_chain_support':[{'kept':True,'x0':110,'x1':333,'ink_pixels':500}], 'source_quad':quad})
        boxes.append({'bbox_xyxy':[20,y-5,355,y+20]})
    mask=np.zeros(image.shape,bool);mask[20:200,80:390]=True
    coverage,protection=_text_coverage(image,mask,padding=6)
    assert coverage['passed'] and protection[61:74,75:77].all()
    candidate={'support_kind':'raster_domain','raster_mask_rle':_rle(mask),
               'crossing_text_protection_rle':_rle(protection),'safe_padding_source_px':6,
               'verified_margin_edges':[],'full_text_coverage':coverage}
    detector={'typical_component_height':14,'analysis_shape':list(image.shape),'contrast_threshold':.12,
              'rows':rows,'background_row_review':{'confident_page_support':True,'confident_row_agreement':True,
                                                   'paper_candidates':[candidate]}}
    for b in boxes:
        x0,y0,x1,y1=b['bbox_xyxy'];crops.append(image[y0:y1,x0:x1].copy())
    result,audit,_=clean_crops(image,np.asarray(guides,float),crops,{'lines':boxes,'component_ownership':[]},detector)
    for old,new,row in zip(crops,result,audit['lines']):
        assert row['left_trim_px']==0 and row['gutter_slice']['reason']=='protected_crossing_or_split_prefix'
        np.testing.assert_array_equal(old[6:19,55:57],new[6:19,55:57])


@pytest.mark.parametrize('height',[6,8,14,20])
def test_short_faint_row_at_another_font_size_still_vetoes_domain(height):
    gray=text_page();gray[40:72]=.8
    for x in range(35,35+6*(height+4),height+4):
        gray[45:45+height,x:x+2]=.745
        gray[43+height:45+height,x:x+max(4,height//2)]=.745
    mask=np.ones(gray.shape,bool);mask[:75]=False
    audit,_=_text_coverage(gray,mask,padding=1)
    assert not audit['passed'],audit


def test_very_short_weak_I_prefix_is_protected_by_its_nearby_body_chain():
    gray=text_page();gray[98:104,18:20]=.745
    mask=np.ones(gray.shape,bool);mask[:,:25]=False
    audit,_=_text_coverage(gray,mask,padding=1)
    assert not audit['passed']


def test_same_physical_boundary_at_two_scales_cannot_supply_two_edges(monkeypatch):
    from geometry_correction import paper_domain
    image=np.full((300,420,3),.2,np.float32);image[:,130:]=.8
    for y in (90,140,190):
        for x in range(160,370,18):
            image[y:y+14,x:x+2]=.15;image[y+12:y+14,x:x+7]=.15
    known_region=np.zeros(image.shape[:2],bool);known_region[:,130:]=True
    monkeypatch.setattr(paper_domain.segmentation,'watershed',
                        lambda gradient,markers:np.where(known_region,2,1))
    candidate,audit=raster_paper_candidate(image,padding=6)
    assert candidate is None and audit['reason']=='insufficient_visible_boundary',audit


def test_bounded_component_touching_padded_domain_is_kept_whole_without_recursive_growth():
    gray=text_page();mask=np.ones(gray.shape,bool);mask[:,:40]=False
    audit,protection=_text_coverage(gray,mask,padding=1)
    assert audit['passed'] and audit['complete_crossing_component_extensions']
    assert protection[45:59,35:37].all()


def test_seed_on_background_does_not_certify_an_offset_page():
    image=np.full((500,420,3),.2,np.float32);image[285:480,45:375]=.85
    for y in (320,360,400):
        for x in range(85,340,18):
            image[y:y+14,x:x+2]=.15;image[y+12:y+14,x:x+7]=.15
    candidate,audit=raster_paper_candidate(image,padding=6)
    assert candidate is None,audit


def test_internal_stable_bright_patch_cannot_delete_a_faint_upper_row():
    gray=text_page();gray[:75]=.4
    for x in range(35,280,18):
        gray[45:59,x:x+2]=.345;gray[57:59,x:x+7]=.345
    gray[75:190,80:260]=np.maximum(gray[75:190,80:260],.9)
    candidate,audit=raster_paper_candidate(gray,padding=4)
    if candidate is not None:
        paper=candidate_mask(gray.shape,candidate)
        protected=candidate_mask(gray.shape,{'raster_mask_rle':candidate['crossing_text_protection_rle']})
        allowed=(ndi.distance_transform_edt(~paper)<=4)|protected
        assert allowed[45:59,35:37].all()


@pytest.mark.parametrize('rule',[False,True])
def test_weak_upper_row_remains_a_veto_when_light_ruling_connects_to_frame(rule):
    gray=text_page();gray[40:75]=.8
    for x in range(35,280,18):
        gray[45:59,x:x+2]=.745;gray[57:59,x:x+7]=.745
    if rule:gray[58,:]=np.minimum(gray[58,:],.775)
    mask=np.ones(gray.shape,bool);mask[:75]=False
    audit,_=_text_coverage(gray,mask,padding=1)
    assert not audit['passed'],audit
    assert any(r['evidence']=='compact_median_residual_04' and r['pixels_beyond_padding'] for r in audit['chain_reviews'])


def _disagreeing_regions(monkeypatch,image,polygon):
    from geometry_correction import paper_domain
    canvas=Image.new('1',(image.shape[1],image.shape[0]));ImageDraw.Draw(canvas).polygon(polygon,fill=1)
    whole=np.asarray(canvas,bool);partial=whole.copy();partial[:image.shape[0]//2]=False
    masks=iter((partial,whole))
    monkeypatch.setattr(paper_domain.segmentation,'watershed',lambda gradient,markers:np.where(next(masks),2,1))
    return whole


def test_scale_disagreement_keeps_only_bounded_candidate_review_evidence(monkeypatch):
    image,polygon=scene();before=image.copy();whole=_disagreeing_regions(monkeypatch,image,polygon)
    candidate,audit=raster_paper_candidate(image,padding=6)
    assert candidate is None and audit['reason']=='scale_disagreement'
    local=audit['local_exterior_evidence']
    assert local['authorization']=='whole_candidate_review_only'
    assert local['full_text_coverage']['passed']
    exterior=candidate_mask(image.shape[:2],{'raster_mask_rle':local['certified_exterior_rle']})
    assert exterior[20,210] and not exterior[2,418] and not exterior[170,64]
    assert not np.any(exterior&whole)
    assert 'support_polygon_xy' not in local and 'corners_xy' not in local
    np.testing.assert_array_equal(image,before)


def test_local_exterior_keeps_unassociated_faint_single_I_veto(monkeypatch):
    image,polygon=scene();image[15:23,208:210]=image[15:23,208:210]-.055
    _disagreeing_regions(monkeypatch,image,polygon)
    _,audit=raster_paper_candidate(image,padding=6)
    local=audit['local_exterior_evidence']
    veto=candidate_mask(image.shape[:2],{'raster_mask_rle':local['independent_compact_text_veto_rle']})
    assert veto[15:23,208:210].all()
    assert any(r['protected'] for r in local['compact_component_reviews'])


@pytest.mark.parametrize('contrast',[.045,.055,.075])
def test_local_unassociated_weak_I_on_frame_connected_rule_is_not_texture(monkeypatch,contrast):
    image,polygon=scene();image[15:23,208:210]-=contrast;image[19:20]-=.025
    _disagreeing_regions(monkeypatch,image,polygon)
    _,audit=raster_paper_candidate(image,padding=6)
    local=audit['local_exterior_evidence']
    veto=candidate_mask(image.shape[:2],{'raster_mask_rle':local['independent_compact_text_veto_rle']})
    assert veto[15:23,208:210].all()


@pytest.mark.parametrize('excluded',['whole_faint_upper_row','weak_prefix'])
def test_disagreeing_bad_seeds_cannot_authorize_exterior_over_real_weak_ink(monkeypatch,excluded):
    from geometry_correction import paper_domain
    image,polygon=scene();canvas=Image.new('1',(420,500));ImageDraw.Draw(canvas).polygon(polygon,fill=1)
    whole=np.asarray(canvas,bool).copy()
    if excluded=='whole_faint_upper_row':
        for x in range(90,220,18):
            image[65:79,x:x+2]=230/255-.055
            image[77:79,x:x+7]=230/255-.055
        whole[:95]=False
    else:
        image[163:178,64:66]=230/255-.055
        whole[:,:80]=False
    partial=whole.copy();partial[:250]=False;masks=iter((partial,whole))
    monkeypatch.setattr(paper_domain.segmentation,'watershed',lambda gradient,markers:np.where(next(masks),2,1))
    candidate,audit=raster_paper_candidate(image,padding=1)
    assert candidate is None and 'local_exterior_evidence' not in audit
    assert audit['local_exterior_review']['reason']=='independent_text_conflict'


def test_local_broad_step_refines_primary_edge_without_following_a_printed_rule():
    from geometry_correction.paper_domain import _local_margin_lines,independent_text_evidence
    gray=np.full((500,420),.3);gray[100:450,40:380]=.85
    for y in (160,220,280):
        for x in range(80,340,18):
            gray[y:y+14,x:x+2]=.2;gray[y+12:y+14,x:x+7]=.2
    gray[125:126,40:380]=.2
    chains,_=independent_text_evidence(gray)
    boundary,outside,reviews=_local_margin_lines(gray,[(np.array([40.,80.]),np.array([380.,110.]))],chains,6)
    good=[r for r in reviews if r['accepted']]
    assert good and all(abs(p[1]-100)<3 for p in good[0]['edge_xy'])
    assert boundary[100,210] and outside[70,210] and not outside[160,210]
    # The internal ruling has no broad two-sided step near its own neighborhood.
    _,_,rules=_local_margin_lines(gray,[(np.array([40.,125.]),np.array([380.,125.]))],chains,1)
    assert not any(r['accepted'] and abs(np.mean(np.asarray(r['edge_xy'])[:,1])-125)<3 for r in rules)
