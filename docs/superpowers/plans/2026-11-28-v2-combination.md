# V2 three-module comparison implementation plan

**Goal:** Run actual localCPU raw/G/GS/GB/GSB/GBS on the authorized11 existing captures and3 separatelyreported addedmixed variants; deliver honest order/benefit results without retakes.
**Architecture:** Frozen V2 preparedRGB geometry; existing selected S/B modules with actual floatintermediates; finalprocessedimage directly into frozen automatic extraction and fixedTrOCR. Cacheprefixes only by actual sharedstage; preserve failures/fullrefs.
**Tech stack:** Existing NumPy/SciPy/skimage/Pillow/Torch/Transformers/jiwer, no installs/downloads/newmodel.

- [x] Audit APIs, selectedconfigs, scale/provenance, localassets and priorprotocols; agree routine design from user-authorized nextstep.
- [x] Dataowner preparesoutputs/pipeline-study-20261128 inputs11+3, configs and exact oldarchive/photo inventory; inspect addedshadow+blur beforeOCR. No sourcephoto changes.
- [x] Root createsframework/combination_study.py: restoration_graph preserves actualfloat chain and dependentfailures; extract_final consumesfinalpixels directly; build freezesstagearrays/diagnostics/crops, recognize validatescache/model andscoresallrefs; summarize separatesfour groups/sixmethods.
- [x] Independenttestsowner writesframework/tests/test_combination_study.py coveringnoncommutingorder/nooriginalbypass/inputimmutability/shape/failures/0,1/fallback/extras/groupweightedmetrics. Run focusedtests, thenfullsuite once finalnumericsarefixed.
- [x] Reportowner createsframework/combination_report.py: sixcolumn detectionordersheets, allpage refs/predictions/diagnostics, separatetruegroups, source/model/failure/scale disclaimers and offline links; inspectactual84cases beforeOCR.
- [x] Root runs --prepare-only withnewoutputdirectory and frozenS/Bconfigs, retainsall84cases withoutpixelpolicytuning. Independentactualimage/hash/chain checks before --resume.
- [x] Root runs fixedlocalOCR onactualcrops withcompatibleexactRGBcache; save84records/24weightedsummaryrows. Independentreviewer recomputesallmetrics/fullrefcounts/stagechain/crops/model/source/oldarchives.
- [x] Generate3–4scientificPNGfigures, offlineHTML/reproductioncommands andsummaryJSON; copycompactartifacts into framework/results/v1-combination. UpdateREADME/TODO/validation. No commit/push or broader routingselection fromseendata.

Commandfromrepo: .venv/bin/python -m framework.combination_study --study ABS_NEW_ROOT --prepare-only
Then imageQA/sourcefreeze; .venv/bin/python -m framework.combination_study --study ABS_NEW_ROOT --resume
Report: .venv/bin/python -m framework.combination_report --study ABS_NEW_ROOT [--contacts-only]
Tests: .venv/bin/python -m pytest framework/tests/test_combination_study.py -q
Fullsuite: .venv/bin/python -m pytest -q

Self-review: no extra model, parametersearch, GTguidedsegmentation, truePSFforrestoration, oldnative-scoremixing, newblindclaims or synthetic/real pooling. New experimentalrunner/report isolated; oldnumericalalgorithms unchanged.
