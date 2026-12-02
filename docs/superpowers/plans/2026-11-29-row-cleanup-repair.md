# In-Crop Background Cleanup Implementation Plan

> For agentic workers: execute authorized fix in this chat. Parallel implementation, image QA and independent protocol; root integrates and runs frozen evaluation.

**Goal:** Remove supported mat/punch-hole pixels inside existing crops while protecting real ink, then compare six branches on existing data.

**Architecture:** Versioned row_cleanup after unchanged V4 proposer/isolator; keep every guide/bbox/shape/slot, only old nonwhite pixels may turn white. Retain all old code and outputs.

**Tech Stack:** Existing Python/NumPy/SciPy/Pillow/scikit-image/pytest; fixedlocalTrOCR; offlineHTML/Matplotlib.

- [x] Read callers/actual V4 clutter; distinguish unrecognized holes from analysis-only filtering, choose conservative component masks over blanket gutters.
- [x] Save/self-review design and stage exact inputs/config/manifest/directbaseline/cache in new study.
- [x] Implement geometry_correction/row_cleanup.py + meaningfultests for paper uncertainty/crossingglyphs/shorts/O/dots/bullets/repeatedholes/immutability/fixedshapes/exactmasks; all84image-onlyprobe, no OCR.
- [x] Integrate after joint/zero/single/fallback extraction in framework/combination_study.py, write84cleanup.json and run.cleanup_policy. Preservebaseextraction modes/diagnostics; testhandoffs/slots/errors.
- [x] Run .venv/bin/python -m pytest -q, save log and finalsourceSHA after image-onlydevelopment.
- [x] Prepare NEW from originalrestorationcache; exactV4detector/guides/bboxes/shapes/slots,84float/PNG and154stagecontents unchanged.
- [x] Review all changed masks and 14 contact sheets: four changed sheets freshly viewed, ten byte-identical to previously viewed V4 sheets; check predeclared clutter/ink windows and prior57/18/12/1066pixel checks. Preserve unscored rejected drafts and classify proxy losses honestly.
- [x] IndependentPRE exactactualremovedmask/reasons/unchangedbytes/geometry/slots/refs/8models/config/sources/cache/oldoutputs; mergeimageQA andfreeze before OCR.
- [x] Run fixedTrOCR via verifiedsamebyteTEMPinput/runtime mirrors, exactRGBcache3057; actualinvocationlogs and3outputbytecopyback; no numericalchanges afterscores.
- [x] IndependentPOST recompute84pageCER/WER/24microgroups/cacheunion/freeze/masks/history. Retainallnegatives andexistingfailures.
- [x] Full offline report/directV4figure/source-alignedcleaningexamples/results/protocol/reproduction; compactframework/results/v5-cleanrows; check exactcopies/links/images/updatecurrentdocs/checklist.

Repo /Users/charleszhng/Documents/Codex/Handwritten_Doc_OCR_253
Study /Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/pipeline-v5-cleanrows-20261129
Restoration /Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/pipeline-study-20261128
Directbaseline /Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/pipeline-v4-ownership-20261129

No git, retakes, training, new dependency/model versions or externalwrites. Routinechoices and rerun authorized.

Completed 2026-11-29 (America/Los_Angeles): 318 tests passed; independent PRE/POST and final delivery verification passed. Six-branch CER comparison: 1 improved / 81 unchanged / 2 worsened. V5 is retained as an ablation, not recommended as the default OCR cleanup; V4 remains the OCR baseline. No new OCR-driven tuning, photos, restoration runs, downloads, commits or pushes.
