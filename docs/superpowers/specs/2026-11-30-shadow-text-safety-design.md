# Shadow boundary and dark-text safety repair

The user authorized fixing the three failures diagnosed by the frozen V7 cross-page study: false page boundaries around shadows, absolute-brightness component deletion, and truncated row prefixes. The scope is the shared image-only Geometry/line pipeline and its regression experiments. No new photographs, model training, OCR spelling repair, manual ROI or expected-count routing is introduced.

## Design decisions

Keep the original conservative page-boundary checks and pre-opening region-mark witness. Add a separate full-frame compact-text/row-chain witness computed independently of each candidate region. Veto a candidate when its border cuts actual compact strokes on at least two vertically separated credible chains; uncertain geometry keeps the input. Arbitrary exterior dark points do not veto an intact page. This deliberately bounded witness does not certify detached words, one-row cuts or boundaries falling entirely in whitespace; the original enclosed-mark protection remains. Record evidence and rejection reasons. Reject the p07 hard-shadow wedge while preserving established real-page detections and synthetic paper/bulge/texture tests, without capture names, OCR output, reference transcriptions or expected row counts.

For row proposals, replace the background-median <0.48 unconditional deletion with local contrast/structure evidence for dark components. Preserve the existing shape, ruling, punch-hole, page-support, glyph-chain, row-order and maximum-candidate guards. A smooth dark paper neighborhood with a locally supported glyph should remain eligible; arbitrary dark textured background must not be promoted merely because it contains contrast. Original image pixels and OCR input preparation remain unchanged.

Image-only development identified a specific negative control: removing the floor exposes a dark lattice whose surviving vertical-rule fragments can resemble glyphs after horizontal ruling removal. A width-only or PCA-body rule cannot reliably separate those fragments. The final candidate uses Hough evidence within the existing ten-degree range to propose one horizontal direction, then confirms continuous long rules in that direction and its orthogonal direction. Rule length is more than twice the existing maximum glyph height. Removal requires at least three tracks in each direction with actual co-located K3,3 intersections; tracks in separate areas cannot certify one another. The proposer and prefix extender share this analysis-only filter, retain original narrow-glyph semantics, and record removed pixels and corroborating intersections. No mask is applied to the RGB images supplied to OCR. Ink touching a confirmed grid rule can nevertheless disappear from the analysis mask and affect detection or extent; these checks do not establish universal preservation of writing over grid lines.

Let recovered dark components participate in the initial word-chain hull so that whole missing prefixes are recovered by detection. Review the identical hard brightness veto in `line_extent.py`: if it still prevents valid dark prefix recovery, reuse the same small evidence helper there while keeping bounded reach, row ownership, no-shrink and cross-row rejection. Do not expand all rows to full width or relax row identity to hit a known count.

The preferred approach uses local evidence with existing structural guards. Simply lowering the fixed brightness threshold would retain a camera-dependent boundary; globally brightening OCR inputs would change the restoration experiment. Neither alternative is part of this repair.

## Evidence and tests

Add synthetic regressions for shadow edges mistaken as page boundaries, globally dim paper, hard shadow crossing words, row prefixes at multiple exposures, background texture/rules/filled holes, and unchanged input arrays. Run existing Geometry/framework tests, including strong perspective, compact page-bulge marks, dark clutter, graph ownership and cleanup protection. Use saved real pixels to review new proposals and final crops before starting the comparison OCR.

The seven existing physical pages are development/regression data now. Freeze one candidate source/configuration and the produced crop inventory before new OCR. Do not select a policy from cross-page CER or hide failed/extraneous rows.

## Comparison protocol

Compare 168 records: six branches on the original 14 inputs (11 real plus 3 separately reported semi-synthetic mixed cases), and six branches on the 14 extension photographs. Real captures obtain fresh image-only H under the new guard. The three original semi-synthetics retain the established real-medium-parent H provenance: run the new guard on the real parent, then inherit that H, rather than changing the semi-synthetic detection protocol.

Reuse a parent's exact restoration PNG/float/stages only when input bytes, H/output shape, G sampler and S/B configs/code match. Recompute changed G/S/B paths; all 168 branches receive fresh extraction. Keep whole-frame1280 sampling, fixed eight-file TrOCR, greedy/batch8/max96/CPU4, exact-RGB cache semantics and complete-reference uncapped CER/WER. Report original-real11, extension-real14 and mixed3 independently, plus page/condition diagnostics; never pool all captures into an apparent independent test set.

Use existing verified local model/software storage copies to avoid the previous filesystem loading delays. Store actual paths, content hashes and timings accurately. Retain V7 results and source snapshots. No clone, pull or new weight download is required.
