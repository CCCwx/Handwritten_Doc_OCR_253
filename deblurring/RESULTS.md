# Deblurring pilot results

One writer contributed three ink pages and 21 photographs. Two pages were used for tuning and the third was held out. The study also included 18 synthetic variants. The capture device model was unverified during the pilot.

The tuning pages selected **Tiled adaptive** among the classical methods and **Tiled DocRes** overall.

| Method | Held-out real CER | Held-out real WER | Held-out synthetic CER | Held-out synthetic PSNR |
|---|---:|---:|---:|---:|
| Input | 40.07% | 58.01% | 10.18% | 29.55 dB |
| Fixed RL | 37.11% | 55.41% | 8.99% | 30.89 dB |
| Wiener | 35.92% | 53.25% | 9.03% | 31.09 dB |
| Fixed RL-TV | 39.61% | 56.93% | 9.20% | 30.87 dB |
| Adaptive, fixed PSF | 38.63% | 56.06% | 9.36% | 30.94 dB |
| Adaptive, no TV | 31.36% | 47.19% | 3.37% | 33.23 dB |
| Adaptive, no early stop | 32.92% | 49.57% | 3.20% | 33.26 dB |
| Adaptive RL-TV | 32.92% | 49.57% | 3.20% | 33.26 dB |
| Tiled adaptive | 32.18% | 48.27% | 3.49% | 33.15 dB |
| Tiled DocRes | 21.72% | 35.50% | 3.28% | 32.46 dB |

![Held-out CER](results/08_key_result.png)

![Recognition errors by method](results/03_heldout_ocr.png)

![Synthetic image quality](results/04_synthetic_image_metrics.png)

![Capture labels and focus scores](results/02_nominal_severity.png)

S1/S2/S3 describe the intended severity at capture time. Normalized CER and WER combine per-line edit counts across the common frozen line crops. Six conditions share one independent test page.

Both Gaussian iteration bins selected 35 iterations. PSNR and SSIM in the figures use paired synthetic images. The real registration was exploratory. Tiled DocRes used 512-pixel tiles and 64-pixel overlap. The pinned mirror is identified by SHA-256.

![Synthetic PSF estimates](results/07_psf_estimation.png)

See [reproduction commands](STUDY.md), the [module interface](README.md) and the [complete numerical summary](results/pilot_summary.csv).

The pilot did not evaluate pencil handwriting, other writers or external benchmarks.
