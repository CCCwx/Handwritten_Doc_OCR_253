# Phone extension protocol and reproduction

The four ink pages in this study are separate from the camera pilot. All 20 original photographs were retained. The main experiment used four clear references and ten shadow captures.

| Pages | Writer and device group | Split | Real inputs per page | Reviewed line counts |
|---|---|---|---|---|
| p06, p07 | Qianli Ma, HUAWEI LIO-AN00 | Tuning | Clear, soft, hard | 10, 11 |
| p08, p09 | Qile Zhang, iPhone 16 Pro | Test | Clear, soft, new hard, new deep hard | 8, 8 |

The camera group for four retakes was assigned from the earlier group EXIF and participant confirmation. Two p06/p07 deep hard captures had unconfirmed origins and were excluded. Four superseded p08/p09 hard-shadow versions were retained for provenance. The primary files have no extra p-suffix. Writer, paper, device and environment changed jointly.

## Preparation

RGB inputs are oriented using EXIF, cropped to the reviewed text region and rescaled to 1280 pixels wide. Ground truth follows the physical lines and retains the spelling `lables` on p07. A vertical morphological opening reduced errors from ruled lines in initial proposals. Reviewers corrected the boxes on source photographs before restoration and recognition. All methods share those fixed boxes. The original run's final inputs are `prepared-final/` and `synthetic-final/`.

## Selection and evaluation

Each clear page supplied seven synthetic shadows by changing one factor at a time, yielding 28 synthetic inputs and 42 total inputs. Four candidates combining window multiplier 6 or 10 and smoothing σ 1.5 or 3 were scored only on the four real tuning shadows. Selection minimized pooled tuning CER, breaking ties with WER and then synthetic tuning PSNR. The chosen multiplier 6 and σ = 3 gave 2.78% real tuning CER. Gamma remained 1, maximum gain 8. The fixed baseline used window 31 and σ = 3.

The prespecified methods were `none`, `fixed`, `stroke_aware`, `docres`, `adaptive_only`, `adaptive_mask`, `no_adaptive_window`, `no_mask`, `no_color` and `gamma_095`. The first four are the primary comparison. Both splits included all ten. There were 200 tuning and 220 test method/input combinations, 3,860 evaluation lines and a separate 168 tuning lines for parameter selection.

TrOCR used fixed pretrained weights, greedy decoding, batch size 8 and 96 maximum new tokens. Primary CER/WER use lowercase text, normalized whitespace, punctuation removal and total per-line edit counts. Raw scores are retained. PSNR/SSIM use aligned synthetic inputs. Reported runtime includes only restoration.

## Commands

From the root on Windows PowerShell with the project virtual environment, use a fresh run directory.

```powershell
.\shadow_removal\run_study.ps1 -CaptureDirectory data/shadow_capture_extension -OutputDirectory outputs/shadow-extension-rerun -TuningObjective real_cer -AllTestAblations -ReviewMetadataDirectory outputs/shadow-extension-study-20261115/audit
```

The reviewed metadata supplies the report's context and protocol. To rebuild the report from an existing complete run without model inference, run `python -m shadow_removal.pilot_report --root outputs/shadow-extension-rerun`. The [results](EXTENSION_RESULTS.md) and [archived measurements](results/README.md) can be read independently of the run environment.
