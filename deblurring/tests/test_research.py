import numpy as np
import pytest
from scipy import ndimage

from deblurring import DeblurConfig,DeblurModule
from deblurring.estimation import estimate_motion_blur
from deblurring.models import normalize_text,recognition_metrics
from deblurring.preparation import deskew,line_boxes
from deblurring.psf import blur_image,motion_psf,gaussian_psf


@pytest.mark.parametrize('length,angle',[(5,0),(9,40),(13,80)])
def test_spectral_zero_estimator_on_known_motion(length,angle):
    image=np.random.default_rng(253).random((256,384),dtype=np.float32)
    observed=blur_image(image,motion_psf(length,angle))
    result=estimate_motion_blur(observed)
    assert result['length']==length
    assert result['angle']==angle
    assert result['spectral_score']>.5


def test_auto_psf_uses_observation_instead_of_labels():
    image=np.random.default_rng(253).random((192,256),dtype=np.float32)
    observed=blur_image(image,motion_psf(9,40))
    config=DeblurConfig(psf_kind='auto',iterations=5,tv_weight=0)
    result=DeblurModule(config).run(observed)
    assert result.diagnostics['selected_psf_kind']=='motion'
    assert result.diagnostics['motion_length']==9
    assert result.diagnostics['motion_angle']==40
    gaussian=DeblurModule(config).run(blur_image(image,gaussian_psf(1.4)))
    assert gaussian.diagnostics['selected_psf_kind']=='gaussian'


def test_tiled_restoration_covers_edges_and_preserves_constant_rgb():
    image=np.ones((95,137,3),np.float32)*np.array([.7,.8,.9],np.float32)
    original=image.copy()
    result=DeblurModule(DeblurConfig(method='rl',sigma=1,iterations=5,tile_size=64,tile_overlap=16)).run(image)
    assert result.image.shape==image.shape
    assert np.isfinite(result.image).all()
    assert np.max(np.abs(result.image-image))<.001
    assert np.array_equal(image,original)
    assert len(result.diagnostics['tiles'])>1


def test_deskew_and_line_boxes_on_separated_synthetic_strokes():
    image=np.full((330,600),.8,np.float32)
    for y in range(35,275,30):
        for x in range(45,550,25):
            image[y:y+14,x:x+4]=.1
            image[y+10:y+14,x:x+15]=.1
    skewed=ndimage.rotate(image,-2,reshape=False,cval=.8)
    corrected,angle=deskew(skewed)
    boxes,metadata=line_boxes(corrected,expected=8)
    assert abs(angle-2)<.5
    assert len(boxes)==8
    assert all(0<=x0<x1<=600 and 0<=y0<y1<=330 for x0,y0,x1,y1 in boxes)


def test_recognition_normalization_and_error_counts():
    pytest.importorskip('jiwer')
    assert normalize_text('  Clear,  TEXT! 9:15 ')=='clear text 915'
    exact=recognition_metrics(['A thin line.'],['a thin line'])
    assert exact['cer']==0 and exact['wer']==0
    assert exact['raw_cer']>0
    empty=recognition_metrics(['a thin line'],[''])
    assert empty['char_errors']==len('a thin line')
    assert empty['cer']==1 and empty['wer']==1
