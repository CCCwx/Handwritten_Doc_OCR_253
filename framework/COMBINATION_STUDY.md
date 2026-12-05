# Six-branch study protocol

The study compares raw, G, G→S, G→B, G→S→B and G→B→S. Raw is the prepared camera image. G uses the frozen V2 page transform, S applies classical stroke-aware shadow removal, and B applies adaptive Richardson–Lucy deblurring. The first round tested module order. Subsequent rounds held the restored images and recognition settings fixed while revising how the system extracted lines. [Results across versions](COMBINATION_RESULTS.md)

## Inputs and metrics

The dataset contains 11 photographs of three physical pages. Five photographs form the perspective-tilt subset, and three form its moderate-perspective subset. For each moderate view, one semi-synthetic variant adds the default fixed shadow followed by Gaussian blur with σ=1.2. These variants reuse the parent transform estimated before the added degradation.

| Cohort | Inputs | Reference characters | Reference words |
| --- | ---: | ---: | ---: |
| All photographs | 11 | 4,044 | 726 |
| Tilted photographs | 5 | 1,838 | 328 |
| Moderate-perspective photographs | 3 | 1,103 | 199 |
| Derived mixed-degradation images | 3 | 1,103 | 199 |

The scorer joins all predicted lines in detection order and all references in reading order, then lowercases, removes punctuation and normalizes whitespace. Character error rate (CER) and word error rate (WER) divide total edits by total reference characters or words for the cohort. Each branch uses the full references, including when it returns no lines. Extra, missing and empty detections contribute to the scores. CER can exceed 100%. Each run reports 84 page–branch records and 24 cohort–branch summaries.

All three pages were used in development. The study provides no matched clean target for pixel-level PSNR on real photographs and no independent test of boundary detection under joint degradation. The three variants appear separately from the photographs. The two tilt subsets overlap.

## Restoration and extraction

1. Prepare full-page RGB with a 1,280-pixel long edge. Apply the frozen V2 homography with cubic B-spline sampling and white fill. A conservative skip preserves the page when the boundary is uncertain.
2. Pass each module the preceding module’s float32 image. Share identical G, G→S and G→B prefixes across branches. Intermediate PNGs are for inspection. S takes the stroke-aware settings from the frozen shadow study (window multiplier 6, smoothing σ=3, gamma 1, gain cap 8). B uses adaptive Richardson–Lucy with automatic PSF estimation, 384-pixel tiles, 64-pixel overlap, a 35-iteration limit and the fixed TV/early-stopping table. Both methods estimate parameters from the current pixels, so reversing their order also changes those estimates. B was originally calibrated on grayscale text. [Shadow settings](../shadow_removal/results/data/extension-frozen.json) · [Deblur settings](../deblurring/configs/pilot_selected.json)
3. Quantize the final restored image once to PNG8. Detect and isolate lines on those pixels and pass the resulting crops to OCR. The extractor receives no transcript, expected line count, page ID or manual box. A single detection uses its own box. If joint isolation fails, all proposals fall back to rectangular crops. A failed restoration propagates to dependent branches, with their reference denominators retained.
4. Run fixed local TrOCR using greedy decoding, batch size 8, a maximum of 96 new tokens and four CPU threads. Cache reuse requires identical RGB shape and bytes, model files, recognition code and settings. The 1,280-pixel G control belongs to this protocol. The earlier 2.00% G CER used native-resolution sampling.

The later rounds inspect crops and freeze inputs, code, settings and diagnostics before final recognition. V6 and V7 also used diagnostic OCR on development cases. Those calls and their predictions are recorded separately from the final 84 scores.

## Reading the saved runs

Each version under `framework/results/` contains a compact `summary.json`, figures, verification records and historical replay instructions. The summaries can be reviewed without model files. The original checksums identify the files and report language used at the time of each experiment. In particular, the V6 and V7 image-review decision allowed final scoring after OCR-guided development and made no claim of quality certification or unseen-page validation.

| Version | Study records | What the stage changed |
| --- | --- | --- |
| V1 | [Order study](results/v1-combination/REPRODUCE.txt) | Ran all six branches on the prepared grid. |
| V2 | [Text regions](results/v2-region/REPRODUCE.txt) | Estimated page support and extended line boxes toward supported writing. |
| V3 | [Curved lines](results/v3-curve/REPRODUCE.txt) | Tracked supported strokes along curved lines and updated line isolation. |
| V4 | [Stroke ownership](results/v4-ownership/REPRODUCE.txt) | Rejected background proposals and assigned connected strokes to supported lines. |
| V5 | [Within-box cleanup](results/v5-cleanrows/REPRODUCE.txt) | Whitened supported non-text pixels inside existing boxes. |
| V6 | [OCR-safe margins](results/v6-ocr-safe/REPRODUCE.txt) | Cropped a left margin supported by separated punch holes. |
| V7 | [Raw line prefixes](results/v7-raw-prefix/REPRODUCE.txt) | Allowed an additional left-margin slice supported by off-paper pixels. |

Exact historical replay needs the matching frozen source, prepared inputs, manifest, configuration, historical run and compatible OCR cache from the original execution archive. The compact repository records do not contain all intermediate images or those caches. Absolute paths in the archived instructions identify the machine used for the experiment. Use the paths of your own archive when replaying a run.

The following shows the V7 entry points, from the repository root. Set `STUDY` to a fresh directory populated from the V7 replay inputs and `PARENT` to the compatible restoration archive specified in its replay instructions. The report also expects the previous baseline table and V4 secondary baseline in the study directory.

```bash
python -m framework.combination_study --study "$STUDY" --reuse-restoration-from "$PARENT" --prepare-only
python -m framework.combination_raw_prefix_report --study "$STUDY" --contacts-only
# Review the prepared images and record the pre-OCR verification.
python -m framework.combination_study --study "$STUDY" --resume
python -m framework.combination_raw_prefix_report --study "$STUDY"
```

Preparation records the image plan and provenance under `evaluation/`. Recognition records per-page predictions and edit counts. Historical extraction implementations differ by version. Consult the version’s replay file for the required code and baseline. Timings for inherited restoration stages come from the original run. OCR-loop timings exclude model loading and line extraction. V3 resumed an interrupted run, with 296 then 332 new predictions across two completed decoding loops. V4 decoded 46, V5 decoded 12, V6 decoded seven and V7 decoded two new final-stage crops. In V7 the same two crops had previously been decoded during development.
