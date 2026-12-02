# Geometry implementation verification — 2026-11-19

## Environment

Mac, Python 3.13.5, NumPy 2.1.3, SciPy 1.15.3, scikit-image 0.25.0, Pillow 11.1.0, pytest 8.3.4.
The repo-local `.venv` uses existing system scientific packages and jiwer 4.0.0 / rapidfuzz 3.14.6 installed locally.
Editable installation and the `rectify --help` entry point were checked. No model/data download, clone, pull or LFS fetch occurred.

## Checks

- 31 Geometry tests: unordered/invalid corners, forward/inverse annotation mapping, original-coordinate recovery after detector downscaling, RGB range and channels, input immutability, Pipeline shape changes, explicit skip/strict failure, Hough/RANSAC broken-boundary recovery, clipped-corner rejection, manifests/splits, safe CLI output, synthetic transforms, retained failures and OCR line denominators.
- Full suite: **115 passed**. Earlier baseline failures caused by missing jiwer were resolved by installing that existing project dependency in `.venv`; existing scientific algorithms were not changed.
- OCR denominator test uses a fake recognizer only. It verifies handling of missing lines and failed images, not TrOCR inference or accuracy.
- `git diff --check` passed.

## Numerical study

`python -m geometry_correction smoke --output NEW_DIRECTORY` evaluates 8 inputs × 4 methods = 32 records.
Four ordinary projective views, one boundary gap, one clipped corner and two blank controls are derived from artificial repeated marks.

| Method | Rectified | Skipped | Explicit processing errors |
|---|---:|---:|---:|
| none | 0 (8 identities) | 0 | 0 |
| contour | 4 | 4 | 0 |
| confidence_guided | 5 | 3 | 0 |
| no_fallback | 3 | 5 | 0 |

The improved method's accepted cases have mean corner error 0.002916 of the input diagonal (about 0.292%).
This mean includes successful cases only; skipped cases are recorded separately. It is not an all-input accuracy or a generalization estimate.
The blank and clipped controls are correctly skipped in this fixture suite. No general guarantee for arbitrary real photographs follows.
Boundary-gap and clipped-corner cases were used during implementation development, including tightening the per-edge support floor to 0.65.
No threshold or result here is independently validated on held-out real handwriting pages.

Saved artifacts include inputs, the synthetic manifest, run config/source hashes/dependency versions, all per-method diagnostics and images, CSV/JSON results and a self-contained HTML report.
The final contact sheet was visually inspected for crop preservation, corrected perspective and unchanged skipped inputs.

## Not yet validated

- Real Geometry photos, pencil preservation, curled-page recovery and author/device generalization.
- Actual TrOCR inference, CER/WER, automatic line segmentation and G/S/B combinations.
- DocRes dewarp. Requires upstream source, DocRes weights and the additional MBD checkpoint; dense coordinate mapping needs its own integration.
- Controlled score/skip ablations beyond the current `no_fallback` comparison.

See COLLECTION.md for the first three-page, fifteen-photo capture batch. Freeze development settings before using new test pages.


## Real handwriting/OCR pilot — 2026-11-23

- Supersedes the earlier no-real/OCR status above; the November19 numerical evidence remains historical.
- Fixed local TrOCR loaded on CPU after the user authorized selective model retrieval. All8 fixed model files match the repository source/checksum records; no model fine tuning. Torch2.9.1, Transformers4.57.6.
- Full suite: **121 passed**. New regressions cover ruled/text/internal illumination boundaries, exterior seams, textured background intrusion, a local bulge with ink outside a false straight edge, and line-crop availability including failures.
- 11 main full-page inputs:7 tuning(g01/g02),4 test(g03). Four separate challenges and8 artificial inputs;4 methods per input =92 formal records,44 real main records and368 OCR line predictions.
- Every main saved CER/WER was recomputed from reference/prediction text. All345 output PNGs verified;22 original photo hashes unchanged; prepared pixels/manifests/source frozen before g03 inference and rechecked unchanged.
- Heldout all methods CER11.66%, WER17.06%; guarded rectifies1/4 and skips3. All32 heldout line bboxes remain available, but strong perspective remains unsolved. The accepted near-frontal clear view loses some blank/perforated margin. No observed OCR gain.
- No real PSNR/SSIM, automatic segmentation, DocRes dewarp, or G/S/B combination claims. MBD checkpoint/CPU/dense mapping integration remain missing.
- Self-contained report and machine-readable verification are in the chat outputs/geometry-study-20261123 directory; see RESULTS.md for the absolute local report path and scope. HTML offline structure and images verified; browser rendering not verified.


## V2 exploratory comparison on seen data — 2026-11-23

- Added bounded seeded-region proposals, weak-edge candidates, constrained strong-side refinement, and a pre-opening compact-mark witness applied to every improved candidate source. Contour baseline stayed exactly unchanged on all15 current photos.
- Full suite130passed; targeted strong-positive assertion passed; generic region/crop tests include35/45/55-pixel protrusions and verify actual ink plus mapped annotation availability.
- Five complete main tilts now all rectify with42/42 line crops. Eight of11main inputs rectify, three skip; all92main line crops remain available per method. Four challenges separately skip.
- Primary OCR did **not** improve: v1confidence206/3963=5.20%, v2confidence524/3963=13.22%; five-tilt subset194/1801=10.77% versus517/1801=28.71%. G03strong includes insertion hallucinations andCER109.78%, retained without clamping.
- Raw/contour22method outputs andOCR files exactly match v1. All44mainCER/WERrecords/368linepredictions recomputed;92formalrecords and345PNGs verified. All709old study files and22originalphotos remain unchanged.
- This is seen-data development, not a newheldout test. Source, unchanged prepared pixels, annotation manifests, fixedOCR and code policies recorded in frozen.json.
- Visual QA confirms body text preserved but mapped axis-aligned bboxes can mix rows; a single masked-polygon diagnostic is separate and still does not solve OCR. No global rowdeskew or crop-protocol changes were merged into the main result.
- Regioncenter prior and compact-mark witness have explicit scope limits; no arbitrary-scene or universal stroke-retention guarantee. NoDocRes or multistage pipeline claim. SeeRESULTS_V2.md and chat outputs/geometry-study-v2-20261123.


## V3 matched line-processing comparison — 2026-11-23

- Added image-only manually guided line isolation and one-pass native-source sampling; page detectors, V1/V2 H, source/prepared images, guide polygons, fixed references and TrOCR were kept unchanged. No new photography or model retrieval. Native mode changes sampling, resolution and image-derived isolation masks, so it is not a pure interpolation ablation.
- The initial full matrix is preserved in `evaluation/`. Image QA found real g01 row8 tail loss despite low CER. A guide-span support rule fixes local ridge borrowing beyond a short final row. The source-pixel regression fails the initial frozen extractor and passes the final rule. No refined OCR was used to choose the rule.
- All11 captures × prepared/native × raw/V1/V2 were image-reviewed before refined OCR:66 cases,552 isolated line crops,22 whole sheets. Independent final parity confirms all552 final crop pixels exactly match that approved QA set;644 QA files remain unchanged. Pixel parity was checked after inference and is recorded separately from the actual pre-inference policy/QA freeze.
- Full suite **153 passed** (23 targeted line-processing cases). Git whitespace check passed. No detector changes or default automatic segmentation/routing were introduced.
- Final132 records /1104 line slots /12 matched protocol-geometry cells; all1104 crops available. Independent verifier recomputed all primary+raw text scores and24 weighted summary rows.276 archived bbox predictions and33 H/image pairs replay exactly. All552 native crop boxes have complete nearest source-center support; no unsupported nonwhite pixels.
- V2 CER: all11 old bbox524/3963=13.22%, prepared isolation44/3963=1.11%, native isolation20/3963=0.50%. Five tilts old517/1801=28.71%, final9/1801=0.50%. G03strong393/358=109.78% to3/358=0.84%. Matched native-isolated raw is17/3963=0.43%, so this is an extraction/sampling repair without an established Geometry OCR advantage.
- Final15 source files and8 model files match their freezes and current code. All1359 V1/V2/photo files and1585 initial-matrix files remain unchanged. Refined run inferred161 changed unique crops; identical RGB crop bytes reused only under matching model/recognizer/settings checks.
- All pages are seen development data; manual row count/order/ROIs remain required. Faint-ink completeness is not guaranteed by support/pixel checks. No DocRes, physical ratio recovery, automatic whole-page line detection or G/S/B claims.
- Offline main report, matched tables/crops, frozen code/model hashes, initial negative results, source/prepared data, image-QA freeze,153-test record and reproduction instructions: chat `outputs/geometry-study-v3-20261123/`. Independent `verification.json` and `refined-pixel-parity.json` distinguish numeric/provenance checks from visual ink review. HTML links/images were checked offline; browser rendering was not verified. SeeRESULTS_V3.md.


## V4 expected-count-free automatic rows — 2026-11-28

- Added full-frame image-only automatic proposals, post-freeze guide-agreement scoring, and a matched page-OCR study/report. Detector takes only pixels, not count/ROIs/corners/text; originalpageH/V3sampler/isolation/OCR remain unchanged. No new photos, model retrieval or installs.
- Full suite172passed20.57s (19new tests); unknown count/order,0/1row, nonmutation, geometric merge/split diagnostics, retained extras/deletions and3proposals/2refs with all-row bboxfallback tested.
- Before firstOCR, detector policy and actual33cases/293crops were frozen and visually reviewed. Pixel/frame checks pass; **automatic ink completeness does not**: g03strong firstwords/neighbor capitals are visibly wrong. All5jointfailures use disclosed bboxfallback on every detection; no false rows removed.28sets use fixedV3isolation.
- Actual fixedlocalTrOCR inferred184unique new crops, preserving293auto slots plus276exactarchivedmanual slots. Independent finalverification passes66records/12summaries/569slots,14source and8model hashes, current pixels/matrices/manual controls,529preOCRfrozen artifacts,5362oldstudy files and22originalphotos unchanged.
- Primarypagejoins retain every predicted row and complete reference, totals4044/1838 chars, separate from supplemental linewise3963/1801. Autoall11CER: raw1131/4044=27.97%,V11117/4044=27.62%,V273/4044=1.81%. Five tilts raw643/1838=34.98%,V256/1838=3.05%. Exactlinecounts7/11→11/11; V2manualpageCER20/4044=.49%.
- Net gain is conditional on automatic finder and includes page extraction/background suppression, not isolated perspective correction. Two g02cases contribute969/1058=91.59% of character-error reduction. Allpagesseen; no newblind/generalization claim. Countagreement notstrokecompleteness. Nativecrop support includes some whitepadding outsidecamera support; no unsupportednonwhitepixels found.
- MainHTML, predictions, overlays,3reportfigures, reproduction instructions and verification are in chat outputs/geometry-auto-study-20261128; repo figures/compact66recorddata are under results/v4-automatic. SeeRESULTS_V4.md. HTML/local links/images checked; browser rendering not verified.
- DocResreadiness separately identifies exact pinned source/main+MBDpayloads, missingmodules, CPU/device port and densebackwardgrid contract; mainweight still134Bpointer. NoMLmodel/download/install/parity/inference result is claimed. G/S/Bandcrop-onlyablation remain unrun.


## V5 actual CPU DocRes / common dense controls — 2026-11-28

- User authorized selective necessary model downloads and local use of existing photos. Retrieved20 selected upstream files at d3e3a18c7c7ad10e4615ca2eb6a10f83128d8560 and fixed DocRes183260711B/MBD712981585B checkpoints (896242296B total); no clone/pull/full LFS fetch/new photo/training. Original134B pointer archived. Community-mirror sizes/SHA verified; equality to upstream OneDrive bytes remains unverified. Licenses retained.
- Added only OpenCV4.11.0.86/einops0.8.1 to project venv; pip check clean. Torch2.9.1/NumPy2.1.3/fixed8-file TrOCR unchanged. Safe weights_only CPU state loading, strict actual keys; models cached once, eval/FP32/4 threads. No torchvision or upstream legacy CUDA environment required.
- Added DocResGeometry with official448/256 mask/prompt/residual/15blur coordinate protocol, canonical cv2 linear/black result and dense output-to-input XY artifact. Added common dense full/body sampler: bilinear field queries, half-pixel native lift, one RGB cubic B-spline sample, bounded ROI/chunks/memory, white invalid/outdomain/outsource positions. Finite folds retained, diagnosed, never repaired. Reflection/zero Jacobian fixtures remain visible rather than being erased.
- Important protocol change: ALL4 raw/V1/V2/DocRes rerun common sampling and frozen V4 image-only proposals/V3 isolation. Analytic H becomes inverse XY field. V4 fast-H cubic is a different kernel; no historical1.81% control mixed with new DocRes. Canonical linear/black preview is separate from primary common/white OCR input.
- Full suite193passed19.90s;19 new geometry cases cover preprocessing/exact100 mask, zero-residual official edge behavior, pixel centers/nonuniform scaling, projective inverse direction, shared RGB sampling, support, folds, resource guards and full-reference failures. Model retrieval regressions cover MBD replay and tracked LFS-pointer hydration. No final numerical edits after test/source freeze.
- Independent upstream AST oracle matches3 fake-forward preprocessing/postprocessing fixtures exactly. Saved real neural arrays for all11 captures replay mask/prompt/grid/canonical with maximum error0. This checks pinned CPU pre/post logic, not CPU-vs-CUDA network-output equivalence.
- Before first OCR, all44 fullframes/385 actual crops image-reviewed. Independent checks replay54868480 preparedRGB pixels,142317216 native-support pixels and4741 nativeRGB probes;33 analytic fields/11 canonical images exact. Source/body RGB-or-white checks pass for385 crops, but ink completeness does not: g02clear leading letters are missing in both fullframe renderers, g03strong has true interior folds, plus fixed automatic firstword/neighbor/background failures. All retained without OCR-driven cleanup.
- All44 groups completed:385/385 crop slots;39 isolated groups/5 all-row bbox fallbacks. Actual TrOCR inferred198 new unique RGB crops; compatible884-entry cache reused only by exact pixel/model/code/settings identity. Primary joinedpage metric scores full references/all detections, allows CER>100; denominators4044/1838 chars and726/328 words.
- Independently recomputed44 records and8 summaries: all11 CER raw1083/4044=26.78%,V11069/4044=26.43%,V281/4044=2.00%,DocRes172/4044=4.25%; five tilts V263/1838=3.43%,DocRes144/1838=7.83%. V2/DocRes both have exact counts11/11. DocRes improves g03medium18→0 edits but worsens g03strong28→106; conditional seen-pilot finding, no universal ML inferiority claim.
- Finalverification passes925 pre-OCR frozen artifact hashes, explicitly reuses already-completed full RGB/support proof;21 current/frozen project files,20 upstream files(17Python),2 ML+8TrOCR weights,6329 old archive files and22 original photos unchanged. All11 actual parity entries tied to current debug/grid/image hashes.
- CPU model instance initialization1.233s (filesystem cache may be warm);11-page MBD+DocRes+canonical median1.679s/range1.546–2.549s; excludes common sampling/detection/isolation/OCR. Full preparation peakRSS2314354688B (~2.16GiB).
- Full offline REPORT.html/IMAGE_QA.html, data/grids/crops/predictions, resources, runtime, REPRODUCE.txt, pre- and post-OCR verification under chat outputs/geometry-docres-study-20261128; compact44-record summary/figures under results/v5-docres. HTML links/images/structure checked offline, not actual browser rendering. SeeRESULTS_V5.md. No commit/push performed.
- All3 pages previously seen, only25 distinct handwriting rows/11 repeated captures; no new heldout, independent device/author, curled-page, pencil or physical-ratio evidence. Crop-only, automatic firstword/curve improvements and G/S/B remain future work; no retake required for this round.
