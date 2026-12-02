# Curved row and leading-word repair

The user authorized implementation and a complete six-branch rerun using the existing data, without retakes. This is an extraction revision of three seen pages, not a held-out evaluation. Preserve the previous region study and its results.

## Diagnosis and choice

Strong-perspective g03 crops place We/One/Another in the preceding row; some guides also begin to the right of the true first word. The current independent overlapping-window ridge estimates can jump almost one line near the left edge. More padding cannot resolve wrong row ownership.

Use image-supported, continuous local row tracking, anchored inside the supported text and extended conservatively toward the ends. Then recover bounded components along the curved row instead of assigning them against a straight guide. Preserve count, order, short-row support, paper/clutter rejection and explicit fallback diagnostics. Prefer this over widening every box (admits neighboring rows), or a second image warp (adds interpolation and changes the pixel protocol).

## Architecture and contract

Create `geometry_correction/curved_lines.py` and its tests. Keep `automatic_lines_v2.py`, `text_region.py`, `line_extent.py` and historical `line_extraction.py` unchanged. Its API accepts only the final processed image and the image-derived ordered guides. No sample names, reference text, expected line count, manual regions, OCR or scores may guide the algorithm. Return source-grid RGB-or-white crops, per-row source bboxes, source-coordinate curves/seams, ownership/extension diagnostics and overlay. Keep the existing zero/single-row and whole-group bbox failure policies in the study driver.

Only the combination driver's extraction dispatch changes. Copy all 84 final float/PNG outputs and stage diagnostics from the immutable original restoration study. Compare against the immediately preceding region study; reuse its compatible 2,383-entry exact-RGB OCR cache. Use the same fixed TrOCR model/settings and all existing references, extra detections, empty pages and failures.

## Verification and delivery

Test ordered continuous tracking, curved leading components, row ownership, short rows, clutter, input validation and source-pixel conservation. Before new OCR, inspect all 84 overlays/crops and 14 contact sheets, explicitly check the g03 strong leading words, g02 medium words and previous tail/short-row regressions; freeze numerical source/config/input/model/output hashes and record unresolved failures. Preserve rejected unscored drafts. Run OCR once on the frozen version and independently recompute all page metrics and 24 group/branch rows. Real 11 captures, overlapping tilt/medium subsets and semi-synthetic 3 captures remain separate. Report improvements and regressions with the previous study as the direct baseline. No commits, retakes, model-version changes or new dependencies are needed. Existing fixed runtime files may be rehydrated or re-fetched only at their pinned revision/SHA; record availability recovery before scoring.
