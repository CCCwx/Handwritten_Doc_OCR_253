# Conservative in-crop background cleanup

User authorizes fixing mat/punch-hole interference inside rows and rerunning all six branches on existing data without retakes. Proceed in this chat; no redundant approval or git operations.

## Context and chosen approach

V4 removed whole false rows but whole seam-band crops still contain mat/cloth endpoints and punch holes. g03-frontGS has empty old hole diagnostics: its holes were never recognized under the frame-edge guard. Other analysis-only suppression also does not itself remove crop pixels.

Use new geometry_correction/row_cleanup.py after unchanged V4 extraction. Input: final processed image, automatic guides, old crops/isolation/detector evidence. Output: same-size crops, separate cleanup.json and source overlay. Keep exact648slots, order, guides, bboxes, shapes, statuses and references. Only old nonwhite crop pixels may become white; no new source pixels, reconstruction, resizing, recropping or warp.

Paper cleanup requires consistent image-derived paper union and row support; only outside a padded union may be removed. Keep complete components crossing from credible interior ink over the edge, with halo. Hole cleanup requires >=3 similarly sized/aligned/spaced filled disks outside supported text bodies, plus continuation beyond the text vertical span (>=2 disks) to help distinguish aligned bullets or filled O. Single O/openloops/dots/near-edge real ink stay. Uncertain evidence abstains; zero/single rows keep old output with explicit audits. Do not blanket-trim horizontal gutters: that risks isolated words/punctuation and confounds recognition scale. No new learned model/training.

## Contracts and audit

No filename/pageID/reference/expectedcount/humanROI/OCR inputs. Base proposer/connected source and isolation diagnostics stay unchanged. cleanup.json logs each row sourcebbox, input/outputRGBkeys, actualnonwhite-to-white removalRLE, mutually assigned reasonmasks/counts, evidence/protectedcomponents/abstention. Union of reasons must exactly equal actual mask; unchangedpixels equal V4. Zero/unavailable slots retain explicit records. Model/settings/restoration remain fixed.

## Evaluation

Directbaseline/cache V4ownership/3057; byte-restorationparent V1. Same14inputs/84branches;11real and3semi separate,5tilts/3medium overlap; only3seen physicalpages. Meaningful tests for uncertain/confidentpaper, crossingglyphs, shorts/dots/openO/bullets/repeatedholes, source/cropimmutability, exactmaskunion andfixedshapes. Then all84image-onlyprobe, fullsuite andactualimageQA before new OCR.

Preserve57prefix/18word/12tail and1066splitink checks plus predeclared clutter/realink windows. QA windows never enter algorithm and are not completeinktruth. If broad tailforegroundproxies lose paperfold/halo, inspect coordinates and disclose rather than tuning to100%. Review all changed masks/14contacts. IndependentPRE verifies source-onlywhitening/reasons/exactV4geometry/slots/refs/model/cache, then freeze before OCR. Use verified identical local I/O paths and fixedTrOCR once; no score-based retuning. IndependentPOST recomputes84page scores/24micro summaries/cacheunion/freeze/provenance/historicalpreservation. Keep regressions and all old failures; no heldoutgeneralization claim.

## Image-only safety refinement before scoring

The first unscored candidate preserved the existing fixed protection windows but independent whole-image QA exposed a shadow-boundary false paper polygon cutting faint existing text. Preserve that complete candidate, its numerical source and the image failure evidence; it is development evidence, not a blind holdout.

Before paper deletion, every corner of each supported main-chain text-body rectangle must lie in the existing padded paper union; any conflict makes the whole paper cleanup abstain. This is stronger than the candidate detector's partial row agreement and protects complete faint strokes and halos without choosing a new contrast threshold or sample exception. Hole cleanup remains separately gated.

For a consistent paper region, a cross-edge foreground component needs three credible interior pixels and either three pixels reaching an expanded text-body rectangle or a bounded glyph/word size (height at most 1.5 glyph scales with a four-pixel minimum cap; width at most 12 scales). Preserve the complete supported component and its old halo. Long cloth/page-edge components no longer obtain whole-component protection merely by touching a few noisy interior pixels. Isolated crossing glyphs and prefix words remain eligible for bounded protection. Every accepted/rejected component decision is recorded.

Meaningful synthetic regressions expose the old shadow-rectangle deletion and long-edge overprotection; faint near-edge punctuation, detached crossing prefix strokes and all prior conservation tests must pass. Reprobe all84 unchanged V4 crops and independently recheck all image protections before freezing/OCR. Remaining ambiguous cloth is preferred to deleting ink.
