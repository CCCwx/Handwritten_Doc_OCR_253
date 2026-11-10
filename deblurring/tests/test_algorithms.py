import numpy as np
import pytest

from deblurring import DeblurConfig, DeblurModule, restore
from deblurring.estimation import estimate_gaussian_blur
from deblurring.experiments import image_metrics
from deblurring.psf import blur_image, gaussian_psf, motion_psf, validate_psf
from deblurring.solvers import _tv_divergence


@pytest.mark.parametrize("kernel", [gaussian_psf(1.2), motion_psf(7, 0), motion_psf(7, 45), motion_psf(1, 90)])
def test_psfs_normalized_centered_and_preserve_white(kernel):
    assert kernel.sum() == pytest.approx(1)
    assert np.all(kernel >= 0)
    y, x = np.indices(kernel.shape)
    assert (kernel*y).sum() == pytest.approx((kernel.shape[0]-1)/2, abs=1e-8)
    assert (kernel*x).sum() == pytest.approx((kernel.shape[1]-1)/2, abs=1e-8)
    assert np.allclose(blur_image(np.ones((48, 48), np.float32), kernel), 1)


@pytest.mark.parametrize("bad", [np.zeros((3, 3)), np.ones((2, 3)), np.array([[np.nan]]), np.array([[-1.]])])
def test_invalid_psf_rejected(bad):
    with pytest.raises(ValueError):
        validate_psf(bad)


@pytest.mark.parametrize("method", ["rl", "wiener", "rl_tv", "adaptive_rl"])
def test_known_psf_recovers_synthetic_strokes(method, stroke_image):
    psf = gaussian_psf(1.2)
    observed = blur_image(stroke_image, psf)
    original = observed.copy()
    result = DeblurModule(DeblurConfig(method=method, sigma=1.2, iterations=20)).run(observed)
    assert image_metrics(stroke_image, result.image)["psnr_db"] > image_metrics(stroke_image, observed)["psnr_db"] + 1
    assert result.image.shape == observed.shape
    assert result.image.dtype == np.float32
    assert np.isfinite(result.image).all()
    assert 0 <= result.image.min() <= result.image.max() <= 1
    assert np.array_equal(original, observed)


def test_motion_oracle_restores_and_preserves_rgb_channels(stroke_image):
    rgb = np.stack([stroke_image, np.ones_like(stroke_image)*.7, np.ones_like(stroke_image)*.9], axis=-1)
    psf = motion_psf(7, 25)
    observed = blur_image(rgb, psf)
    result = DeblurModule(DeblurConfig(method="rl", iterations=25), psf=psf).run(observed)
    assert result.image.shape == rgb.shape
    assert image_metrics(rgb, result.image)["psnr_db"] > image_metrics(rgb, observed)["psnr_db"]
    assert np.max(np.abs(result.image[20:-20, 20:-20, 1] - .7)) < .001


def test_zero_tv_matches_fixed_rl_initialization_and_updates(stroke_image):
    observed = blur_image(stroke_image, gaussian_psf(1.2))
    baseline = restore(observed, DeblurConfig(method="rl", sigma=1.2, iterations=15))
    zero_tv = restore(observed, DeblurConfig(method="rl_tv", sigma=1.2, iterations=15, tv_weight=0))
    assert np.max(np.abs(baseline-zero_tv)) < 1e-6


def test_adaptive_stops_on_constant_without_inventing_detail():
    image = np.ones((48, 64), np.float32)*.8
    result = DeblurModule().run(image)
    assert result.diagnostics["analysis"]["edge_samples"] == 0
    assert result.diagnostics["iterations_run"] < 30
    assert result.diagnostics["stop_reason"] == "residual_plateau"
    assert np.max(np.abs(result.image-image)) < .001


def test_gaussian_edge_estimator_tracks_increasing_blur():
    step = np.zeros((96, 128), np.float32)
    step[:, 64:] = 1
    estimates = [estimate_gaussian_blur(blur_image(step, gaussian_psf(s)))["sigma"] for s in [.7, 1.2, 2]]
    assert estimates[0] < estimates[1] < estimates[2]
    assert abs(estimates[1]-1.2) < .5


def test_tv_divergence_is_negative_gradient_of_tv():
    rng = np.random.default_rng(253)
    image, direction = rng.normal(size=(8, 9)), rng.normal(size=(8, 9))
    def tv(x):
        dx, dy = np.zeros_like(x), np.zeros_like(x)
        dx[:, :-1], dy[:-1] = np.diff(x, axis=1), np.diff(x, axis=0)
        return np.sqrt(dx**2 + dy**2 + 1e-6).sum()
    delta = 1e-5
    numeric = (tv(image + delta*direction)-tv(image-delta*direction))/(2*delta)
    assert numeric == pytest.approx(float(np.sum(-_tv_divergence(image)*direction)), rel=1e-5)


@pytest.mark.parametrize("bad", [np.ones((16, 16), dtype=np.uint8), np.ones((16, 16))*255,
                                 np.full((16, 16), np.nan), np.ones((16, 16, 4))])
def test_public_api_rejects_ambiguous_input(bad):
    with pytest.raises(ValueError):
        restore(bad)


def test_fixed_rl_requires_explicit_psf(stroke_image):
    with pytest.raises(ValueError, match="require sigma"):
        DeblurModule(DeblurConfig(method="rl")).run(stroke_image)


def test_docres_missing_dependencies_does_not_fall_back(stroke_image):
    with pytest.raises(ValueError, match="requires docres"):
        DeblurModule(DeblurConfig(method="docres")).run(stroke_image)
