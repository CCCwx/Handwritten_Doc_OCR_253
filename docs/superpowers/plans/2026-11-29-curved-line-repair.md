# Curved Line Repair Implementation Plan

> For agentic workers: execute the authorized fix in this chat; use independent implementation, image diagnosis and protocol review.

**Goal:** Repair curved-row ownership and leading-word clipping, then compare all six branches on the same existing inputs.

**Architecture:** Add a versioned source-grid curved isolator, preserve all earlier extraction implementations, and change the combination driver dispatch. Restore no images again: copy the exact original 84 float/PNG outputs and stage diagnostics; use the previous region study for comparison and compatible OCR cache.

**Tech Stack:** Existing Python, NumPy/SciPy, Pillow, pytest, fixed local TrOCR and offline HTML/Matplotlib.

- [x] Read extraction callers, previous results and inspect actual strong-perspective crops; establish wrong-row ownership rather than assume padding.
- [x] Save the design, select continuous image-supported tracking over blanket padding or a second warp; self-review scope and image-only API.
- [x] Implement `geometry_correction/curved_lines.py` and `geometry_correction/tests/test_curved_lines.py`; retain per-row bboxes and same-grid source-or-white pixels. Test curved leading words, neighboring ink, unsupported short-row windows and invalid guides.
- [x] Change only extraction dispatch/mode in `framework/combination_study.py`; update its affected tests. Run `.venv/bin/python -m pytest -q` from the repository root and preserve its output.
- [x] Prepare new `outputs/pipeline-v3-curve-20261129` with exact copied inputs/configs and prior region results/cache. Run `.venv/bin/python -m framework.combination_study --study STUDY --reuse-restoration-from ORIGINAL --prepare-only`; reject stale destination directories.
- [x] Generate `framework/combination_curve_report.py` contact sheets, review all 84 proposals/crops and all14 sheets, record known source-coordinate leading/tail windows only as QA (never algorithm input). Preserve any rejected draft without running new OCR.
- [x] Independently verify restoration byte identity, source-grid crop pixels, complete references/slots, model/config/source hashes and historical preservation. Freeze the approved numerical version and QA before scoring.
- [x] Run `.venv/bin/python -m framework.combination_study --study STUDY --resume`; only exact-RGB cache hits may skip inference. Independently recalculate every CER/WER and all24 weighted summaries, preserving regressions and failures.
- [x] Produce full offline report, direct previous/current figures and concise results/reproduction docs; verify links/images, copy compact artifacts into `framework/results/v3-curve`, update current project docs and complete this checklist.

The original study is `outputs/pipeline-study-20261128`, the direct comparison baseline is `outputs/pipeline-v2-region-20261128`, and all paths are relative to `/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an`. No git operations, retakes, training, model-version changes or dependency-version changes are part of this implementation.

Runtime availability: original fixed TrOCR placeholders hydrated and passed original hashes. Three same-revision/SHA fallback files were downloaded in parallel, never installed or used, and redundant copies removed; the receipt is frozen in the study.

OCR completion: 84 records / 24 summaries / 657 prediction slots passed the independent post check. Actual new inference was 296+0+332=628; final raw timing is last-invocation-only. A byte-identical temporary input/runtime read cache was used; see the study runtime addendum.

Delivery complete: full report refreshed, offline links/images checked (657 crop slots, two figures, zero broken targets), compact artifacts byte-checked, all 137 frozen evidence files unchanged. The full suite passed 275 tests. Numerical post verification and final delivery verification both passed. No browser-render, held-out-page generalization, or complete-run speed claim is made.
