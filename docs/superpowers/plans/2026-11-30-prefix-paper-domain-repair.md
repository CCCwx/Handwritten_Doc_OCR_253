# Prefix and paper-domain implementation plan

**Goal:** Restore valid p09 prefixes without weakening row separation, and use supported nonquadrilateral paper evidence to reject S background rows and crop clutter.

**Architecture:** Shared extent repair; line-only paper-domain support consumed by proposal/review/cleanup; fixed V8 restoration reuse with fresh extraction and one final OCR comparison. No Geometry/S/B or OCR numerical changes.

**Tech stack:** Existing NumPy, SciPy, scikit-image, Pillow, pytest and fixed local TrOCR.

## 1. Baseline and diagnosis

- [x] Save all54 current numerical sources and verify V8 result/POST/cache anchors in the chat workspace `work/geometry-crosspage-v9`.
- [x] Locate p09 T/h before extraction and identify the combined-envelope refusal in `line_extent.py`.
- [x] Inspect S paper-region probes and trace non-four-sided region rejection into proposal and cleanup abstention.

## 2. Shared extent recovery

- [x] Add a synthetic valid-prefix plus incompatible-component case to `geometry_correction/tests/test_line_extent.py`; reproduce the whole-row refusal before repair.
- [x] Modify `geometry_correction/line_extent.py` to preserve safe component additions under the existing corridor, reach/gap and row-order contracts, recording every refusal accurately.
- [x] Run extent/caller tests and view actual p09 Raw/GS plus old I/A and strong-perspective crops. Do not use OCR.
- [x] Remove the independently diagnosed third absolute-brightness blocker in `geometry_correction/curved_lines.py`; retain all curved ownership/shape/distance/ROI protections. Verify the p09-deep GS S in actual crops and regress old pages and dark-clutter controls.

## 3. Line-only paper domains

- [x] Add the smallest image-derived nonquadrilateral domain path under `geometry_correction`, with evidence/coordinate and abstention diagnostics; leave Geometry quadrilateral generation unchanged.
- [x] Integrate it through `text_region.py`, `automatic_lines_v2.py`, `automatic_lines_v3.py` and `row_cleanup.py` only as needed; inspect every caller and polygon/margin assumption.
- [x] Add synthetic partial/nonquadrilateral paper, shadow/text-conflict, faint/short-prefix, hole/bullet and uncertain-domain tests. Keep exact nonmutation and whitening/slicing reconstruction checks.
- [x] Inspect real S false rows, whole body/prefix crops and old-page negatives; retain all failures in the image-development ledger.
- [x] Add the raster-only majority-exterior + texture + no-independent-text whole-row review for mixed paper-edge false rows; preserve old quad behavior, short/weak rows and crossing-component protection. Retain the soft-shadow domain abstention.

## 4. Freeze and evaluate

- [x] Prepare/self-test the V8-parent runner and independent verifier under `work/geometry-crosspage-v9`; validate anchored4096 cache and exact input/H/restoration/source/config reuse.
- [x] Run the full test suite on the final source (409 passed), capture unchanged hashes, and prepare/review all168 fresh extractions. Preparation finished before an interruption during artifact hashing; finish the same outputs through verified storage aliases, with the original total preparation timer left unknown.
- [x] Freeze source/configuration, complete references and actual crop RGB keys, then run one final fixed OCR comparison (212 new unique crops; completed receipt and4308-key cache). No policy tuning from new scores.
- [x] Independently verify168 scores,42 summaries, all complete denominators,3095 frozen files,168 PNG/float pairs,1466 crop RGB keys,55 numerical sources,8 model identities and actual timer scopes on the persistent verified-execution copy.

## 5. Report

- [x] Produce before/after tables and seven visually reviewed saved-image figures; keep three cohorts separate and disclose every regression and remaining failure. HTML link/PNG checks pass; no browser rendering is claimed.
- [x] Update repository results/progress and preserve V8 and all unrelated work. The compact V9 archive includes all168 ordered predictions,42 summaries,all20 pairs with any normalized/raw metric regression,seven reviewed figures,and verification/source records. Final links/copies are checked; no commit/push or new data acquisition was performed.
