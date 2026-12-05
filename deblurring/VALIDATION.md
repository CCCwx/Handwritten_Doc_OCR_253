# Deblurring validation

At the end of the original module study, 49 tests passed. They covered PSF shape and normalization, constant images, channel independence, estimation and fallback, TV and early stopping, reproducibility, capture auditing, data leakage guards, the public CLI, pipeline integration and model integrity. Earlier subprocess tests used a dummy upstream CLI. The neural model was verified separately using actual weights.

- On a 257 × 389 input, the upstream DocRes FP16 NumPy writeback differed from the adapter's FP32 writeback by up to one 8-bit level. With matched FP32 writeback the outputs were pixel-identical. This checks the prompt, padding, channel order and single-tile inference. Tiled attention has a different context.
- The CLI also ran on the upstream 200 × 200 RGB example. The example has no reference transcript or clean target.
- A real held-out input evaluated with the public CLI and `configs/pilot_selected.json` produced the same pixels as the study's tiled adaptive implementation. The capture audit validated 21 of 21 photos. All original SHA-256 values matched.
- The full pilot compared the unprocessed baseline, RL, Wiener, RL-TV, three ablations, global/tiled adaptive restoration, tiled DocRes and a synthetic-only known-kernel RL control. [Pilot results](RESULTS.md)

## Solver check on synthetic strokes

The original smoke run used a 96 × 128 synthetic stroke image, Gaussian σ = 1.2, no added noise, 20 iterations and TV weight 0.005. Scores use the saved 8-bit grayscale output.

| Method | Known-kernel PSNR (dB) | SSIM |
|---|---:|---:|
| Blurred input | 21.58 | 0.9096 |
| Fixed RL | 25.50 | 0.9322 |
| Wiener–Hunt | 23.95 | 0.9428 |
| RL-TV | 26.35 | 0.9453 |
| Adaptive RL | 26.35 | 0.9453 |

The last two rows used the same supplied kernel. The adaptive solver used no calibrated lookup table and ran to 20 steps. A separate tuning-only CLI check with iteration candidates 5 and 10 confirmed that the table writer operated.

```shell
python -m pytest deblurring/tests -q
python -m deblurring.smoke --output outputs/deblur-smoke-rerun
python -m deblurring.verify_model
```

The smoke run tests numerical behavior. The pilot measures recognition on one independent test page. No cross-writer, cross-device, pencil or public benchmark accuracy was measured here.
