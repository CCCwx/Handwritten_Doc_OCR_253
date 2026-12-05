# Restoration framework

The framework passes images between the Geometry, Shadow Removal and Deblurring modules and provides shared image I/O, OCR and scoring. The study runner compares module orders on whole handwritten pages. [Six-branch results](COMBINATION_RESULTS.md) · [Study protocol](COMBINATION_STUDY.md) · [Later cross-page Geometry results](../geometry_correction/CROSS_PAGE_V10_RESULTS.md)

## Run a pipeline

```python
from deblurring import DeblurConfig, DeblurModule
from framework import Pipeline
from framework.io import read_image

image = read_image("page.jpg")
pipeline = Pipeline([DeblurModule(DeblurConfig(method="rl", sigma=1.2))])
restored_image, steps = pipeline.run(image)
```

Supply the modules in execution order. Each step returns a `RestorationResult` with the output image, module, method, elapsed time in milliseconds and diagnostics. An empty pipeline preserves the input.

- Inputs are finite floating-point grayscale arrays (`H × W`) or RGB arrays (`H × W × 3`) in [0, 1]. The framework uses float32 internally. `read_image` handles EXIF orientation and composites transparency onto white.
- Modules leave their input unchanged. Deblurring preserves spatial dimensions. Geometry can change dimensions and records its input-to-output map, inverse and valid region. An optional mask identifies valid output pixels. A geometry status of `skipped` means the input was retained because the boundary estimate was unreliable. Set `on_failure="raise"` when a failed estimate should stop processing.
- `framework.ocr` runs the fixed TrOCR recognizer and scores text. `framework.metrics` compares spatially aligned images. `framework.segmentation` provides projection-based line boxes. The whole-page study uses the Geometry line extractor inside `combination_study`, independently of the general pipeline.

From the repository root, use `python -m pytest framework/tests` to exercise the framework with the project dependencies installed.
