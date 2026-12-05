# Frozen V7 cross-page validation

This study evaluates frozen Geometry parameters on existing pages previously unseen during Geometry development. This study freezes all 54 numerical source files against the completed V7 run and evaluates four existing physical pages from the shadow extension. It does not modify the restoration, row detection, ownership, cleanup or OCR algorithms.

## Data and independence

Use exactly the original extension collection's 14 primary real inputs: p06/p07 each have clear, soft-shadow and hard-shadow captures; p08/p09 additionally have the selected deep-hard-shadow capture. Keep the original provenance exclusions and superseded versions excluded. The four pages contain 10/11/8/8 handwritten lines. Across repeated captures, the joined-page scoring denominator is 6,449 normalized characters and 1,147 words per branch.

The new pages, source-photo hashes and transcriptions do not occur in the audited Geometry development manifests or its 22 original/old-version photographs. This establishes a Geometry-unseen cross-page evaluation. However, p06/p07 previously selected S parameters, and p08/p09 were previously scored as S test pages. These are not fully blind end-to-end test pages. Two author/device groups are represented, with author, device, paper and environment confounded; do not claim writer-independent generalization.

The checkout originally omitted these data directories. Only the 14 existing primary photographs (24,729,513 bytes) and original collection/transcripts were retrieved from repository commit `00ddab3dcbc5f4144f8b0bc9ed605deda9c4484b`; Git blob identities and actual LFS payload SHA-256/size were checked. No clone, pull, model download or new capture was performed. The study's `source-acquisition.json` records the exact scope. Original repository data and historical experiments remain unchanged.

## Frozen processing

1. EXIF-orient and convert the original photograph to RGB. Resize the entire frame bicubically to maximum side 1280, with rounded dimensions. Do not use legacy S crops, reviewed line boxes, page corners, reference text, expected row counts or a native-body sampler.
2. Run the unchanged `GeometryModule` on each new prepared image to estimate its own H. Use the default confidence-guided configuration: confidence .78, edge support .65, minimum area .12, fallback enabled, failure policy skip, no physical aspect-ratio assumption. Its preview warp is discarded. The actual G pixels use the same dense renderer as V7.
3. Execute six predeclared branches: raw, G, G→S, G→B, G→S→B and G→B→S. S/B configurations and the B iteration table are byte-identical to V7. Restore each new input; do not inherit old H matrices or restored images.
4. Apply the unchanged V7 automatic row proposals, ownership isolation, conservative whitening and supported gutter slicing directly to each final rounded RGB8 image. Raw uses this same extraction policy, without whole-page restoration.
5. Freeze all prepared inputs, references, automatic H/output/crops, numerical sources, configurations and runner before recognition. Keep the original local eight-file TrOCR model, recognizer and settings: CPU with four Torch threads, float32, greedy decoding, batch eight and maximum 96 new tokens. Reuse predictions only for exact RGB shape/byte keys under identical model/settings.

Raw versus G is the primary paired comparison. The other four branches are fixed secondary comparisons, not a pool from which to select each image's best output. Do not tune V7, delete failing inputs or introduce ground-truth-dependent routing after inspecting this study.

## Scoring and diagnostics

Primary CER/WER join all complete reference lines and all automatic predictions in their original reading order. Preserve extras, unavailable crops, zero-row outputs and module failures, including every reference character in the denominator. Scores are uncapped. Report all14, clear4, shadow10, each physical page and historical S role separately; captures from the same page are correlated.

Report detected/usable row counts and count errors as diagnostics, not as line precision/recall. Correct counts do not prove correct localization. No independent line/pixel masks are available for these pages, so do not report a pixel-level ink preservation rate, corner accuracy, PSNR or SSIM. Clear references are photographed documents, not registered clean targets.

The pre-OCR visual audit already identified 13 Geometry skips and one false acceptance. Eleven skipped inputs have incomplete page boundaries; p08-clear/p09-clear have visible whole sheets but are still skipped. The accepted p07-hard quadrilateral follows a shadow wedge and excludes the first line and right-side handwriting. It must remain a failed rectification in the evaluation, irrespective of the API status string `rectified`. No policy was changed after this observation.

## Timing and verification

Separate the prior Geometry map-estimation timer (which includes its discarded preview warp), actual common dense render/restoration stage clocks, joint row extraction/cleanup timer, full recognition call and its internal timer. The original internal OCR timer includes input reads, prediction, cache writes and scoring; it is not a pure decoder benchmark. Shared-prefix clocks repeat in descendant branches and must not be summed as total work.

The full execution directory was retained in the original local archive. The repository includes the [study runner](results/v7-crosspage/replay/run_study.py), which supports `self-test`, `prepare`, `recognize` and `verify`. It reuses the original combination build/recognition functions and replaces legacy dataset-specific metadata and empty historical summaries, without changing numerical algorithms. Independent reviews, source hashes, preparation equality, model identity, complete scoring, original-source integrity and report links are archived separately.

After all 84 branches and 594 actual row PNGs were prepared, model identity checking stalled while reading the original checkpoint, which the operating system had made a dataless placeholder again. Only that preparation process was terminated, before any cross-page OCR. `finish-prepare` resumes from the unchanged prepared run/plan/artifact hashes, without running restoration or extraction again. The existing ordinary local checkpoint copy and seven existing small model files form an alternate storage directory; all eight fresh hashes must equal V7. The actual model path is recorded accurately. The original historical-run bytes are preserved, and only `ocr.path` is explicitly rebound in a new copy for compatible exact-RGB cache reuse. The 54 numerical sources, model contents, decoding settings, references and prepared outputs remain fixed. See the model-storage recovery/rebinding records and independently checked artifact hashes.

The study supports diagnosis across these new pages and real shadow/background conditions. It is not a new controlled medium/strong-perspective benchmark, a large independent test or proof that all three restoration modules should always run.
