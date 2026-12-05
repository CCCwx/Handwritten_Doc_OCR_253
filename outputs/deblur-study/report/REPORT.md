# Deblurring handwritten pages under real and synthetic blur

## Study design

One writer contributed 21 photographs of three ink pages (three clear and eighteen blurred). The manifest uses device label phone1. The device model was unverified during this pilot. The first two pages were used for tuning and the third for testing. Eighteen additional synthetic inputs have known kernels.

CER on real held-out photographs was **40.07%** for the input, **32.18%** for the tuning-selected classical method (**Tiled adaptive**) and **21.72%** for tiled DocRes.

![Held-out CER](figures/08_key_result.png)

The tuning-selected classical method reduced CER by 7.88 percentage points and DocRes by 18.35 points on this page.

The clear reference on the same test page had 1.97% CER.

## Capture quality

![Capture examples](figures/01_capture_quality.png)

The manifest identifies each original clear.jpg. All methods use the same grayscale preparation, 90° counterclockwise rotation, scaling, light deskew and text-region crop. The input baseline uses this common preparation.

![Capture labels and measured sharpness](figures/02_nominal_severity.png)

S3 had a higher median focus score than S2 for writer1-p01 (defocus), writer1-p01 (motion). The score is median line Var(Laplacian)/Var(intensity) and depends on stroke texture and noise.

A real camera movement can change blur direction across a single page. S1/S2/S3 describe the intended capture. Response curves use the known synthetic blur levels.

## Selection and restoration

Fixed RL used Gaussian σ=0.80 and 20 iterations. Wiener balance was 0.0010. The adaptive estimator used spectral motion threshold 0.170 and calibrated σ=clip(1.7617 × estimate -0.4521, 0.35, 4). TV weight was 0.0020 and the iteration limit was 35. Gaussian blur used a tuning lookup table and residual stopping.

PSNR on a central text tile in each of 12 synthetic tuning conditions determined the parameters. CER on real tuning photographs selected deployment candidates before the held-out evaluation. The fixed-PSF, no-TV and no-early-stop ablations isolate one component each. The no-stop solver still returns the iterate with minimum residual. Classical tiles were 384 pixels wide with 64 pixels of overlap.

Both Gaussian lookup bins selected 35 iterations. Residual stopping could vary the number of iterations per image, but this study identified no benefit from severity-dependent iteration limits.

DocRes used the upstream Restormer and official Sobel prompt with 512-pixel tiles, 64-pixel overlap and FP16 GPU inference. Tiling changes the context for attention. The community weight mirror is identified by revision and SHA-256. Independent equivalence to the original OneDrive file was unverified.

On a single tile, upstream FP16 NumPy writeback differed from local FP32 writeback by at most one 8-bit gray level. Matching the writeback precision gave identical pixels, including padding, prompts and channel conversions. See verification/docres_upstream_equivalence.json.

## Recognition with frozen TrOCR

Transcripts follow the actual handwriting, including stroke, differences, become and singular photograph. CER and WER sum per-line edits over reference characters or words after lowercasing, stripping punctuation and normalizing whitespace. The CSV also records raw scores.

The microsoft/trocr-base-handwritten checkpoint used FP32 greedy decoding with one beam and up to 96 new tokens. Each method used the same eight fixed line boxes per input. Some boxes used a known-line-count fallback, so the scores measure recognition conditional on the supplied crops.

![Held-out recognition errors](figures/03_heldout_ocr.png)

| Method | Real CER | Real WER | Synthetic CER | Synthetic PSNR | Synthetic SSIM |
|---|---:|---:|---:|---:|---:|

| Input | 40.07% | 58.01% | 10.18% | 29.55 dB | 0.9059 |
| Fixed RL | 37.11% | 55.41% | 8.99% | 30.89 dB | 0.9066 |
| Wiener | 35.92% | 53.25% | 9.03% | 31.09 dB | 0.8988 |
| Fixed RL-TV | 39.61% | 56.93% | 9.20% | 30.87 dB | 0.9077 |
| Adaptive, fixed PSF | 38.63% | 56.06% | 9.36% | 30.94 dB | 0.9076 |
| Adaptive, no TV | 31.36% | 47.19% | 3.37% | 33.23 dB | 0.9244 |
| Adaptive, no early stop | 32.92% | 49.57% | 3.20% | 33.26 dB | 0.9266 |
| Adaptive RL-TV | 32.92% | 49.57% | 3.20% | 33.26 dB | 0.9266 |
| Tiled adaptive | 32.18% | 48.27% | 3.49% | 33.15 dB | 0.9259 |
| Tiled DocRes | 21.72% | 35.50% | 3.28% | 32.46 dB | 0.9276 |
| Known-kernel RL (synthetic control) | — | — | 4.39% | 32.47 dB | 0.9245 |
The six conditions share one independent test page in each group. PSNR and SSIM in this table compare aligned synthetic images.

Tiled DocRes had the lowest real CER (21.72%). Global restoration without TV produced 31.36% compared with 32.92% with TV. The method selected before testing remained the tiled classical method.

Disabling early stopping gave the same scores as the full global method. Adaptive RL-TV had higher synthetic PSNR than DocRes and similar CER. The real camera and synthetic uniform kernels gave different rankings.

![CER by photograph](figures/05_real_per_capture.png)

## Image quality and point spread estimates

![Synthetic image quality](figures/04_synthetic_image_metrics.png)

Image metrics use reread 8-bit grayscale PNGs with data_range=1. Known uniform kernels and Gaussian noise (σ=0.001) were added to photographed clear references that retain their texture and lighting. Known-kernel RL is a solver control. Motion length varied jointly with angles 0°, 40° and 80°.

Tuning and test pages shared six kernel conditions. Timings include first-use costs and compare CPU classical methods with GPU inference, so they describe the measured implementation and hardware.

![PSF estimation](figures/07_psf_estimation.png)

The type classifier identified 6/6 held-out synthetic kernels. Gaussian σ MAE was 0.047 pixels. Motion length and angle MAE were 0.00 pixels and 0.00° across three motion conditions.

SIFT and RANSAC homography checks passed for 16/18 real inputs. All methods shared each input transform for metric computation. Real images still differ in lighting and local geometry, so real-image pixel metrics in the CSV are exploratory.

## Crop examples and recognition errors

![Restored line crops](figures/06_visual_comparison.png)

**Moderate blur, writer1-p03-phone1-defocus-s2, line 1**

- Reference: `This page is reserved for the final test of the system.`
- Input: `" The pope is concerned for the final sort of the opinion to`
- Tiled DocRes: `" This page is revered for the final test of the system . It`

**DocRes gain (severe blur), writer1-p03-phone1-defocus-s3, line 5**

- Reference: `Read the words minimum, running, clear, and close`
- Input: `" It would be made into a number of success of clubs and their offices in the`
- Tiled DocRes: `" Rhode then would announce , running clear , and close ...`

**Loss after tiled restoration, writer1-p03-phone1-motion-s3, line 2**

- Reference: `Its photograph will not be used to choose parameters.`
- Input: `Willi photograph will not be used to close pressure`
- Tiled adaptive: `Willi photograph will be traced to a process of`

Each set shows the same image coordinates and display intensity range across methods. Kernel mismatch, spatially varying motion, loss of thin strokes during TV, ringing and learned texture changes may affect recognition.

## Scope

The module includes RL, Wiener and RL-TV, Gaussian and motion estimators, residual stopping, iteration tables, tiled restoration, DocRes and fixed TrOCR. The framework calls DeblurModule.run(image) or DocResModel.run(image).

A single writer and held-out page limit generalization. Real blur kernels were unknown. See the separate framework results for module-order comparisons.

This pilot reports no external benchmark scores. The HCCD data requests returned HTTP 403 and IAM was not evaluated.

## Reproduction and sources

See deblurring/STUDY.md for commands. The report directory contains all_metrics.csv, summary.csv, summary.json and findings.json, plus figures in PNG and SVG formats. Per-line predictions, parameter searches, registration and provenance are in its parent directory.

- DocRes implementation: https://github.com/ZZZHANG-jx/DocRes
- Weight mirror: https://huggingface.co/DaVinciCode/doctra-docres-main
- OCR checkpoint: https://huggingface.co/microsoft/trocr-base-handwritten
- Classical solvers: https://scikit-image.org/docs/stable/api/skimage.restoration.html

