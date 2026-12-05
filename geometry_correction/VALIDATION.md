# Geometry verification

The synthetic checks cover known transforms, corner ordering, forward and reverse coordinate mapping, coordinate recovery after detector resizing, explicit identity/skip behavior, broken boundaries, clipped corners and invalid inputs. OCR tests also check that a missing line retains its reference denominator. Run `python -m pytest geometry_correction/tests -q` from the repository root.

## Original numerical smoke test

Eight inputs comprised four ordinary projective views, one gap in the page boundary, one clipped corner and two blank controls. Each was evaluated with four methods on Python 3.13.5, NumPy 2.1.3, SciPy 1.15.3, scikit-image 0.25.0 and Pillow 11.1.0.

| Method | Rectified | Skipped | Processing errors |
| --- | --- | --- | --- |
| Identity | 0 (8 identities) | 0 | 0 |
| Contour | 4 | 4 | 0 |
| Confidence-guided | 5 | 3 | 0 |
| Confidence-guided without Hough | 3 | 5 | 0 |

Mean corner error among accepted confidence-guided cases was 0.002916 of the input diagonal. The clipped and blank controls were skipped. These development patterns also informed the per-edge support floor of 0.65. The full project test suite at that point passed 115 tests.

## Handwriting and OCR checks

The counts below refer to the corresponding experiment and code revision. Each comparison reused its own frozen images, source versions, OCR settings and transcripts. Review the linked study to interpret its population and denominator.

| Study | Evidence checked | Project tests at that revision |
| --- | --- | --- |
| [V1 · pilot](RESULTS.md) | Recomputed 44 main OCR records and 368 line predictions. Checked 345 output PNGs and the hashes of 22 originals. | 121 |
| [V2 · boundary detection](RESULTS_V2.md) | Recomputed the same 44 main results. Raw and contour outputs matched V1. Tests covered ink-bearing protrusions of 35, 45 and 55 pixels. | 130 |
| [V3 · guided line sampling](RESULTS_V3.md) | Compared 552 isolated crops against the approved image set. The matrix contains 132 records and 1,104 line positions. The g01 short final line provided a regression case. | 153 |
| [V4 · automatic proposals](RESULTS_V4.md) | Retained 293 automatic and 276 manual prediction slots. Independently checked 66 records and 12 summaries. | 172 |
| [V5 · DocRes](RESULTS_V5.md) | Checked 44 matched records and 385 crops. Synthetic forward fixtures and saved neural arrays from 11 captures matched the pinned upstream pre/postprocessing on CPU. | 193 |
| [V7 · new Geometry pages](CROSS_PAGE_V7_RESULTS.md) | Checked 84 scores, 54 summaries and 594 RGB crops on four extension pages. | See study |
| [V8 · shadow safety](CROSS_PAGE_V8_RESULTS.md) | Recomputed 168 records and 42 summaries. Checked 1,479 crops. | 362 |
| [V9 · line starts](CROSS_PAGE_V9_RESULTS.md) | Checked 168 paired scores, 42 summaries and regression cases for all three cohorts. | 409 |
| [V10 · paper margins](CROSS_PAGE_V10_RESULTS.md) | Checked 168 paired scores, 42 summaries, 1,464 crop keys and historical cache stability. Separate suites covered the scoring tools (14 tests) and delivery helpers (19 tests). | 494 |

The applicable studies record true failures and skipped transforms. Image hashes measure pixel identity. CER and WER measure recognition error. Inspect the saved row examples to assess missing words or extraneous background that an aggregate metric can hide.
