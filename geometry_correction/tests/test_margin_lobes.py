"""Observed terminal objects need native circle evidence, never periodic guesses."""
import json
import numpy as np
from PIL import Image,ImageDraw
import pytest

from geometry_correction.margin_lobes import observed_terminal_lobes


def _fixture(kind='disks'):
    page=Image.new('L',(220,340),235);pen=ImageDraw.Draw(page)
    seeds=[]
    for label,y in enumerate((40,80,120),1):
        pen.ellipse((31,y-9,49,y+9),fill=20)
        seeds.append(dict(label=label,bbox_xyxy=[31,y-9,50,y+10],center=[40,y],height=19,width=19))
    if kind=='disks':
        for x,y in [(40,160),(42,200),(44,240),(46,280)]:pen.ellipse((x-9,y-9,x+9,y+9),fill=20)
    elif kind=='one':pen.ellipse((31,151,49,169),fill=20)
    elif kind in ('stripe','stripe_lines'):pen.rectangle((31,145,49,310),fill=40)
    if kind in ('lines','stripe_lines'):
        for y in (160,200,240,280):pen.line((15,y,200,y),fill=20,width=2)
    if kind in ('C_short','C_weak_body'):
        pen.arc((31,151,49,169),65,295,fill=20,width=4)
        xs=(58,76) if kind=='C_short' else range(58,200,18)
        for x in xs:pen.line([(x,153),(x,167),(x+7,167),(x+7,153)],fill=20 if kind=='C_short' else 221,width=2)
        if kind=='C_weak_body':pen.line((32,160,200,160),fill=221,width=1)
    return np.asarray(page).astype(np.float32)/255,seeds


def test_observed_disks_follow_local_curvature_without_inventing_pixels():
    gray,seeds=_fixture();before=gray.copy();mask,audit=observed_terminal_lobes(gray,seeds,40)
    assert mask.dtype==bool and mask.shape==gray.shape
    assert mask[160,40] and mask[200,42] and mask[240,44]
    assert not mask[:135].any() and not mask[:,70:].any()
    assert len(audit['observed_lobes'])>=2 and audit['authorization']=='whole_candidate_review_only'
    assert audit['whitening_authorized'] is False
    np.testing.assert_array_equal(gray,before);json.dumps(audit,allow_nan=False)


@pytest.mark.parametrize('kind',['stripe','lines','stripe_lines','C_short','C_weak_body','one','none'])
def test_unobserved_or_textlike_terminal_shapes_abstain(kind):
    gray,seeds=_fixture(kind);mask,audit=observed_terminal_lobes(gray,seeds,40)
    assert not mask.any(),kind
    json.dumps(audit,allow_nan=False)


def test_missing_periodic_slot_is_not_filled_or_bridged():
    gray,seeds=_fixture();gray[150:171,30:51]=235/255
    mask,audit=observed_terminal_lobes(gray,seeds,40)
    assert not mask[160,40]
    assert not mask.any(), 'Unobserved first slot cannot launch a guessed chain'


@pytest.mark.parametrize('gray,spacing',[(np.ones((20,20,3)),10),(np.full((20,20),np.nan),10),(np.full((20,20),2.),10),(np.ones((20,20)),0)])
def test_invalid_native_gray_or_calibration_is_refused(gray,spacing):
    _,seeds=_fixture()
    with pytest.raises(ValueError):observed_terminal_lobes(gray,seeds,spacing)


def test_asymmetric_dark_core_uses_complete_observed_rim_not_response_peak():
    gray,seeds=_fixture();yy,xx=np.indices(gray.shape)
    for x,y in [(40,160),(42,200),(44,240),(46,280)]:
        disk=(xx-x)**2+(yy-y)**2<=9**2
        gray[disk&(xx>=x)]=120/255
    mask,audit=observed_terminal_lobes(gray,seeds,40)
    first=audit['observed_lobes'][0]
    assert abs(first['center_xy'][0]-40)<=1 and abs(first['center_xy'][1]-160)<=1
    assert mask[160,48], 'The observed right rim cannot be lost to a dark-core peak bias'
    assert first['observed_dark_bbox_xyxy']==[31,151,50,170]


def test_seed_coordinates_must_belong_to_this_source_frame():
    gray,seeds=_fixture();seeds[0]=dict(seeds[0],bbox_xyxy=[300,31,319,50],center=[309,40])
    with pytest.raises(ValueError):observed_terminal_lobes(gray,seeds,40)
