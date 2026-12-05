# Geometry correction for photographed handwriting

This module detects a page boundary, estimates a homography and reads individual lines from the corrected page. The evaluation also compares these steps with a learned DocRes dewarper. The implementation assumes one roughly upright, predominantly planar page with a single column of handwriting.

The final six-branch study used seven physical pages. On 14 extension photographs, the lowest character error rate was 1.81% for geometry → shadow removal → deblurring, compared with 2.62% for raw input and 5.57% for geometry → deblurring → shadow removal. Geometry skipped the page warp on all 14 photographs. The result therefore also reflects the line detector, sampler and restoration order. [Final results, failure examples and scoring records](CROSS_PAGE_V10_RESULTS.md)

## Run on one photograph

Run these commands from the repository root with the selected photograph available as a JPEG. The classical pipeline requires no model weights. A sparse checkout or Git LFS pointer alone does not include the photo pixels. [Data access](../DATA_ACCESS.md)

```sh
python -m pip install -e .
python -m geometry_correction restore \
  --input data/geometry_capture_pilot/charles-g01/retakes/clear_v2.jpg \
  --output outputs/geometry-demo/page.png \
  --config geometry_correction/configs/confidence_guided.json --artifacts
python -m geometry_correction smoke --output outputs/geometry-smoke-new
```

The complete Geometry test suite also exercises the optional DocRes CPU path. Install the research and test dependencies with `python -m pip install -e '.[dev,research]'`, then run `python -m pytest geometry_correction/tests -q`. Model-independent test fixtures suffice for this command.

Use a new output name each time. The restore command saves the image, a JSON diagnostic record and optional overlays, edges and validity mask. Pass the width-to-height ratio as a **decimal value** only when the paper dimensions are known (for portrait A4, `--aspect-ratio 0.7070707071`). Otherwise the program estimates a ratio from opposite projected edges. A homography cannot flatten a curled sheet.

## Python interface

```python
from framework import Pipeline
from framework.io import read_image
from geometry_correction import GeometryConfig, GeometryModule, map_points

image = read_image("data/geometry_capture_pilot/charles-g01/retakes/clear_v2.jpg")
module = GeometryModule(GeometryConfig())
result, artifacts = module.run_with_artifacts(image)
output, steps = Pipeline([module]).run(image)
# Given text_polygon in input pixel coordinates:
# corrected_polygon = map_points(text_polygon, result.diagnostics["H_input_to_output"])
```

Coordinates are EXIF-oriented pixel centers in `(x, y)` order. The forward matrix maps input to output. Inputs are grayscale or RGB float32 in [0, 1]. A rejected boundary returns `status=skipped`, an identity matrix and a copy of the input. Set `on_failure="raise"` to require a boundary. Read the status before interpreting the output as a corrected page.

| Mode | Method |
| --- | --- |
| `none` | Keeps the input and returns the identity transform. |
| `contour` | Fits a four-sided polygon to the largest dilated Canny contour using a fixed 2% perimeter tolerance. |
| `confidence_guided` | Tests multiple contours, approximation scales and seeded paper regions. Checks edge support, candidate geometry, paper texture and nearby ink. Can fall back to Hough lines and RANSAC. |
| `no_fallback` | Uses the same confidence-guided detector with the Hough fallback disabled. Region candidates remain enabled. |

The confidence heuristic weighs boundary support (0.70), area (0.15) and a broad angle check (0.15). It has no probability or camera-angle calibration. A desk edge or shadow may resemble a paper boundary. Diagnostics record which candidates were rejected and why.

## Data and evaluation

A manifest stores unique sample and page IDs, input paths relative to the manifest and the page-level split. Keep repeat photographs and derived images from one sheet in the same split. Supply measured corner coordinates only when visible. For supervised line diagnostics, add verified transcripts and one four-point polygon per physical line. [Pilot data and annotation conventions](COLLECTION.md)

With the photographs available locally, this command reads the 11-capture pilot manifest and evaluates the four captures in its original g03 test split. Relative input paths resolve from the manifest directory on any machine. This runs the current detector at native input resolution and evaluates the supplied line polygons; reproducing the historical 1,280-pixel study requires its prepared frames and frozen implementation.

```sh
python -m geometry_correction benchmark \
  --manifest data/geometry_capture_pilot/manifest.main.json \
  --output outputs/geometry-pilot-test-new --split test
```

The synthetic benchmark tests controlled projective transforms and negative cases. Pixel metrics need a registered reference on the same canvas and valid support. Real photographs use page-level OCR and geometric diagnostics.

```sh
python -m geometry_correction synthesize \
  --manifest path/to/clean.json --output outputs/geometry-synthetic-new --long-side 600
python -m geometry_correction benchmark \
  --manifest outputs/geometry-synthetic-new/manifest.json \
  --output outputs/geometry-benchmark-new --split tuning --long-side 600
```

For the optional fixed-polygon OCR benchmark, add `--ocr-path path/to/local/trocr` to the benchmark command. Install the OCR dependencies and provide the model files locally. Automatic page OCR uses a separate protocol. It keeps every detected row, including background rows, and scores the full reference when the method misses a line or produces no rows.

## Line extraction and DocRes

`line_sampling.sample_body` combines the native-to-prepared resize, page homography, sampling density and body translation into one resampling operation. The default caps the native/prepared density ratio at four. `line_extraction.isolate_lines` follows ordered ink ridges inside the guides and separates neighboring rows using the image. Native sampling can change both resolution and the image-derived isolation mask.

The V4 automatic detector received the full page without a row count, transcript or annotated box. Later experiments added text-region constraints, curved guides, leading-word recovery and paper-margin checks. The six branches share the row extractor and fixed TrOCR decoder. [Combination methods](../framework/COMBINATION_STUDY.md) · [Combination experiments](../framework/COMBINATION_RESULTS.md)

`docres_geometry.DocResGeometry` uses fixed DocRes and MBD checkpoints and returns a dense output-to-input coordinate field. Downstream steps that need coordinates must sample this field. The CPU comparison applied the same dense sampler to every method. The upstream linear-interpolated preview served as a separate preprocessing/postprocessing check. [DocRes comparison and reproduction](RESULTS_V5.md)

## Experiment records

| Study | Question |
| --- | --- |
| [V1](RESULTS.md) and [V2](RESULTS_V2.md) | Does the detector locate complete pages under perspective? What does that change for line OCR? |
| [V3](RESULTS_V3.md) and [V4](RESULTS_V4.md) | How do native sampling, row isolation and automatic proposals affect recognition? |
| [V5](RESULTS_V5.md) | How does DocRes compare with the classical approaches under one sampling protocol? |
| [V7](CROSS_PAGE_V7_RESULTS.md) | What fails on four pages previously unseen by Geometry? |
| [V8](CROSS_PAGE_V8_RESULTS.md) and [V9](CROSS_PAGE_V9_RESULTS.md) | How do shadow rejection, dark strokes, line starts and paper margins affect all six branches? |
| [V10](CROSS_PAGE_V10_RESULTS.md) | Does the revised paper-corner and hole handling improve recognition on the same pages? |

The version labels identify study protocols. V7 was the first Geometry evaluation on the four extension pages. They became development data for V8–V10. The original three pages also contributed the three semi-synthetic variants. [Numerical verification history](VALIDATION.md)
