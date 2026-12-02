# Shadow text safety implementation plan

**Goal:** Fix image-supported false page acceptance and dark-text/prefix deletion, then measure the fixed candidate on the seven existing pages.

**Architecture:** Two isolated shared-code repairs (boundary veto and row evidence), existing restoration/extraction/OCR functions, a study-local comparison runner, and independent metric/source/crop review. Keep historical artifacts immutable.

**Tech stack:** Existing NumPy/SciPy/scikit-image/Pillow, pytest and fixed local TrOCR.

## 1. Capture and inspect

- [x] Capture the original 54 V7 numerical-source hashes and byte copies in `work/geometry-crosspage-v8/before-source`; verify equality to V7.
- [x] Read the previous cross-page evidence and trace the .48 gates in `automatic_lines_v2.py` and `line_extent.py` and candidate-local witnesses in `detection.py`.
- [x] Assign disjoint boundary, line-evidence and study-protocol ownership; no OCR during image-only development.

## 2. Boundary repair

- [x] Add independent full-frame, image-only compact text-chain evidence and candidate coverage rejection in `geometry_correction/detection.py` (small dedicated helper only if justified).
- [x] Add synthetic shadow-wedge, real-paper containment and nontext-clutter tests under `geometry_correction/tests` before implementation.
- [x] Preserve the original region-mark checks, configuration semantics, input copy and explicit skip behavior.
- [x] Inspect p07-hard and all original/new real captures; record candidate acceptance and rejection evidence without using OCR.

## 3. Dark glyphs and prefixes

- [x] Remove the absolute brightness floor, retain local contrast, and add the shared corroborated grid negative control to the dark-component qualification in `geometry_correction/automatic_lines_v2.py`.
- [x] Add low-exposure, across-shadow and prefix tests, alongside background/ruling/hole negative controls in `test_automatic_lines_v2.py`.
- [x] Reuse the analysis-only grid helper and remove the second brightness floor in `line_extent.py` with tests in `test_line_extent.py`; retain reach/ownership/no-shrink guards.
- [x] Run all affected proposal/extent/v3/isolation tests, then the existing Geometry/framework suite once the final source is fixed.

## 4. Freeze and compare

- [x] Create `work/geometry-crosspage-v8/run_study.py`, reusing shared functions instead of copying algorithms. Validate source parents and exact restoration-cache eligibility.
- [x] Prepare the new real-parent H matrices and all 168 automatic extractions; review prefix/faint text, old mat/hole negatives, and paper boundaries before OCR.
- [x] Freeze candidate sources, settings, inputs, full references and actual crop RGB keys. Keep old-real, extension-real and mixed groups separate.
- [x] Run one final fixed OCR comparison using the existing exact local model and verified software mirrors; retain every failed and extra row. Stop policy tuning once this phase starts.

## 5. Independent review and delivery

- [x] Independently recompute all whole-page CER/WER and grouped counts; verify cache, source/config/model hashes and all consumed output identities.
- [x] Inspect changed real crops and document both wins and regressions, distinguishing valid source pixels from ground-truth ink completeness.
- [x] Produce a concise report, figures and repository result notes with remaining limits. The new four pages remain development data after this repair.
- [x] Update progress links without rewriting historical scores. Leave unrelated work intact.
