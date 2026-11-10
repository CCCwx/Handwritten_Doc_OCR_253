"""Test the subprocess protocol with a dummy CLI, not the neural model."""

import sys

import numpy as np
import pytest

from deblurring import DeblurConfig, DeblurModule


def test_docres_adapter_protocol_with_dummy_backend(tmp_path, stroke_image):
    repository = tmp_path / "dummy repo with spaces"
    repository.mkdir()
    (repository / "inference.py").write_text('''
import argparse
from pathlib import Path
from PIL import Image
p = argparse.ArgumentParser()
for option in ['model_path', 'im_path', 'out_folder', 'task', 'save_dtsprompt']:
    p.add_argument('--' + option, required=True)
args = p.parse_args()
assert args.task == 'deblurring'
assert Path(args.model_path).read_bytes() == b'dummy-not-model-weights'
with Image.open(args.im_path) as source:
    source.save(Path(args.out_folder) / 'input_deblurring.png')
''', encoding="utf-8")
    checkpoint = tmp_path / "dummy weights.pkl"
    checkpoint.write_bytes(b"dummy-not-model-weights")
    config = DeblurConfig(method="docres", docres_repo=str(repository), docres_python=sys.executable,
                         docres_weights=str(checkpoint))
    result = DeblurModule(config).run(stroke_image)
    assert result.image.shape == stroke_image.shape
    assert np.max(np.abs(result.image-stroke_image)) <= 1/255
    assert result.diagnostics["task"] == "deblurring"


def test_docres_backend_failure_is_reported(tmp_path, stroke_image):
    (tmp_path/"inference.py").write_text("raise RuntimeError('dummy failure')", encoding="utf-8")
    checkpoint = tmp_path/"weights.pkl"
    checkpoint.write_bytes(b"dummy")
    config = DeblurConfig(method="docres", docres_repo=str(tmp_path), docres_python=sys.executable,
                         docres_weights=str(checkpoint))
    with pytest.raises(RuntimeError, match="dummy failure"):
        DeblurModule(config).run(stroke_image)
