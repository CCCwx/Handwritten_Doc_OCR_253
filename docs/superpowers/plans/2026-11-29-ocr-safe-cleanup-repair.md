# OCR-Safe Cleanup Implementation Plan

> Execute the authorized repair in this chat; parallelize image diagnosis and independent audit. No commits or new photos.

**Goal:** Analyze V5 GS regression, repair the supported nontext margin frame and compare all six branches on existing data.

**Architecture:** Keep V5 whitening and V4 detector/isolation, then conservatively slice a confirmed external hole gutter. Record original and final source boxes; no interpolation; OCR relative resizing changes explicitly.

**Tech Stack:** Existing NumPy/SciPy/Pillow/PyTorch/TrOCR/pytest; offline HTML and Matplotlib.

- [x] Read actual V4/V5 crops and source/callers; preserve previous outputs before changes.
- [x] Save and self-review design, alternatives, limitations and diagnostic/final experiment separation.
- [x] Freeze and run all first-stage interventions plus second-stage full-mask fill and source-only gutter slice; preserve every new prediction and failure.
- [x] Update geometry_correction/row_cleanup.py conservative OCR margin policy and geometry_correction/tests/test_row_cleanup.py; keep supported masks/guards/slots unchanged. Fix driver timing description for this new study before source freeze.
- [x] Run complete pytest suite and capture exact source SHA (331 passed; source unchanged).
- [x] Prepare all 84 branches in new study from byte-identical restoration; image QA all changed masks/crops, compare protection proxies and all 14 contacts using fresh/previous-identical evidence explicitly.
- [x] Independent PRE; freeze final algorithm and all diagnostic evidence, tests, QA, references/cache/model/source/config and numerical artifacts.
- [x] Run fixed TrOCR on six branches using exact-RGB compatible historical cache and byte-identical local mirror; capture actual invocations/timing and copy-back receipts.
- [x] Independent POST: masks/fill estimator/unchanged geometry & text, 84 pages/24 summaries, cache union, source/artifact/model/evidence freeze, old outputs.
- [x] Deliver full offline report against V5 and V4, diagnostic table, fill examples and failures; compact results and current docs; independent review and delivery copy/link checks.

Repo /Users/charleszhng/Documents/Codex/Handwritten_Doc_OCR_253
Study /Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/pipeline-v6-ocr-safe-20261129
Direct baseline pipeline-v5-cleanrows-20261129; secondary pipeline-v4-ownership-20261129; restoration pipeline-study-20261128.

Completed 2026-11-29 (America/Los_Angeles). Final331 tests passed; formal image QA, independent PRE/POST and delivery checks passed. Final GS CER0.84% versus V5 1.36% and V4 1.09%; GS target22→1 char errors. Paired84 versusV5=1/83/0 and versusV4=2/81/1. All357 frozen evidence files/1461 numerical artifacts unchanged; no post-final-score tuning. Two developmental OCR calls/35new keys are separate from final one call/7 re-decoded keys/3.3267s loop. No new photos, restoration reruns, downloads or git operations. Generalization beyond three seen pages remains unverified.
