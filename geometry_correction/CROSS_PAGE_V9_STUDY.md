# V9 prefix and paper-background regression protocol

The user requested p09 prefix recovery and S-branch paper-corner/background repair using existing data, followed by another six-branch comparison. The fixed parent is V8 (`geometry-crosspage-v8-20261130`), whose completed result SHA-256 is `cfb541f059be15275111c278e81c9e417c19da2ea7f22c578bc76116874850b5`. V8 and earlier evidence remain unchanged. No new capture, model training, repository clone/pull or weight download is required.

## Fixed controls

Keep all28 V8 prepared whole-frame RGB8 inputs at maximum side1280, their H matrices/output shapes and all168 restored PNG/float arrays. Geometry estimation, dense G rendering, S/B implementation/configuration, recognizer and the eight model files are fixed. Reuse is conditional on exact source/configuration, prepared-input and restoration payload checks. Every branch receives fresh shared extraction on its actual final rounded RGB8 canvas; inherited restoration clocks are not new measurements.

Raw uses the same current automatic proposal, isolation and cleanup as other branches, without whole-page restoration. Do not use capture filenames, branch names, reference transcriptions, expected counts or OCR text to decide line eligibility or cleanup. There is no per-image best-branch selection.

## Development and freeze

Diagnose and repair from actual image evidence and synthetic controls before new OCR. The extent repair must retain valid reachable prefixes without letting incompatible components invalidate the entire recovery or bridge a gap. Row corridor, ownership, reach, no-shrink and global row-order protections remain.

Line-only paper evidence may describe a nonquadrilateral region. It must preserve an explicit raster/polygon coordinate frame, visible-boundary and cross-scale evidence, independent strong/weak text coverage and safe abstention. Existing trusted quadrilateral support remains preferred; the new domain does not authorize a perspective transform. Protection must reach the final crop, including whitening and subsequent gutter slicing. Keep failed image-only candidates and known limits in the development ledger.

Run the relevant synthetic tests and inspect actual prefix/body/background crops, including old I/A and strong-perspective negatives. Run the complete suite after the numerical sources settle. Freeze all current sources, including any new helper, configurations, full references, automatic guides and actual RGB crop keys before one final recognition run. Known V8 predictions motivated this work; new V9 predictions must not select policies.

## Data and separate scoring

| Main cohort | Captures | Physical pages | Characters | Words | Reference line instances |
|---|---:|---:|---:|---:|---:|
| Original real |11|3|4044|726|92|
| Extension real |14|4|6449|1147|127|
| Original semi-mixed |3|same original3|1103|199|25|

All seven physical pages are development data. This is a fixed-candidate regression, not a new holdout or writer-independent test. The semi-mixed inputs preserve the V8 real-medium-parent H provenance and are not additional physical pages. Repeated captures are correlated.

Run Raw, G, G→S, G→B, G→S→B and G→B→S on every input:168 records. Keep the three primary cohorts separate. Report four predeclared secondary subsets (original five tilts, original three medium tilts, extension four clear and extension ten shadow captures), yielding42 summaries. Join complete reference lines and all predictions in actual order; retain missing, extra, zero-row, unavailable and failed records with full-reference uncapped CER/WER. Correct counts alone do not establish localization or ink completeness.

## Recognition, timing and independent review

Seed the exact4096-key V8 cache, retaining every historical value. Keep the same local TrOCR files/settings: CPU/four Torch threads, float32, greedy, batch8 and maximum96 new tokens. Reuse predictions only for exact RGB shape/bytes. Record actual verified model/Torch/Transformers storage paths without changing their contents.

Measure fresh extraction and the recognition body/internal crop-read/decode/cache/scoring loop separately. Keep UTC spans and `perf_counter` measurements distinct; do not infer suspension or other causes when they disagree, and do not claim end-to-end latency from inherited or partial clocks.

Independently recompute all168 normalized/raw metrics and42 grouped summaries with a separate Levenshtein implementation. Check the anchored parent, frozen source/input/restoration identities, source-pixel/crop/cache keys, model settings and single completed final recognition receipt. Display saved-output comparisons and every paired regression; the report must not turn artifact consistency into a claim of universal ink preservation.

## Completed execution and storage recovery

The completed run is dated December1,2026; `geometry-crosspage-v9-20261130` remains its stable study identifier. The full persistent, independently verified execution is `outputs/geometry-crosspage-v9-20261130/verified-execution` in the chat workspace. The parent directory retains the original prepared outputs and the display report; use the `verified-execution` child for frozen-file verification.

All168 extractions finished before the original process was interrupted while hashing artifacts. Recovery copied existing outputs and checked their identities without rerunning extraction or selecting policies from new OCR. It retained3095 frozen artifacts,55 numerical sources,168 PNG/float pairs and1466 actual crop RGB keys. Among storage aliases,495 crop files were verified by exact decoded RGB shape/bytes and selected payload SHA; equality to the original PNG encoding is not claimed where no original encoded digest was available. The original total preparation timer remains unknown; recovery checks are timed separately.

One storage preflight rejected a V9 review file mistakenly mapped as a V8 audit file before constructing the model or creating an OCR receipt. That mapping was removed, the72 required parent aliases were rechecked, and the failed evidence was retained. One completed model run recognized212 new unique crop keys, preserving all4096 historical values in the4308-key final cache. Source policies stayed fixed. The independent checker subsequently recomputed all168 normalized/raw scores and42 summaries on the persistent execution. See `CROSS_PAGE_V9_RESULTS.md` for all cohort tables, regressions, image evidence and verification records.
