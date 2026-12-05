# Shadow removal on phone photographs

The fixed-window baseline had the lowest aggregate real-test CER among the four primary methods. Deep hard shadows accounted for the largest benefit. Ordinary hard shadows sometimes produced more character edits after correction.

## Dataset and methods

Four ink pages supplied 14 main photographs (four clear references and ten shadow captures) and 28 synthetic variants. All 20 source photographs were retained for provenance. The two unverified deep-shadow photos on p06/p07 and the four superseded hard-shadow captures on p08/p09 were excluded from the main comparison. The two tuning pages share a writer and HUAWEI LIO-AN00 device. The test pages share a different writer and iPhone 16 Pro camera group. The model assignment for four retakes uses group metadata and confirmation because their EXIF lacks the device model. Paper, writer, camera and setting varied together.

The physical pages have 10, 11, 8 and 8 reviewed lines respectively. The p07 transcription retains the handwritten spelling `lables`. Every method used common, manually reviewed line boxes. Four tuning configurations were ranked by micro CER on real p06/p07 shadows, with WER and then synthetic PSNR as tie breakers. The selected configuration used window multiplier 6, smoothing σ = 3, gamma 1 and maximum gain 8. The fixed-window baseline independently used 31 pixels and σ = 3. See the [extension protocol](EXTENSION_STUDY.md).

## Real held-out photographs

Six photographs of two physical pages provide 2,727 reference characters and 498 reference words per method.

| Method | Character edits | CER | Word edits | WER |
|---|---:|---:|---:|---:|
| Input | 74 | 2.71% | 38 | 7.63% |
| Fixed window | 56 | 2.05% | 32 | 6.43% |
| Stroke-aware | 61 | 2.24% | 33 | 6.63% |
| DocRes | 63 | 2.31% | 35 | 7.03% |

### By physical page

| Page | Input CER | Fixed window CER | Stroke-aware CER | DocRes CER |
|---|---:|---:|---:|---:|
| p08 | 3.06% | 2.52% | 2.29% | 2.52% |
| p09 | 2.40% | 1.62% | 2.18% | 2.11% |

### By shadow condition

| Condition | Input CER | Fixed window CER | Stroke-aware CER | DocRes CER |
|---|---:|---:|---:|---:|
| Soft | 2.42% | 2.42% | 2.75% | 2.64% |
| Hard | 2.20% | 2.86% | 2.64% | 2.53% |
| Deep hard | 3.52% | 0.88% | 1.32% | 1.76% |

For deep hard shadows the fixed window reduced character edits from 32 to 8. For ordinary hard shadows it increased the count from 20 to 26. Each condition contributes 909 reference characters. Capture labels describe photographic conditions, with variation in exposure, focus, framing and white balance.

## Prespecified real-test ablations

| Method | Character edits | CER | WER |
|---|---:|---:|---:|
| Stroke-aware | 61 | 2.24% | 6.63% |
| Without adaptive window | 52 | 1.91% | 5.42% |
| Without text masking | 69 | 2.53% | 7.43% |
| Without per-channel correction | 59 | 2.16% | 6.43% |
| Stroke-aware (gamma 0.95) | 55 | 2.02% | 6.02% |
| Adaptive window only | 66 | 2.42% | 7.43% |
| Adaptive window and text mask, shared gain | 62 | 2.27% | 6.83% |

Text masking reduced the full model's errors by eight relative to disabling masking. The adaptive window chose 11 pixels on soft shadows and 23 on hard/deep shadows. Its 31-pixel fixed-window ablation gave fewer test errors. On tuning pages the full method had 50 errors versus 63 without adaptation. Gamma 0.95 yielded six fewer test edits than gamma 1. These diagnostic comparisons did not change the primary configuration.

## Paired synthetic test results

Fourteen variants from the two test pages were evaluated against their corresponding clear references.

| Method | CER | WER | Mean PSNR | Mean SSIM |
|---|---:|---:|---:|---:|
| Input | 3.71% | 10.33% | 17.49 dB | 0.8626 |
| Fixed window | 2.20% | 7.66% | 18.50 dB | 0.8898 |
| Stroke-aware | 2.31% | 7.57% | 22.12 dB | 0.9090 |
| DocRes | 2.18% | 5.94% | 20.04 dB | 0.9223 |

The stroke-aware method gained about 3.62 dB in PSNR over the fixed window while producing slightly higher CER. Only one character edit separates DocRes and the fixed window on the synthetic test set. On real tuning photos, input, fixed-window, stroke-aware and DocRes CER were 4.17%, 2.06%, 2.78% and 1.67%, respectively. On clear held-out references the corresponding CER values were 2.20%, 2.20%, 2.42% and 1.98%.

## Scope and verification

The study produced 420 method/input evaluations and 3,860 OCR lines across 42 inputs. The four parameter-selection runs produced a separate 168 tuning-line predictions. Every CER/WER was reconstructed from saved lines. The historical validation recorded 81 passing tests, matching input hashes, preserved output dimensions and valid PNGs. Full measurements are in the [test snapshot](results/data/extension-test.json) and [tuning snapshot](results/data/extension-tuning.json).

Only two independent test pages and one test writer contribute to these results. Changes in writing, device, paper and environment cannot be disentangled. Pencil was untested. Ruled lines, perforations and remaining tilt can affect recognition within the reviewed rectangular crops.
