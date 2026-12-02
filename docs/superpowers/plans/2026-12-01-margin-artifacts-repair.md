# Margin artifact repair implementation plan

**Goal:** Remove independently certified paper-edge and hole artifacts from automatic rows while retaining real writing, then compare V10 with fixed V9 on all six branches.

**Architecture:** Shared image-only margin-object evidence is typed for whole-candidate review only. Bounded local paper-edge evidence may remove fully explained false rows. Production cleanup retains V9 with a weak-stroke halo guard. Geometry/restoration and the recognizer stay fixed.

**Tech stack:** Existing NumPy/SciPy/scikit-image/Pillow, synthetic pytest controls and the current local TrOCR environment.

## 1. Preserve and diagnose

- [x] Freshly hash current55 numerical sources against V9 and save their exact bytes in `work/geometry-crosspage-v10/before-source` before edits.
- [x] View actual p09-soft GS/GBS first crops, p08-clear GBS blank last crop and p09-deep GBS top crop. Record full processed-image context and existing decisions, without new OCR.
- [x] Save numerical/image-only evidence for the domain-abstention and contaminated text-union root causes in the V10 work directory.

## 2. Independent margin objects

Files: create `geometry_correction/margin_objects.py` and focused tests; modify `geometry_correction/row_cleanup.py` and `geometry_correction/tests/test_row_cleanup.py` only where the shared evidence is consumed.

- [x] Reproduce certified filled-hole continuation, partial C-shaped holes and false blank-row contamination with small synthetic images. Include isolated C/O/I/l/1, bullets/dots, weak prefixes and connected text counterexamples.
- [x] Implement repeated near-edge columns using independent image text cores, plus observed terminal lobes in the certified corridor. Keep uncertain C-shaped holes unaccepted; preserve conflicting text, split and crossing components.
- [x] Evaluate new whitening/body-mask variants as image-only ablations, reject their regressions, and retain V9 cleanup/gutters with weak-stroke halo protection. Never use ROW-only object masks to authorize whitening or new slicing; check input immutability and exact pixel reconstruction.

## 3. Bounded local edge/row review

Files: `geometry_correction/paper_domain.py`, `geometry_correction/automatic_lines_v3.py`, and their focused tests. Coordinate the shared `margin_objects.py` contract with step2 before changing consumers.

- [x] Reproduce scale-disagreement with a consistent local margin and genuine weak/short-row counterexamples. Keep global paper-domain acceptance unchanged.
- [x] Retain only locally certified boundary evidence; use it with shared margin-object masks for whole-row rejection. Preserve a candidate if any independent text/protected support remains unexplained.
- [x] Verify retained guide coordinates/order, diagnostic mappings, empty/single-row cases and fallback abstention; do not use reference counts or branch labels.

## 4. Freeze and compare

- [x] Run focused synthetic tests, independently inspect the changed shared code and actual native crops, and retain failed image-only candidates.
- [x] Run the full project suite after the final numerical sources settle; capture matching before/after test hashes.
- [x] Adapt the V9 study tools under `work/geometry-crosspage-v10`: same28 inputs/168 restoration controls, three separate main cohorts,42 summaries and4308-key immutable seed. Use ordinary verified storage aliases with progress and persistent per-file proofs.
- [x] Re-extract all168 branch records and bind every actual image to the byte freeze. Review all3 changed complete contacts and critical native guards; verify the other165 complete RGB/guide identities. Approve this frozen evidence before one final fixed OCR invocation. The procedural order clarification preserves the original protocol.
- [x] Independently recompute168 normalized/raw metrics and42 summaries and verify all identities, the actual receipt and honest timer scopes. Do not modify policies using new scores.

## 5. Deliver

- [x] Produce cohort tables, complete paired regressions, native saved-image figures and an offline report; review every generated figure and validate links.
- [x] Save a complete persistent execution and compact repository results, update progress with the actual completion date, preserve V9 history and verify the delivered copies. No commit/push is part of this request.

## Actual outcome and remaining limits

On December1,494 project tests passed on the unchanged final57-source candidate. All168 current extractions/1464 crops were checked, followed by one TrOCR invocation for17 new exactRGB keys. Independent DP recomputed168 records and42 separated summaries. p09soft GS/GBS remove the paper-corner falsefirst row9→8; extension CER is2.9307%→2.2484% and5.6598%→5.5668%, respectively. No paired normalized/raw CER/WER increases, but local GBS pocket→packer remains a word-level tradeoff.

The elaborate whitening and independent-body cleanup routes were rejected. p08clear blanktail, p08soft firstfake row, p09deep C-shaped holes/paper corner and in-row mat remain. All7pages are seen development data; this is not a fresh holdout or universal ink-retention proof. Full actual results, all paired records, failed image-only candidates and SHA evidence are retained. Complete repository delivery passed its final file gate; previous V9 history is byte-preserved.
