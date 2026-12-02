# Matched four-method V5 figures

All figures use the complete44-case,11-capture common-dense experiment. CER is the normalized full-page micro-average from all predicted detections and all references; the chart is recomputed from integer edit counts. No inference or source-image edits are performed. Every capture was previously seen, so these are exploratory development results on three pages, not a new blind test.

- `01-common-protocol-cer.png`: raw/V1/V2/DocRes on matched all11 and five-tilt capture sets; count agreement is separate and is not ink accuracy.
- `02-g01-medium-common.png`: the fixed G01medium example, all four common full pages and actual native detection8.
- `03-g02-clear-framing-loss.png`: raw/V2/DocRes full common pages and actual native detections1–3; DocRes loses left ink before extraction.
- `04-g03-strong-fold.png`: V2/DocRes common upper560-output-pixel display crops and actual native detections1–3. Display cropping changes no saved input to OCR. Learned folds and existing guide failures remain.
- `figure-data.json`: exact plotted data, result hash, source-image hashes and final PNG hashes/dimensions.

All4 primary branches share the same cubic B-spline/white renderer and frozen detector/native sampling/extraction/OCR settings. Official DocRes linear/black images are parity-only and are not substituted into these figures or scores. 300dpi PNGs use DejaVu Sans, preserve source aspect ratios, and include the pre-OCR selected negative examples.
