# V5 · Classical geometry and DocRes under matched sampling

On the same 11 photographs and with matched sampling, the confidence-guided V2 method achieved 2.00% CER, and DocRes achieved 4.25%. Relative to V2, DocRes improved three photographs, tied two and worsened six. On g03 it achieved zero character errors at moderate tilt but 29.04% CER at strong tilt.

## All 11 photographs

| Page transform | Page CER (character edits) | Page WER (word edits) | Detected / reference lines | Exact count (captures) |
| --- | --- | --- | --- | --- |
| raw | **26.78%** (1083/4044) | 25.34% (184/726) | 101/92 | 7/11 |
| v1 | **26.43%** (1069/4044) | 24.38% (177/726) | 100/92 | 8/11 |
| v2 | **2.00%** (81/4044) | 5.79% (42/726) | 92/92 | 11/11 |
| docres | **4.25%** (172/4044) | 8.40% (61/726) | 92/92 | 11/11 |

## Five complete oblique photographs

| Page transform | Page CER (character edits) | Page WER (word edits) | Detected / reference lines | Exact count (captures) |
| --- | --- | --- | --- | --- |
| raw | **32.64%** (600/1838) | 31.40% (103/328) | 44/42 | 4/5 |
| v1 | **32.64%** (600/1838) | 31.40% (103/328) | 44/42 | 4/5 |
| v2 | **3.43%** (63/1838) | 8.23% (27/328) | 42/42 | 5/5 |
| docres | **7.83%** (144/1838) | 13.72% (45/328) | 42/42 | 5/5 |

## Per-capture CER

| Capture | Raw | V1 | V2 | DocRes |
| --- | --- | --- | --- | --- |
| g01-clear | 0.81% | 0.81% | 1.35% | 0.54% |
| g01-front | 0.00% | 0.00% | 0.00% | 0.81% |
| g01-tilt-medium | 1.89% | 1.89% | 0.54% | 0.54% |
| g01-tilt-strong | 17.03% | 17.03% | 0.00% | 1.62% |
| g02-clear | 3.53% | 0.54% | 0.54% | 2.72% |
| g02-front | 125.00% | 125.00% | 1.09% | 2.45% |
| g02-tilt-medium | 130.43% | 130.43% | 4.08% | 8.15% |
| g03-clear | 1.37% | 0.55% | 1.37% | 0.55% |
| g03-front | 0.55% | 0.55% | 0.55% | 0.55% |
| g03-tilt-medium | 4.66% | 4.66% | 4.93% | 0.00% |
| g03-tilt-strong | 9.04% | 9.04% | 7.67% | 29.04% |

## Method and interpretation

The four methods used an output-to-input XY field, a common cubic B-spline sampler with white padding, a frozen automatic detector, native-pixel row extraction and the same TrOCR. The upstream canonical DocRes image used OpenCV linear interpolation and black padding. It was used to check pre/postprocessing separately. The fast homography sampler in V4 gave a different set of pixels, so the V4 figure of 1.81% is not the control in this comparison.

All 44 groups completed, with 385 crops and five whole-group rectangular fallbacks. Both V2 and DocRes detected the correct total number of rows in each photo. Nevertheless, DocRes cut the initial letters from the first six lines of clear g02 and produced an interior fold on strong g03. The near-frontal/medium g02 desk-background cases account for 921 of the 1,002 character edits saved by V2 versus raw. Three repeated development pages cannot establish a general method ranking.

## Models and checks

| Checkpoint | Bytes | SHA-256 |
| --- | --- | --- |
| DocRes | 183260711 | `1d6a89d754fe1e58ffd1865eab0ef3f03344798d39197b2d9a77ce4fbc8c02fd` |
| MBD | 712981585 | `7c2dc15a6b0e613adf7c3a794891f44caef544b92c5898ac610ae689e9cd9085` |

DocRes and MBD ran in FP32 on CPU using pinned upstream code. Eleven actual network outputs and synthetic fixtures matched the upstream pre/postprocessing reference. Equivalence of CPU and CUDA neural inference and equivalence to the original OneDrive checkpoint were not independently measured. On this machine, median geometry inference plus canonical rendering was 1.679 seconds per page, excluding row extraction and OCR. The project suite at the time passed 193 tests. [44 records](results/v5-docres/summary.json) · [Reproduction notes](results/v5-docres/REPRODUCE.txt) · [Model sources](configs/docres_model_sources.json)

![Page CER under matched sampling](results/v5-docres/figures/01-common-protocol-cer.png)

![g01 moderate tilt under the common protocol](results/v5-docres/figures/02-g01-medium-common.png)

![Leading letters lost in the DocRes g02 frame](results/v5-docres/figures/03-g02-clear-framing-loss.png)

![Fold and missed words under strong perspective](results/v5-docres/figures/04-g03-strong-fold.png)
