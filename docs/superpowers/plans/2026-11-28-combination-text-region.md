# Combination text-region repair implementation plan

**Goal:** Repair false background/ruling rows and clipped words, then compare raw/G/GS/GB/GSB/GBS on existing inputs.
**Architecture:** Versioned image-only detector and extent helper; unchanged restoration arrays/configs, source-grid isolation, fixed OCR and page scoring. New output folder preserves old results.
**Tech stack:** Existing NumPy/SciPy/skimage/Pillow/PyTorch environment; no installs or model retrieval.

- [x] Inspect all callers, old failures, source-grid extraction and study/cache contracts; document accepted design.
- [x] Create `geometry_correction/automatic_lines_v2.py` with image-derived body/paper constraints and nontext row rejection; retain `automatic_lines.py` for old consumers. Add focused synthetic tests with no transcript/count input.
- [x] Create `geometry_correction/line_extent.py` with component-supported first/last-word recovery and conservative row-band bounds; add tests for disconnected punctuation, neighbor rows and empty evidence. Integrate once in the new detector.
- [x] Extend `framework/combination_study.py` with `build(study, reuse_restoration_from=None)` and CLI `--reuse-restoration-from`, preserving parent float/PNG bytes and stage records. Reset all extraction statuses and rerun every branch. Add tests forbidding restoration calls and checking inherited source/config/timing provenance.
- [x] Run focused tests and full suite; freeze numerical sources. Copy existing manifest/inputs/configs and compatible OCR metadata/cache into `outputs/pipeline-v2-region-20261128`; prepare all84 new extractions from immutable old processed images.
- [x] Review all14 six-column sheets and84 full pages before OCR, including the known first/last-word failures and remaining mistakes. Save frozen visual QA and independent pre-OCR proof; do not use new CER for detector selection.
- [x] Run fixed OCR on new exact-RGB crops with historical cache. Independently recalculate all84 results and24 weighted summaries, including extras/empty slots/full references.
- [x] Deliver old/new paired figures, offline HTML report, reproduction commands, compact results and repository docs. Record limits and all remaining failures; no commit/push or new capture request.

Commands from repo: `.venv/bin/python -m pytest -q`; prepare with `.venv/bin/python -m framework.combination_study --study NEW --reuse-restoration-from OLD --prepare-only`; after the QA freeze run the same module with `--study NEW --resume`; generate the report and verify its local links.

Self-review: fixed restoration and fixed OCR isolate the extraction change; six branches all use the same revised detector. No synthetic/real pooling, fresh-heldout claim, reference-driven row cleanup, unrecorded failures, or source-photo modification.

Completed 2026-11-29: final source ccc323fe…,248 tests;84 records/24 summaries/657 prediction slots; independent numerical, image and offline-report checks passed. Two unscored development drafts retained before any new OCR. No new photos/downloads/training/commit/push.
