import numpy as np
import pytest

from framework import Pipeline, RestorationResult
from deblurring import DeblurConfig, DeblurModule


def test_module_integrates_through_public_contract():
    image = np.ones((32, 48, 3), np.float32)*.8
    output, steps = Pipeline([DeblurModule(DeblurConfig(method="rl", sigma=1))]).run(image)
    assert output.shape == image.shape
    assert len(steps) == 1 and steps[0].module == "deblurring"
    assert np.max(np.abs(output-image)) < .001


def test_pipeline_order_and_empty_identity():
    class Multiply:
        def run(self, image):
            return RestorationResult(image*.5, "multiply", "test", 0)
    class Offset:
        def run(self, image):
            return RestorationResult(image+.1, "offset", "test", 0)
    image = np.ones((8, 8), np.float32)*.6
    a, _ = Pipeline([Multiply(), Offset()]).run(image)
    b, _ = Pipeline([Offset(), Multiply()]).run(image)
    assert float(a.mean()) == pytest.approx(.4)
    assert float(b.mean()) == pytest.approx(.35)
    identity, steps = Pipeline([]).run(image)
    assert np.array_equal(identity, image) and steps == []
