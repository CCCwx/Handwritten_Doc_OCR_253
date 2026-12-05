# Reproducing the deblurring study

The pilot contains three pages, eight reviewed lines per page, 21 real photographs and 18 synthetic variants. Pages 1 and 2 were used to select parameters. Page 3 was held out. See [archived scores](RESULTS.md) and [data access](../DATA_ACCESS.md).

## Environment and inputs

Use the research dependencies specified in the root project. The recorded run used Python 3.13.7 on Windows, PyTorch 2.9.1+cu128, torchvision 0.24.1 and an RTX 5060 Laptop GPU (8 GiB). The upstream source is vendored at `external/DocRes`. The study uses the DocRes and TrOCR checkpoints. For an exact model replay, the following command verifies and restores files listed in the pinned model manifest.

```shell
python -m pip install -e ".[dev,research]"
python -m deblurring.setup_models --sources weights/model_sources.json --output weights
```

The mirror revision and SHA-256 identify the DocRes checkpoint. Independent byte equivalence to the original OneDrive file was unverified. The Microsoft TrOCR checkpoint uses FP32 greedy decoding, one beam, up to 96 new tokens, and no fine-tuning. A pooler initialization warning does not affect recognition, which consumes sequence hidden states.

The capture manifest uses the original `clear.jpg` filenames. Transcripts and reading order were reviewed against the handwriting in [annotations/pilot.json](annotations/pilot.json). The second page was written in ink. Preparation applies the same orientation, grayscale conversion, scaling, small deskew and text crop to every method. Each input has shared fixed line boxes, sometimes obtained with a known-line-count fallback.

## Running the study

Run from the repository root. The PowerShell runner invokes the project virtual environment and the phases below in order. Use a fresh output directory for a new experiment.

```powershell
.\deblurring\run_study.ps1 -OutputDirectory outputs/deblur-rerun
```

The corresponding Python entry points are:

```shell
python -m deblurring.preparation --root data/deblur_capture_pilot --output outputs/deblur-rerun/prepared --annotations deblurring/annotations/pilot.json --width 1280
python -m deblurring.study samples --output outputs/deblur-rerun
python -m deblurring.study tune --output outputs/deblur-rerun
python -m deblurring.study restore --output outputs/deblur-rerun --split tuning
python -m deblurring.study evaluate --output outputs/deblur-rerun --split tuning
python -m deblurring.study select --output outputs/deblur-rerun
python -m deblurring.study restore --output outputs/deblur-rerun --split test
python -m deblurring.study evaluate --output outputs/deblur-rerun --split test
python -m deblurring.report --root outputs/deblur-rerun
```

Each page contributes three Gaussian conditions (σ of 0.8, 1.4 and 2.0) and three motion kernels (length, angle of 5/0°, 9/40° and 13/80°) with Gaussian noise σ = 0.001. Motion angle and length vary together. All variants of a page remain in that page's split.

A central text patch in each of 12 synthetic tuning conditions supplies PSNR for parameter selection. Real tuning CER selects a deployment candidate in `method_selection.json` before testing. Ablations isolate PSF estimation, TV and early stopping. Each Gaussian iteration bin selected 35 iterations. Disabling early stopping still returns the minimum-residual iterate.

## Reading the outputs

| Directory or file under the run root | Contents |
|---|---|
| `prepared/`, `samples.json`, `synthetic/` | Prepared inputs, source hashes, transforms, fixed line boxes and known synthetic degradations |
| `tuning/`, `method_selection.json` | Kernel calibration, iteration tables, frozen configuration and tuning-only candidate selection |
| `restored/`, `ocr/` | Images, model diagnostics, cached inputs, predictions and references by sample |
| `metrics_test.*`, `metrics_tuning.*` | Per-image image quality and normalized/raw OCR metrics |
| `registration_*.json`, `quality_*.json` | Exploratory registration checks and line sharpness proxies |
| `report/` | Self-contained HTML, Markdown, figures, aggregate CSV/JSON and provenance |

The report command also refreshes the portable module results, environment snapshot and calibrated deployment configuration. Restoration caching hashes inputs, algorithm files and parameters. OCR caching also binds line crops and decoding settings. All methods share the same real-image registration when exploratory pixel metrics are computed. Primary comparisons use normalized edit counts and aligned synthetic PSNR/SSIM measured after saving 8-bit images.

For the single-image API and full list of supported methods, see the [module guide](README.md).
