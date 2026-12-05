# Shadow removal validation

These are historical checks from the corresponding study runs. The [camera pilot](RESULTS.md) and [phone extension](EXTENSION_RESULTS.md) use different tuning protocols and test pages.

| Check | Camera pilot | Phone extension |
|---|---:|---:|
| Real and synthetic inputs, including clear controls | 33 | 42 |
| Formal tuning plus test method/input results | 198 + 44 = 242 | 200 + 220 = 420 |
| OCR lines in formal evaluation | 1,936 | 3,860 |
| Separate parameter-selection OCR lines | — | 168 |
| Passing project checks at the time of the study | 78 | 81 |
| Original input photographs checked | 12 | 20, plus 12 from the camera study |

Both studies recomputed every CER/WER from saved line references and predictions, checked the input manifest against the frozen configuration and verified output dimensions and PNG integrity. All methods shared the same reviewed line boxes. Real photographs had blank PSNR/SSIM values. The camera pilot's three clear references matched their original deblurring files byte for byte. The recorded final-verification files live in each original run's `audit/` directory.

## Implementation checks

The test suite covers numerical stability, background estimation, stroke contrast, the grayscale/RGB paths, capture and split validation, frozen metadata, the independent window ablation and the exclusion of test predictions from tuning. The classical API and CLI gave identical pixels under the same configuration. The grayscale DocRes CLI also ran with actual weights.

For a 257 × 389 crop from an official DocRes example, the generated background prompt matched exactly. The maximum discrepancy from upstream's FP16 writeback was one 8-bit level, and using FP32 writeback for both produced identical pixels. The memory-limited full-image path preserved output dimensions. Its global resizing differs from upstream.

```shell
python -m pytest shadow_removal/tests -q
python -m shadow_removal.verify_model
python -m shadow_removal.smoke --ocr --docres
```

## Development smoke test

Two synthetic shadows from one previously seen, grayscale tuning image were converted to RGB for this early check. Including the clear control, the smoke test produced 12 method/input outputs and 96 OCR lines. The following values summarize the two synthetic variants.

| Method | CER | Mean PSNR (dB) | Mean SSIM |
|---|---:|---:|---:|
| Input | 9.10% | 13.13 | 0.7815 |
| Fixed window | 1.12% | 19.43 | 0.9613 |
| Stroke-aware | 1.50% | 19.56 | 0.9620 |
| DocRes, 512-pixel maximum side | 1.37% | 16.71 | 0.9396 |

These measurements describe one development input. Real-camera and phone results, including worse cases after restoration, appear separately in the study reports.
