# Background rows and connected ink repair

The user explicitly authorizes fixing the two remaining error types and rerunning all six branches with existing data and no retakes. Proceed in this chat; no additional approval, commits, downloads, model training, or restoration retuning are needed.

## Evidence and selected design

The previous curved-row study is the direct comparison. It preserved background rows near paper/mat boundaries. g03 enhanced front/clear pages have false top rows; g02 raw has paper/mat ghost rows. The existing padded paper support or full-frame fallback permits these candidates. Versioned `automatic_lines_v3.propose_guides(image)` will review V2 candidates using image-only interior paper/row evidence, reject only supported nontext cases, and retain reading order. Diagnostics preserve every V2 candidate, measured evidence, decision/reason, and final-to-candidate mapping. Prefer this bounded review to rerunning/tightening the entire paper finder, which could suppress true edge/faint/short lines.

For connected ink, the actual g02-medium GB component joins `around` and `stood`; majority ownership moves lower-word strokes up. The whitespace separator itself can detour through a word. Versioned `connected_lines.isolate_lines(image,guides)` reuses the current curved geometry and applies a multirow-core gate: only components supported by credible ink cores from multiple rows are split with graph ownership. Single-row descenders/dots remain whole. Every affected foreground pixel has one owner and is conserved, with original/final per-row counts and replayable owner map. Avoid globally assigning by nearest curve, which would cut true descenders. Keep existing V2 detector and curved module unchanged; new dispatch only in the combination study.

## Boundaries

No reference, expected line count, filename/page identity, human crop/ROI, OCR output, or new metric enters either algorithm. Source-grid processed RGB or white only; no resampling, repair/inpainting, duplicated dark ink, or return to pre-enhancement pixels. Any uncertainty or lack of multirow evidence keeps the conservative historical behavior and records a reason. Detection decisions may change proposal counts, but final slots must all remain in evaluation, including false/empty/error rows; references are never shortened.

## Evaluation and safety

Use the same 14 inputs and84 branches. Byte-copy original restoration float/PNG; retain154stage diagnostic values. Direct V3 baseline plus3011-entry compatible OCR cache. Keep11real,5overlappingtilts,3medium,3semi groups separate (24summary rows). Only3seen physical pages, no new holdout or generalization claim. Preserve prior outputs/photos and rejected unscored candidates.

Before OCR: meaningful synthetic tests for true short/edge/faint rows, paper/mat artifacts, genuine descenders, cross-row bridges, empty rows, pixel identities; full suite; actual84 image contacts/overlays, targeted crossing components, and previous leading/tail checks. Then independent pre-check and frozen numerical sources/inputs/crops/QA/models. OCR once after approval from image QA; if I/O interruptions occur, preserve immutable partial predictions and audit all starts. A byte-identical temporary I/O mirror and same-byte installed-version runtime read cache can prevent known macOS cold-file read failures. Final independent metrics/cache/provenance audit and report all improvements, ties, regressions, and residuals. No score-driven retuning.
