# V2 G/S/B order pilot design — 2026-11-28

User authorized local V2 G→S→B vs G→B→S on existing data and asked whether retakes are necessary. Continue the previously proposed combination study; no further approval/commit or photo acquisition is required for this exploratory comparison.

Use11 existing complete geometrycaptures plus3 fixed semi-synthetic variants, one from each existing medium capture. Added degradation is the existing ShadowSpec default multiplicative illumination, followed by existing reflected GaussianPSF sigma1.2, then one uint8PNG quantization. No noise. These inputs retain realgeometry and unknown original camera degradation; they are NOT new realcaptures or pristine clean-reference synthetics. Keep original pageIDs and transcripts; no PSNR/SSIM claim. Do not pool synthetic and real scores.

Six branches raw/G/GS/GB/GSB/GBS. All start with the same complete prepared1280-scaleRGB. Geometry uses the existing frozenV2 H/outputcanvas and common dense cubic/white renderer, no GTcorners/redetection. S uses shadow extension-frozen selected multiplier6 config. B uses pilot_selected adaptive tiled384/64/35cap/TV.002 config and exact iterationtable. Transfer to RGB fullpage1280 is declared; no retuning or claiming previous crop calibration universallyvalid.

G computed once. Each module consumes the actual float32 preceding output; no PNG roundtrip betweenmodules. Cache exact prefixes G/GS/GB. Save float stage arrays+hashes/diagnostics and uint8 previews. Final uint8PNG is the only detector/line/OCRsource: run frozen image-only proposals independently per branch, then frozen V3 isolation directly on thatprocessedgrid. Never sample untouched nativephotos afterS/B. No count/ROI/text/OCR inputs to restoration or detection. NativeV5 G2.00% is historical, not the new Gcontrol.

All detections/whole references retained.0rows=empty page/fullref;1row=ownbbox; joint isolation rejection=bbox forALL detections; module failure propagates only dependent branches and scores empty predictions, no identity success. Adaptive estimates differ byorder and are logged; this is complete algorithmorder comparison, not pure fixed-filter commutativity.

Freeze numericalsource/config/input/actualcrops/model beforeOCR. Same8-file fixedTrOCR greedybatch8/96tokens/CPU4threads; exactRGBcache only withmodel/source/settingsidentity. Primary pagejoin CER/WER includes extras, missing and order; uncapped. Separate real11/fivetilts/pairedrealmedium3/addedmixed3 summaries. All3pages seen, repeated views not independentpages. No new heldout/generalization claim.

Tests must expose swapped/bypassedS/B with noncommuting fakeoperators, mutation/shape/failure propagation, directfinalimage extraction,0/1/allbboxfallback, and separateweighted metric totals. Independent imageQA beforeOCR + finalnumeric/hash/link checks. No changes to frozenexistingalgorithms or historicalresults.

Currentdata suffice for order feasibility/seen-data harm-benefit evidence. Additional real mixed-degradation captures are useful for stronger ecologicalvalidation, not a prerequisite to this run. Existing deblur/shadow sourcephotos are archived but absent on thisMac; missinglocalassets alone is not a reason toretake. Do notcount reuseddeblur/shadowclear pages twice.
