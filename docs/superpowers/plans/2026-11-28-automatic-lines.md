# Automatic line detection implementation plan

**Goal:** Run existing11 complete captures without manual line count/ROIs, against the same frozen V3 manually guided control. Deliver actual OCR, count/miss/extra diagnostics, images and reproducible results. No new capture or implicit data/model retrieval.

**Architecture:** Keep V3 page H, original/prepared pixels, isolation and native sampling unchanged. A new full-frame image-only proposal function emits ordered quads without receiving annotations or text. The evaluator inverse-maps proposals into original prepared-input coordinates for V3 one-pass native sampling and applies the same V3 source-grid isolation. Ground-truth guides enter only geometric scoring after crops/policy are frozen. Primary OCR scores whole-page joins for both automatic and archived manual controls; it includes every predicted row and complete reference. Page denominators differ from old line-wise CER and are labeled separately.

**Tech Stack:** Existing NumPy/SciPy/scikit-image/Pillow, local fixed TrOCR and jiwer. No extra package needed for automatic baseline.

## Owned files

- New `geometry_correction/automatic_lines.py`: `propose_guides(image)` accepts full-frame RGB/gray and returns image-only guides, diagnostics and overlay. Bound processing/allocation, reject invalid inputs, explicitly return zero proposals. No reference count, manual ROI, transcripts or OCR input.
- New `geometry_correction/line_matching.py`: ordered geometric guide matching plus primary page text metrics; count/miss/extra and merged/split flags are diagnostic, never input to crop generation or OCR.
- New `geometry_correction/automatic_study.py`: fixed dataset/hash snapshot, crop generation, exact-RGB cache/model validation, page/manual comparison and offline report. Zero detections remain empty-page predictions; one detection uses its bbox explicitly; extraction failures retain full-page reference. No silent drop or annotation fallback.
- New `geometry_correction/tests/test_automatic_lines.py`: synthetic rows with varying unknown counts, blank/clutter, dots/descenders/short final rows, read-only inputs; matching miss/extra/merge/split/order; page text scores include all predictions and missing reference.
- Update `geometry_correction/README.md`, `RESULTS_V4.md`, `VALIDATION.md` and project status after verified results.

## Steps

- [x] Inspect repository/current153-test baseline, V3 frozen controls, OCR and sampling contracts; inventory old artifacts before edits. No AGENTS file found in repository/ancestors.
- [x] Implement and inspect image-only full-frame proposals for33 raw/V1/V2 image cases. Use one bounded policy; changes selected by images/synthetic checks before the first OCR, not by reference text or CER.
- [x] Independently implement geometric matching and tests. Primary scoring call is `recognition_metrics([' '.join(reference_lines)], [' '.join(all_prediction_lines)])`; this permits unequal detected/reference row counts while retaining every word.
- [x] Build all crops into a NEW `outputs/geometry-auto-study-20261128/` directory. Copy/hash inputs, H and manual control predictions. Freeze proposal code/config/overlay/crops before loading the model. Reject changed crop bytes/model settings and reuse only exact RGB shape+bytes from a verified identical OCR cache.
- [x] Run fixed local TrOCR on every usable automatic crop. Re-score archived V3 manual controls with the SAME joined-page metric. Save all predicted row strings, count/order matching diagnostics and source support; missing/failed captures remain full-reference empty predictions.
- [x] Run meaningful targeted tests then full suite once final source is stable; independently recompute all metrics/denominators and archive/source immutability. Review line crops for ink loss and neighbor contamination, including g01 row8 and g03 first capitals/cancelled ink.
- [x] Generate offline comparison, per-capture overlays/crops and instructions. Clearly disclose allseen3pages, expected-count-free automatic input, manual control, page vsline metric, and any failures. Keep V1/V2/V3 results immutable.
- [x] Parallel read-only DocRes readiness: verify pinned official source/model/MBD and coordinate/device requirements; produce executable retrieval/run instructions. No weight/source download is included until required concrete dependencies are established.

**Not part of this increment:** New photography, OCR training, speculative routing, new model architecture, unrelated framework refactoring, external messages, commits/pushes, or full-model/all-LFS downloads.

**Completed:** 66records/569slots independentlyverified; automatic raw27.97% vsV21.81% pageCER, exactcount7/11→11/11. Knownfirstword/neighbor-fragmentfailures preserved; allsame3pagesseen.172tests pass;3figures+offlineREPORT+REPRODUCE+source/model/crop checks delivered. DocRespinnedCPU/densemap handoff prepared only, no large assets fetched. No commits/pushes.
