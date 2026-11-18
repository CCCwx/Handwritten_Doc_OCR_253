from dataclasses import replace
import json

import numpy as np
import pytest

from framework import Pipeline
from framework.io import read_image, write_image
from framework.metrics import image_metrics
from shadow_removal import ShadowConfig, ShadowModule
from shadow_removal.synthetic import ShadowSpec, synthesize


def document(rgb=False):
    image = np.full((180, 300), .94, np.float32)
    for y in (30, 65, 100, 135):
        for x in range(25, 265, 20):
            image[y:y+12, x:x+3] = .18
            image[y+9:y+12, x:x+10] = .18
    return np.stack([image * .97, image, image * .95], -1) if rgb else image


@pytest.mark.parametrize("rgb", [False, True])
@pytest.mark.parametrize("method", ["fixed", "stroke_aware"])
def test_restoration_improves_known_shading_without_input_mutation(rgb, method):
    clean = document(rgb)
    shadow, _, _ = synthesize(clean, ShadowSpec(darkness=.65, softness=.06, gradient=0))
    before = shadow.copy()
    result, artifacts = ShadowModule(ShadowConfig(method=method)).run_with_artifacts(shadow)
    assert result.image.shape == shadow.shape
    assert result.image.dtype == np.float32
    assert np.array_equal(shadow, before)
    assert np.isfinite(result.image).all()
    assert image_metrics(clean, result.image)["psnr_db"] > image_metrics(clean, shadow)["psnr_db"] + 5
    assert artifacts["text_mask"].shape == clean.shape[:2]
    assert result.image[33, 26].mean() < result.image[20, 26].mean() - .25
    json.dumps(result.diagnostics, allow_nan=False)


@pytest.mark.parametrize("level", [0., .01, .6, 1.])
def test_uniform_and_dark_inputs_remain_finite(level):
    result = ShadowModule().run(np.full((40, 50, 3), level, np.float32))
    assert np.isfinite(result.image).all()
    assert np.ptp(result.image) < 1e-5
    if level == 0:
        assert not result.image.any()
        assert result.diagnostics["warnings"]


@pytest.mark.parametrize("bad", [np.zeros((10, 10), np.uint8), np.full((10, 10), np.nan), np.ones((10, 10, 4))])
def test_reject_invalid_images(bad):
    with pytest.raises(ValueError):
        ShadowModule().run(bad)


@pytest.mark.parametrize("values", [{"window": 4}, {"gamma": 0}, {"epsilon": 0}, {"max_gain": .5},
                                         {"smooth_sigma": float("nan")}, {"per_channel": "true"}])
def test_reject_invalid_config(values):
    with pytest.raises(ValueError):
        ShadowConfig(**values)


def test_ablation_flags_and_pipeline():
    config = ShadowConfig(adaptive_window=False, protect_text=False, per_channel=False, gamma=1)
    image = document(True)
    result = ShadowModule(config).run(image)
    assert not result.diagnostics["text_protection_used"]
    assert not result.diagnostics["per_channel_used"]
    assert result.diagnostics["window_px"] == config.window
    output, steps = Pipeline([ShadowModule(config)]).run(image)
    np.testing.assert_array_equal(output, result.image)
    assert steps[0].module == "shadow_removal"


def test_shadow_factors_and_reproducibility():
    image = document()
    spec = ShadowSpec(noise_std=.003)
    a, mask, illumination = synthesize(image, spec)
    b, _, _ = synthesize(image, spec)
    np.testing.assert_array_equal(a, b)
    c, _, _ = synthesize(image, replace(spec, seed=254))
    assert not np.array_equal(a, c)
    hard, hard_mask, _ = synthesize(image, replace(spec, softness=0))
    assert set(np.unique(hard_mask)) == {0., 1.}
    assert np.unique(mask).size > 2
    assert illumination.shape == image.shape


def test_rgb_color_is_preserved_with_channel_reference():
    image = document(True)
    result = ShadowModule().run(image).image
    assert result[10, 10, 1] > result[10, 10, 0] > result[10, 10, 2]


def test_cli_preserves_input_and_previous_results(tmp_path, monkeypatch):
    from shadow_removal.cli import main
    source = tmp_path / "source.png"
    target = tmp_path / "restored.png"
    write_image(source, document(True))
    original = source.read_bytes()
    args = ["deshadow", "restore", "--input", str(source), "--output", str(target), "--artifacts"]
    monkeypatch.setattr("sys.argv", args)
    main()
    assert target.exists() and target.with_suffix(".json").exists()
    assert (tmp_path / "restored_artifacts/gain.npy").exists()
    assert source.read_bytes() == original
    np.testing.assert_array_equal(read_image(target), np.rint(ShadowModule().run(read_image(source)).image * 255) / 255)
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
