# V10 paper-edge and punch-hole repair

The user authorized another bounded repair and six-branch experiment on existing data, with no retakes. V9 is the immutable parent: completed results SHA `fe6e1369a3afe2dfb290bd72ce3c062b5399f5a0e801a4e8ef6275fe4a2ff0e9`, freeze SHA `6662bcacb7d4088ec7aa7bc7daac9911185916333e9f611e3547291c1346aac9`. All55 current numerical sources were freshly matched to V9 and saved before modification under the chat workspace's `work/geometry-crosspage-v10/before-source`.

## Image findings and approach

Actual p09 soft-shadow GS/GBS first crops contain the sheet edge, mat and a punch hole. Their global raster domains disagree across scales, so V9 correctly abstains from authorizing a whole-page mask; row review then lacks independent background evidence. The p08 clear GBS extra last crop contains blank ruled paper, a hole column and the frame. That false row expands the text union to the bottom of the page and prevents the existing hole-column continuation test. In some p09 branches, background chains also contaminate the union's left edge.

Keep the existing global paper-domain thresholds. Add independent, local evidence for visible paper margins and repeated margin objects. Reject a whole candidate only when all relevant visible support is explained by certified nontext evidence and no independent strong/weak text or protected component conflicts. Use the same evidence to whiten certified clutter within retained crops, then retain existing evidence-based gutter slicing. Source pixels outside accepted masks are copied exactly; there is no new resampling.

Lowering global domain agreement would authorize incomplete shadow regions. Globally relaxing disk fill or using expected line counts would confuse C-shaped writing, bullets and genuine text with holes. Those alternatives are excluded from this implementation. The new evidence must not depend on sample IDs, branch names, transcriptions, expected counts or OCR predictions.

## Shared evidence and safety

- A focused `margin_objects.py` helper may certify a repeated near-edge column from multiple strong filled-disk seeds, similar size/alignment and approximately regular spacing, with continuation outside independently supported text cores. Detector row unions are not independent text truth.
- Only within an independently certified column may partial/C-shaped hole components be considered. Isolated loops, dots, bullets, short/faint words and components connected to writing remain protected. A component is retained in full when ownership or text overlap is uncertain.
- Paper-edge evidence may survive global-domain abstention only as a local, explicitly bounded witness. It must not turn into a replacement whole-page transform or authorize unrelated cropping.
- Independent strong/weak text witnesses, split-component and raster crossing protections must veto both whitening and slicing. Coordinate frames, actual removal masks, rejected evidence and decision reasons remain explicit.
- Keep uncertain cases unchanged. Correct line count or successful artifact checks do not establish complete ink preservation.

## Image-led scope refinement

Development ablations showed that broad propagation from a possible weak glyph through an entire background network canceled valid V9 gutters without cleaning the target crops. That conservative whitener is retained as a failed candidate, not enabled as the production default. Keep the V9 cleanup path; evaluate a tightly validated independent-body fallback only where the old body corners conflict, and protect weak non-object writing from hole-mask dilation. Already active valid paper cleanup must not be replaced globally.

Separate physical-object identity for whole-row review from permission to whiten source pixels. A certified filled seed may explain a background candidate even when a separate cleanup-specific uncertainty prevents whitening it. Actual writing and short/wide weak-word witnesses remain vetoes. Such row evidence explicitly cannot authorize pixel cleanup or slicing.

In the p08 GBS target, visible lower holes are merged with a paper-edge dark spine into one tall component rather than being individually weak. Row-only evidence may use multiple **observed** dark lobes within an already certified column and its adjacent terminal spine. Local inner-disk/annular contrast and dark occupancy must meet the established strong-hole criteria at a seed-relative scale, with observed size/pitch consistency. Do not invent periodic slots, extrapolate an unobserved full-page column, treat the entire spine as a disk, or promote this evidence to whitening. Negative controls include connected weak writing, C/short words, untextured stripes and printed rulings.

## Evaluation

Reuse all28 V9 inputs, H/output shapes and168 restored PNG/float controls under exact identities; re-extract every branch on its actual final pixels. Keep original real11, extension real14 and derived mixed3 separate, with the same four secondary subsets and42 summaries. These are seven seen development pages. Seed exactly4308 historical V9 predictions, reusing a value only for an exact RGB-shape/bytes key. Freeze numerical sources, tests, references, guides and crops before one final fixed-model recognition run; no policy tuning from new V10 scores.

Synthetic checks cover false paper edges, repeated filled/partial holes, blank ruled rows, interior writing, C/O/I/l/1, dots/bullets, faint prefixes, connected glyphs, partial pages and missing evidence. Review actual p09 soft rows, GBS body crops and old prefix/strong-perspective guards before OCR. Run the full suite after numerical sources settle. Independently recompute all168 normalized/raw scores and42 summaries, verify source/input/restoration/crop/cache/model identities, and report every paired regression alongside improvements. Preserve V9 and unrelated work. No clone/pull, commit/push, weight download or new data collection is needed.


## Completed production decision (December1)

The conservative new-whitener and independent-body alternatives were rejected by image-only QA. The final production route keeps V9 cleanup plus a weak-stroke halo guard; shared physical margin evidence is whole-candidate-review-only and cannot whiten or slice pixels. p09soft GS/GBS remove the first false row9→8. Remaining p08blanktail, p08soft firstfake anddeep C-hole/mat cases are explicitly retained. See ../../../geometry_correction/CROSS_PAGE_V10_RESULTS.md for the actual six-branch outcomes, local word tradeoff and evidence limits.
