# V8 shadow and text safety regression protocol

This repairs the three failures exposed by the frozen V7 cross-page study: a shadow wedge accepted as a page, dark-paper glyphs removed by an absolute background floor, and missing row prefixes. The seven existing physical pages are now development data. This is a fixed-candidate regression, not a new heldout evaluation. No new photographs, model training, manual boxes, expected-count routing or OCR text repair is used.

## Fixed changes and image-only development

Four numerical source files change. `regions.py` builds full-frame compact text chains independently of candidate page regions. `detection.py` vetoes an improved candidate whose boundary crosses actual strokes on at least two vertically separated credible chains, preserving the original enclosed-mark checks and conservative skip. It is a bounded guard: it does not certify detached words, a single crossed row or a cut entirely through whitespace.

`automatic_lines_v2.py` and `line_extent.py` remove the unconditional local-background median <0.48 veto. Local closing contrast, component shape, page support, punch-hole/ruling, word-chain, row-order, ownership, reach and no-shrink guards remain. Recovered components can contribute the original word hull instead of extending every row to full width.

Removing the floor exposed a dark-grid negative control. The final shared analysis helper requires continuous long horizontal and orthogonal rules with co-located three-by-three intersections before filtering their foreground pixels. Short narrow glyphs retain their original eligibility. The mask is not applied to RGB. Writing touching a confirmed grid rule can nevertheless lose analysis support, so the helper is not universal ink-preservation protection. Rejected width/PCA and vertical-only approaches, including an old-page fake-row regression, remain in the development ledger.

Synthetic tests and actual saved-image inspections precede new OCR. The complete suite passes 362 tests. The candidate, inputs, reference text and actual extracted RGB crops are frozen before one final decoding launch. Known V7 OCR failures motivated this repair; new V8 predictions are not used to choose thresholds or policies.

## Data and separate denominators

| Main cohort | Captures | Physical pages | Normalized characters | Words | Reference line instances |
|---|---:|---:|---:|---:|---:|
| Original real | 11 | 3 | 4044 | 726 | 92 |
| Extension real | 14 | 4 | 6449 | 1147 | 127 |
| Original semi-mixed | 3 | Same original 3 | 1103 | 199 | 25 |

Every input runs Raw, G, G→S, G→B, G→S→B and G→B→S: 168 records. Do not pool the three main cohorts. Four predeclared secondary groups are original five tilts, original three medium tilts, extension four clear photos and extension ten shadow photos; seven groups × six branches produce 42 summaries. Repeated captures are correlated. The extension pages previously participated in S development/testing and now also Geometry development.

## Processing and exact reuse

Keep the V7 prepared whole-frame EXIF-oriented RGB8 images at maximum side 1280. No native-body sampling or physical A4 assumption is introduced. Estimate H afresh on all 25 real images with the unchanged default configuration. The three semi-mixed inputs inherit the newly checked real medium-parent H, maintaining their original protocol rather than independently detecting on synthetic contamination.

Reuse parent restoration PNG/float arrays and stage records only after exact input, H/output shape, G sampling dependencies and S/B code/config checks. A changed H requires fresh downstream G/S/B restoration. Every one of the 168 records receives fresh automatic extraction on the actual rounded final RGB8 image. Raw still runs the shared extraction, without whole-page restoration. Reused restoration timing is explicitly inherited, not reported as a new measurement.

Keep the same eight-file TrOCR model, recognizer bytes, float32 CPU/four Torch threads, greedy decoding, batch eight and maximum 96 new tokens. Seed the unchanged 3579-key historical cache; reuse only exact RGB shape/byte keys. Existing ordinary local model/software mirrors avoid dataless filesystem reads; record actual model/Torch/Transformers paths and verify their established content identities. No clone, pull or new model download is needed.

## Scoring, evidence and timing

Join all complete reference lines and all automatic predictions in actual order. Retain extra, missing, zero-row and failed outputs and use uncapped CER/WER with the complete denominators above. Report per-record regressions as well as improvements; do not select the best branch per image. A correct row count does not establish correct words, crop boundaries or cross-row ownership. There are no independently annotated corner/ink masks for pixel-level accuracy claims.

Report geometry estimation (including its discarded preview warp), inherited versus fresh restoration stage clocks, fresh joint extraction/cleanup, the measured recognition body and its internal crop-read/decode/cache/scoring loop separately. The body timer starts after initial freeze/model-file checks and Torch import; retain UTC spans separately rather than assuming they agree with perf_counter. Shared-prefix branch clocks must not be summed as total work. Do not claim measured end-to-end latency.

The study lives at `outputs/geometry-crosspage-v8-20261130` in the original local archive. Its replay runner reuses the shared restoration, extraction and recognition functions. A separate verifier uses its own Levenshtein implementation to recompute all 168 normalized/raw scores and 42 summaries, validate anchored V7 parents, exact cache/crop keys, frozen source/configuration, restoration identities and actual model/runtime settings. Report generation reads saved artifacts only and never invokes algorithms or OCR.
