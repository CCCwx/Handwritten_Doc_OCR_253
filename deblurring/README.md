# Deblurring handwritten pages

The deblurring module estimates a point spread function (PSF) and restores the input before handwriting recognition. The pilot compares classical solvers with a pretrained DocRes model under fixed TrOCR decoding and shared line crops. Read the [pilot results](RESULTS.md), [study protocol](STUDY.md) and [validation record](VALIDATION.md).

## Methods

| Interface or method | Restoration | Parameters |
|---|---|---|
| `rl` | Richardson–Lucy (RL) | Gaussian sigma, linear motion parameters or an explicit PSF, plus iteration count |
| `wiener` | Wiener–Hunt | PSF and Laplacian regularization balance |
| `rl_tv` | RL with stabilized total variation (TV) denominator | PSF, TV weight and iteration limit |
| `adaptive_rl` | Gaussian edge-width or spectral motion estimator, residual stopping and optional TV | Supports `psf_kind=auto`, tuning-only iteration tables and overlapping tiles |
| `DocResModel.run` or CLI `docres` | Persistent Restormer with the official deblurring prompt and overlapping tiles | The study used 512-pixel tiles, 64-pixel overlap and FP16 GPU inference |
| Configuration `method=docres` | Legacy subprocess adapter | Requires a separate upstream environment and reloads the model per invocation |

Classical solvers work on float images in [0, 1], use common reflective padding and crop the result back to input coordinates. Their internal FFT has its own boundary assumptions. The module preserves channel meaning and input shape and leaves the input array intact.

The custom RL-TV update divides the RL iterate by `max(1 − λ div(∇f / sqrt(|∇f|² + ε²)), 0.1)`. Setting λ to zero disables TV. Diagnostics identify the minimum-residual iterate and record the number computed. Lower residual can coexist with higher recognition error.

The Gaussian estimate uses edge-normal gradient profiles. Nearby strokes, ruled lines, texture and noise can bias the width. The reported confidence summarizes available edge evidence. When evidence is insufficient, the fallback is σ = 1 with a warning. For motion blur, the estimator fits the spectral zeros of coarse candidate line kernels to the mean power spectrum of text patches. The automatic classifier thresholds the correlation score. Tiles can estimate separate local kernels and blend using positive weights.

## API and CLI

```python
from deblurring import DeblurConfig, DeblurModule, restore
from framework.io import read_image, write_image

image = read_image("data/photo.png")  # RGB float32, [0,1]
module = DeblurModule(DeblurConfig(method="rl", sigma=1.2, iterations=30))
result = module.run(image)
write_image("outputs/restored.png", result.image)
print(result.elapsed_ms, result.diagnostics)

output = restore(image, DeblurConfig(method="adaptive_rl"))
```

Supply an explicit kernel as `DeblurModule(config, psf=kernel)`. For study-calibrated restoration, load `configs/pilot_selected.json` at the pilot processing resolution. Run commands from the repository root.

```powershell
python -m deblurring restore --input data/blur.png --output outputs/rl.png --method rl --sigma 1.2 --iterations 30

python -m deblurring restore --input data/blur.png --output outputs/motion.png --config deblurring/configs/rl_motion.json

python -m deblurring restore --input data/blur.png --output outputs/adaptive.png --config deblurring/configs/adaptive_rl.json

python -m deblurring.smoke --output outputs/deblur-smoke
```

The CLI saves an 8-bit PNG and JSON diagnostics with the configuration, PSF, estimation source, warnings, residuals, stopping reason, selected iterate and timing. The Python API preserves floating-point values. CLI overrides take precedence over the JSON configuration. Paths in configurations resolve from the working directory.

## Controlled blur experiments

Split by physical page before synthesizing variants. Images in a JSONL manifest are relative to the manifest directory. Each sample ID must be unique. Use the same split for every variant of one page. See the [capture protocol](COLLECTION.md).

```jsonl
{"page_id":"writer1-page01","split":"tuning","clean":"clean/page01.png"}
{"page_id":"writer2-page01","split":"test","clean":"clean/page02.png"}
```

```powershell
python -m deblurring synthesize --manifest data/clean.jsonl --output outputs/blur-pairs --sigmas 0.7 1.2 2.0 --motion-lengths 5 9 --motion-angles 0 45 --noise-std 0.003 --seed 253
```

This command generates independent Gaussian and motion degradations, stores the known kernels/seeds and writes a paired manifest. The benchmark includes an untouched baseline. The three `--psf-source` modes supply the true kernel, estimate a common Gaussian kernel, or reuse a fixed Gaussian kernel, respectively.

```powershell
python -m deblurring benchmark --manifest outputs/blur-pairs/manifest.jsonl --output outputs/bench-oracle --psf-source oracle --split tuning

python -m deblurring benchmark --manifest outputs/blur-pairs/manifest.jsonl --output outputs/bench-estimated --psf-source estimated --split tuning

python -m deblurring benchmark --manifest outputs/blur-pairs/manifest.jsonl --output outputs/bench-fixed --psf-source fixed --sigma 1.2 --split tuning
```

The benchmark uses PSNR and SSIM on saved 8-bit grayscale PNGs. Exact matches have `exact_match=True` and blank PSNR. Real pairs require `input`, `clean` and an explicit `aligned:true` declaration. The full study adds automatic blur-type selection, tiling, frozen OCR and per-line outputs.

Calibration accepts aligned Gaussian tuning pages only. Each bin uses the estimated σ and selects the iteration limit by mean page-level PSNR gain. Empty bins are rejected. Store the resulting path in `iteration_table` and retain the same TV/stopping settings and disjoint test pages.

```powershell
python -m deblurring calibrate --manifest data/gaussian-tuning.jsonl --output outputs/iteration-table.json --sigma-bounds 1.0 2.0 4.0 --candidates 10 20 30 50 --config deblurring/configs/adaptive_rl.json
```

## DocRes

```powershell
python -m deblurring docres --input data/blur.png --output outputs/docres.png --grayscale
```

The vendored upstream revision is `d3e3a18c7c7ad10e4615ca2eb6a10f83128d8560`. The adapter handles RGB/BGR conversion, padding to multiples of eight, 8-bit output and optional tiling. A single-tile equivalence check is reported in [validation](VALIDATION.md). Tiling changes the model's attention context. Upstream's `end2end` routine chains dewarping, deshadowing and appearance enhancement and does not run the deblurring task.

The historical run used Windows, Python 3.13, an RTX 5060 Laptop GPU with 8 GiB, PyTorch 2.9.1+cu128 and torchvision 0.24.1. TrOCR used FP32. Model revisions and checksums are in the [model manifest](../weights/model_sources.json). See [upstream DocRes](https://github.com/ZZZHANG-jx/DocRes) and the [scikit-image restoration reference](https://scikit-image.org/docs/stable/api/skimage.restoration.html).
