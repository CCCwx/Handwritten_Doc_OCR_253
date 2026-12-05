# Shadow removal on camera photographs

On the held-out ink page, all three restoration methods reduced the character error rate (CER). Tiled or combined processing from other project experiments is outside this comparison. DocRes produced three fewer character edits than the fixed-window method. The stroke-aware method produced one more edit than the fixed window.

## Design

One writer contributed three pages. The three earlier clear references and nine new shadow photographs depict the same physical sheets. The new captures used a Sony α7C II and a Tamron 28–200 mm lens. The earlier reference device was unverified. Pages p01/p02 were used for tuning, p03 for testing. The deblurring pilot also used p03. A common RGB width of 1280 pixels and the same reviewed line boxes were used by every method. The first page's lower-resolution JPEGs (1280 × 1920 or 960 × 1440) have unknown compression history. Exposure, white balance and orientation vary.

Synthetic shadow conditions vary darkness, coverage or edge softness around a common center. Seven conditions per page give 21 paired variants. Synthetic tuning PSNR selected `stroke_multiplier=10` and `smooth_sigma=3`. The full method used gamma 1 and maximum gain 8. The independent fixed-window baseline used 31 pixels and σ = 3. DocRes used its full-image background prompt, a 1024-pixel maximum side, illumination-field reconstruction and FP16 CUDA inference.

All methods used frozen TrOCR, greedy decoding, batch size 8 and up to 96 new tokens. Main CER and WER sum per-line edit counts after lowercasing, removing punctuation and normalizing whitespace. Raw scores and predictions are archived. The real photographs are unregistered, so PSNR and SSIM are reported only for paired synthetic inputs.

## Real held-out photographs

Three captures of one physical page contribute 1,218 reference characters and 231 reference words per method.

| Method | Character edits | CER | Word edits | WER |
|---|---:|---:|---:|---:|
| Input | 98 | 8.05% | 42 | 18.18% |
| Fixed window | 14 | 1.15% | 14 | 6.06% |
| Stroke-aware | 15 | 1.23% | 14 | 6.06% |
| DocRes | 11 | 0.90% | 13 | 5.63% |

| Photograph | Input CER | Fixed window CER | Stroke-aware CER | DocRes CER |
|---|---:|---:|---:|---:|
| p03-s1 | 7.88% | 1.23% | 1.48% | 0.74% |
| p03-s2 | 4.93% | 0.99% | 0.99% | 0.74% |
| p03-s3 | 11.33% | 1.23% | 1.23% | 1.23% |

On the clear reference, input CER was 3.20% and all three restoration methods had 0.99%. The reference differs in exposure and white balance from the shadow photographs.

## Synthetic held-out variants

| Method | CER | WER | Mean PSNR | Mean SSIM |
|---|---:|---:|---:|---:|
| Input | 7.25% | 16.88% | 15.69 dB | 0.8699 |
| Fixed window | 1.44% | 6.31% | 17.19 dB | 0.9372 |
| Stroke-aware | 1.37% | 5.75% | 17.61 dB | 0.9361 |
| DocRes | 1.55% | 5.94% | 18.01 dB | 0.9401 |

Stroke-aware correction slightly improved CER and PSNR over the fixed window while lowering SSIM. DocRes had the highest PSNR/SSIM, and both classical methods had lower CER.

## Real tuning photographs and ablations

The following six captures come from two tuning pages.

| Method | CER | WER |
|---|---:|---:|
| Input | 18.50% | 31.75% |
| Fixed window | 4.04% | 9.07% |
| Adaptive window only | 4.21% | 9.30% |
| Adaptive window and text mask, shared gain | 4.50% | 8.39% |
| Without text masking | 4.96% | 9.75% |
| Without per-channel correction | 4.50% | 8.39% |
| Stroke-aware (gamma 0.95) | 4.62% | 8.84% |
| Stroke-aware | 4.54% | 8.84% |
| DocRes | 3.83% | 7.26% |

The shared-gain mask ablation and the no-color ablation yielded identical CER/WER here. On p01, stroke-aware CER was 7.98% and fixed-window CER was 6.65%. On p02 the respective rates were 1.09% and 1.42%.

The study recorded 198 tuning and 44 test method/input evaluations, totaling 1,936 OCR lines. Each method reused the same reviewed crops. This cohort chiefly covers soft shadows. It contains no pencil, colored-paper or near-black clipping evaluation. See the [protocol](STUDY.md), [validation record](VALIDATION.md) and [full numerical data](results/data/pilot-test.json).
