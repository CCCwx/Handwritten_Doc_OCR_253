# Camera pilot protocol and reproduction

The camera pilot used three ink pages, three clear references, nine real shadow captures and 21 synthetic inputs. The frozen line boxes in the capture configuration apply at an input width of 1280 pixels. [Camera results](RESULTS.md)

## Reproduce the recorded methods

Install the project research dependencies and the two required model checkpoints as described in the [project guide](../README.md). Run from the repository root into a fresh directory. The nine listed tuning methods reproduce the original 198 tuning records. Testing defaults to four primary methods, yielding 44 test records.

```shell
python -m shadow_removal inspect --root data/shadow_capture_pilot --output outputs/shadow-pilot-audit.json
python -m shadow_removal prepare --root data/shadow_capture_pilot --output outputs/shadow-rerun/prepared
python -m shadow_removal synthesize --manifest outputs/shadow-rerun/prepared/records.json --output outputs/shadow-rerun/synthetic
python -m shadow_removal tune --manifest outputs/shadow-rerun/synthetic/records.json --output outputs/shadow-rerun/tuning --objective synthetic_psnr
python -m shadow_removal benchmark --manifest outputs/shadow-rerun/synthetic/records.json --frozen outputs/shadow-rerun/tuning/frozen.json --split tuning --output outputs/shadow-rerun/eval-tuning --ocr --methods none fixed adaptive_only adaptive_mask no_mask no_color gamma_095 stroke_aware docres
python -m shadow_removal benchmark --manifest outputs/shadow-rerun/synthetic/records.json --frozen outputs/shadow-rerun/tuning/frozen.json --split test --output outputs/shadow-rerun/eval-test --ocr
python -m shadow_removal.pilot_report --root outputs/shadow-rerun
```

The PowerShell runner (`run_study.ps1`) also supports the later `no_adaptive_window` tuning ablation. Use the explicit commands above to match the historical method counts exactly.

## Input, selection and metrics

Photographs retain RGB. Preparation corrects orientation, crops the predefined region and rescales to width 1280. Every method uses the same rectangles reviewed against the raw input. Real shadows can corrupt automatic line proposals and axis-aligned boxes can include neighboring ink on tilted paper. Page p03 remained in test with every captured and synthetic variant.

Only synthetic tuning PSNR on p01/p02 determined the full method's window multiplier and smoothing. Gamma was 1, gain was capped at 8 and the fixed-window baseline was independently set to 31 pixels with σ = 3. Clear controls, real shadow captures and aligned synthetic variants are scored separately. PSNR/SSIM are blank for the unregistered real photos. The [phone extension](EXTENSION_STUDY.md) uses a different tuning objective.

The original study used `prepared-reviewed/`, `synthetic/`, `tuning-final/frozen.json`, `eval-tuning/` and `eval-test/`. The first preparation and tuning drafts predate the reviewed boxes. Per-sample outputs include the restored image, diagnostics, line references and predictions. Metrics also record configuration, model, source and input identifiers. The report generator uses the saved outputs and produces a standalone HTML report with images. See [validation](VALIDATION.md) for additional model and CLI checks.
