# Handwritten document restoration for OCR

ECE 253, UC San Diego · Qianli Ma, Wuxi Chen, and Charles Zhang

We study how motion blur, defocus, shadows, and page perspective affect recognition of photographed English handwriting. Each experiment compares restoration methods with a fixed TrOCR recognizer. The combined experiment also tests how line detection and the order of restoration change the transcription.

**Start with the [final report](Final_Report.pdf).** Tables 2–4 compare individual modules, and Table 5 compares the six pipeline branches. The reports and compact results below can be reviewed without installing software or downloading model weights.

| Experiment | Finding | Evidence |
| --- | --- | --- |
| Deblurring | On six real blurred photos of one held-out page, character error rate (CER) fell from 40.07% on the input to 32.18% with adaptive tiled deconvolution and 21.72% with tiled DocRes. | [Methods and results](deblurring/RESULTS.md) |
| Shadow removal | Fixed-window background normalization lowered CER from 8.05% to 1.15% on the camera pilot and from 2.71% to 2.05% on the phone extension. The stroke-aware variant did not outperform the fixed window on the held-out real photos. | [Camera pilot](shadow_removal/RESULTS.md) · [Phone extension](shadow_removal/EXTENSION_RESULTS.md) |
| Geometry | On five medium- or strong-tilt photos, the region-seeded homography achieved 3.43% CER versus 32.64% on the input and 7.83% with DocRes dewarping. All four methods used the same sampling and line extraction for this comparison. | [Geometry and DocRes comparison](geometry_correction/RESULTS_V5.md) |
| Module order and line extraction | On 14 real captures of four extension pages, geometry → shadow removal → deblurring achieved 1.81% CER, versus 2.62% on the input and 5.57% with the last two stages reversed. | [Six-branch results and failure cases](geometry_correction/CROSS_PAGE_V10_RESULTS.md) · [Per-capture records and predictions](geometry_correction/results/v10-margin-artifacts/records.json) |

Geometry took its conservative skip on all 14 extension captures and applied no page warp there. The difference between the two three-module branches therefore reflects restoration order and its interaction with line extraction.

The final six-branch study reports the 11 real Geometry captures, the 14 real extension captures, and the three derived mixed-degradation images separately. Variants of a page share the same handwriting. All seven physical pages had been seen during development by V10, so those scores measure performance on these pages. The standalone deblurring and shadow studies used their own page-level splits.

## Code and data

| Location | Contents |
| --- | --- |
| [Deblurring](deblurring/README.md) | Richardson–Lucy and Wiener methods, PSF estimation, tiling, DocRes comparison |
| [Shadow removal](shadow_removal/README.md) | Background estimation and normalization, stroke protection, DocRes comparison |
| [Geometry](geometry_correction/README.md) | Page detection, homography, dewarping comparisons, text-line extraction |
| [Framework](framework/README.md) | Shared image interface and six-branch evaluation |
| [Data access and provenance](DATA_ACCESS.md) | Photographs, transcriptions, annotations, study outputs, and pinned model sources |

## Running the code

From the repository root, use Python 3.11 or later. The following commands assume an activated virtual environment. The core installation supports the classical restoration modules. Before running OCR, DocRes, or the full research test suite, install the research dependencies and obtain the assets listed in the module guides.

```sh
python -m pip install -e ".[dev]"
python -m deblurring --help
python -m shadow_removal --help
python -m geometry_correction --help
python -m deblurring.smoke --output outputs/deblur-smoke-local
```

For research and tests:

```sh
python -m pip install -e ".[dev,research]"
python -m pytest -q
```

Use a new output directory for each run. The [deblurring study](deblurring/STUDY.md), [shadow extension study](shadow_removal/EXTENSION_STUDY.md), and [combined study](framework/COMBINATION_STUDY.md) document their inputs and evaluation settings. See [Geometry V10](geometry_correction/CROSS_PAGE_V10_RESULTS.md) for the final cohort definitions, matched comparisons, and remaining segmentation errors.
