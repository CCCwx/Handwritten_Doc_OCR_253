# Geometry real-photo pilot execution plan

**Goal:** Run an honest first real-photo Geometry study on the existing three pages, preserve source photos and page splits, fix the observed boundary mistakes on development pages, and report what can be established without downloading models.

**Architecture:** Reuse `GeometryModule`, `study.benchmark`, and the shared image/OCR contracts. The original implementation and first real-data run remain archived. Manually reviewed input-coordinate annotations are independent of detector predictions. A frozen source/config snapshot precedes all g03 algorithm inference.

**Stack:** Existing repo Python environment, NumPy/SciPy/scikit-image/Pillow, pytest, and optional locally available fixed TrOCR. No clone, pull, weight download, or new model installation.

## Ordered work

- [x] Archive Geometry source and verify its SHA-256 against the first development run. Keep all 22 input photo hashes unchanged.
- [x] Independently inspect g01/g02: actual line transcripts, page corner approximations, and input line polygons; review overlays. Record curved-edge uncertainty and unknown physical paper dimensions.
- [x] Fix `geometry_correction/detection.py` candidate validation using tuning evidence. Preserve contour baseline. Add regressions in `geometry_correction/tests/test_geometry.py` for ruled/text/background false boundaries, and run existing broken-boundary and clipped-corner checks.
- [x] Reuse uniform whole-frame, EXIF-oriented RGB preparation, maximum side 1280, with no crop or pre-rectification. Save prepared pixels, source hashes, annotation scaling, and preparation settings.
- [x] Compare none, contour, confidence-guided, and no-fallback on seven full-page tuning inputs. Preserve errors/skips; compute approximate manual corner error and line-polygon retention, with explicit definitions and failure examples. Do not call accepted transformation counts accuracy.
- [x] Run the full required test suite and freeze configuration, source hashes, input hashes, method list, scoring protocol, and empty OCR/ML status. Do not select methods or thresholds on g03 results.
- [x] Independently annotate g03 and run its four full-page test captures once under the frozen implementation; retain test failures. Record that this is one independent test page/writer with device/paper confounding.
- [x] Keep four challenge inputs separate from main statistics, with invisible corners left unlabelled. Check conservative skip and text retention only where manual annotation supports a metric.
- [x] Create a self-contained Chinese report and machine-readable results under the chat `outputs/geometry-study-20261123/`; include all methods, incorrect crops, skips, timing, limited evidence, exact source/config provenance, and offline reproduction instructions.
- [ ] Run fixed OCR/DocRes only if the already available environment and local assets are supplied. Otherwise provide a concrete offline handoff using annotated manifests and report CER/WER as unavailable, never placeholders presented as measurements.

## Verification and stopping rules

Use meaningful regression tests for the boundary bug and existing mapping/split/failure-denominator checks. Validate every prepared size, coordinate bound, transcript/line count, and unchanged original SHA-256. Run `git diff --check` and the full suite after implementation changes; do not repeat passing checks without further changes. After freezing, any algorithm change invalidates the g03 held-out claim and requires reporting it as development or obtaining a new independent test set. No commits or pushes are part of this run.

Execution result: fixed OCR was made available after explicit user authorization and has run. DocRes remains blocked on unarchived MBD weights and missing device/dense-grid integration. No algorithm change was made after the g03 freeze. See geometry_correction/RESULTS.md.
