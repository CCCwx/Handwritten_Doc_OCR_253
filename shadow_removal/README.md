# Removing shadows from handwritten pages

Shadow removal helped most when dark shadows obscured the writing. On the camera pilot, a fixed-window correction reduced character error rate (CER) from 8.05% to 1.15% on three photographs of one held-out page. On the separate phone study, it reduced CER from 2.71% to 2.05% on six photographs of two held-out pages. The stroke-aware method improved some individual cases and had more errors than the fixed window across each real test group. The two studies used different tuning objectives and are reported separately.

| Study | Tuning / test pages | Inputs | Detailed results |
|---|---|---|---|
| Camera pilot | p01–02 / p03 | 3 clear references, 9 shadow captures and 21 synthetic variants | [Results and ablations](RESULTS.md) · [Protocol](STUDY.md) |
| Phone extension | p06–07 / p08–09 | 4 clear references, 10 shadow captures and 28 synthetic variants | [Results and ablations](EXTENSION_RESULTS.md) · [Protocol](EXTENSION_STUDY.md) |

## Methods

**Fixed window.** The input is modeled as reflectance multiplied by slowly varying illumination. Morphological closing and Gaussian smoothing estimate a background field. The method divides the image by that field and scales it to the 95th percentile of background brightness on candidate paper pixels. The baseline uses a 31-pixel window, σ = 3, ε = 0.0001 and a shared luminance gain for RGB.

**Stroke-aware normalization.** A Sauvola mask, distance transform and skeleton estimate stroke width. The algorithm multiplies that width by a tuned factor and chooses an odd window bounded to roughly 1.5–15% of the short side. It falls back to page scale if evidence is insufficient. To reduce bias from dark ink, it dilates the mask and estimates missing paper color from the nearest valid pixel before smoothing. Per-channel background correction is optional. The full configuration caps gain at eight and uses gamma 1. The background coefficient of variation is a diagnostic.

**DocRes.** The learned comparison uses a pretrained Restormer, the full-image background prompt, aspect-preserving inference up to a 1024-pixel long side and reconstruction of the illumination field. This adapter differs from the upstream 1600-pixel square resize. Neither study fine-tuned the network. See the [model manifest](../weights/model_sources.json) and [upstream DocRes](https://github.com/ZZZHANG-jx/DocRes).

## Recognition and image quality

All methods use the same reviewed line boxes for each input and frozen TrOCR. Character and word error rates pool line edits over the total reference characters or words. Real pages are unregistered. PSNR and SSIM are measured on paired synthetic images only. Each synthetic sweep varies darkness, coverage or softness around one center: darkness and coverage use 0.25/0.50/0.75, and softness uses 0/0.025/0.070. The generator fixes the angle at 25°, gradient at 0.05, no additional noise and seed `253 + condition index`.

![Real-test character and word error rates by study](results/figures/01_real_test_groups.png)

The camera pilot has 1,218 real-test reference characters and the phone extension 2,727. Panels use different scales. Writer, device, paper and environment changed together between tuning and test in the phone extension.

![Phone test errors by capture condition](results/figures/02_extension_conditions.png)

Deep hard shadows accounted for most of the gain. On ordinary hard-shadow phone images, fixed-window correction increased character edits from 20 to 26.

![Prespecified ablations on real phone images](results/figures/03_extension_ablations.png)

On the phone test group the stroke-aware method made eight fewer edits with text protection enabled than with it disabled. Its 31-pixel window ablation did better than the full adaptive method on these pages, although the ranking reversed on the phone tuning pages.

![Paired synthetic metrics and recognition errors](results/figures/04_synthetic_metrics.png)

On synthetic phone test inputs the stroke-aware method gained 3.62 dB over fixed-window normalization but produced slightly higher CER. The following sweeps share a center and use repeated variants of the same held-out pages.

![Camera synthetic sweeps](results/figures/05_pilot_sweeps.png)

![Phone synthetic sweeps](results/figures/06_extension_sweeps.png)

## Cases illustrating gains and losses

![Camera p03-s3 restoration comparison](results/figures/07_pilot_case.png)

Camera p03-s3 had 46 input character edits. Each primary restoration method reduced that count to five.

![Phone p08 under a deep hard shadow](results/figures/08_extension_gain_case.png)

On p08 under a deep hard shadow, the input had 19 edits, the two classical methods four each, and DocRes eight. Processing also changed background texture outside the page.

![Phone p08 under an ordinary hard shadow](results/figures/09_extension_loss_case.png)

On p08 under an ordinary hard shadow the input had 12 edits; fixed-window, stroke-aware and DocRes had 18, 16 and 15. Both examples use the same physical page. Case selection used the largest fixed-window gain and loss for illustration after testing.

![Estimated background, text mask and gain](results/figures/10_background_diagnostics.png)

The panels show estimates. The gain preview is normalized per image. Direct pixel-level ground truth for stroke preservation was unavailable. The study used ink handwriting, with a single independent camera test page and two phone test pages. The project reports separate pipeline experiments in the [framework](../framework/README.md).

## Running the module

The module accepts grayscale or RGB float32 arrays in [0, 1]. It preserves image dimensions. The classical path runs on CPU.

```python
from framework import Pipeline
from shadow_removal import ShadowConfig, ShadowModule

module = ShadowModule(ShadowConfig())
result = module.run(image)
output, steps = Pipeline([module]).run(image)
```

```shell
python -m shadow_removal restore --input data/photo.jpg --output outputs/deshadowed.png --config shadow_removal/configs/stroke_aware.json --artifacts
python -m shadow_removal docres --input data/photo.jpg --output outputs/deshadowed_ml.png
python -m shadow_removal.build_readme_report --charts-only
```

The artifact option exports the estimated background, text mask, gain preview and the original gain array. Generic CLI configurations differ from the separately frozen study configurations. The [results archive](results/README.md) contains portable metrics, inputs and provenance. See the [capture reference](COLLECTION.md) and [validation record](VALIDATION.md).
