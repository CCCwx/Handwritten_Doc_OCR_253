# V10 · Paper corners, punch holes and page-level OCR

V10 removed a paper corner that both G→S and G→B→S had mistaken for a ninth line on p09 in soft shadow. Both branches retained the eight handwritten lines. On the 14 extension photographs, G→S improved from 2.9307% to 2.2484% CER, and G→B→S from 5.6598% to 5.5668%. G→S→B kept the lowest CER on this cohort at 1.8142%. On the original 11 photos and the three semi-synthetic inputs, all six branches kept their V9 scores.

## Protocol and interpretation

G denotes page geometry correction, S shadow removal and B deblurring. Raw omits page restoration but uses the same row extraction, isolation, cleanup and OCR. CER and WER sum character and word edits across complete pages, divided by their corresponding reference lengths. All predictions are joined in reading order, including extra detections. Missing lines, empty pages and processing failures retain their reference text. No branch was selected using the transcript or expected row count.

The original pilot has 4,044 reference characters, 726 words and 92 lines across captures. The extension has 6,449 characters, 1,147 words and 127 lines. The three semi-synthetic inputs have 1,103 characters, 199 words and 25 lines. They derive from the same three original sheets. Each cohort was scored separately. Multiple captures of one sheet are correlated, and the four secondary subsets reuse these inputs.

All seven sheets had been seen in development. Twenty-eight input images and page transforms, 168 restored RGB and float outputs, S/B settings and the eight-file TrOCR model were fixed from V9. We reran all 168 row extractions. The new rule rejects an entire proposed line when the local paper edge and margin objects account for it. Evidence for a hole at a row tip does not authorize cutting or whitening handwriting. Pixel cleanup retained the V9 rules with extra protection around weak strokes.

The final V10 comparison had zero processing failures. Two records improved in both normalized CER and WER and 166 were unchanged. No record had worse normalized or raw page CER/WER. At word level the p09 soft-shadow G→B→S prediction changed *pocket* to *packer* even as total page edits fell from 30 to 24. The reference, both predictions and all four metrics are available for every pair. [168 paired records](results/v10-margin-artifacts/records.json) · [42 summaries](results/v10-margin-artifacts/report-summary.json) · [Paired regressions](results/v10-margin-artifacts/paired-regressions.json)

## Original pilot: 11 real photographs from three pages

| Branch | CER V9→V10 | WER V9→V10 | Character edits / reference | Word edits / reference | Detected / reference rows | Failures | CER better / equal / worse |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 3.09%→3.09% | 7.44%→7.44% | 125→125/4044 | 54→54/726 | 92→92/92 | 0→0 | 0/11/0 |
| G | 0.91%→0.91% | 3.03%→3.03% | 37→37/4044 | 22→22/726 | 92→92/92 | 0→0 | 0/11/0 |
| G→S | 0.84%→0.84% | 3.17%→3.17% | 34→34/4044 | 23→23/726 | 92→92/92 | 0→0 | 0/11/0 |
| G→B | 0.94%→0.94% | 3.31%→3.31% | 38→38/4044 | 24→24/726 | 92→92/92 | 0→0 | 0/11/0 |
| G→S→B | 0.96%→0.96% | 3.17%→3.17% | 39→39/4044 | 23→23/726 | 92→92/92 | 0→0 | 0/11/0 |
| G→B→S | 0.96%→0.96% | 3.17%→3.17% | 39→39/4044 | 23→23/726 | 92→92/92 | 0→0 | 0/11/0 |

## Extension: 14 real photographs from four pages

| Branch | CER V9→V10 | WER V9→V10 | Character edits / reference | Word edits / reference | Detected / reference rows | Failures | CER better / equal / worse |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 2.62%→2.62% | 7.06%→7.06% | 169→169/6449 | 81→81/1147 | 127→127/127 | 0→0 | 0/14/0 |
| G | 2.62%→2.62% | 7.06%→7.06% | 169→169/6449 | 81→81/1147 | 127→127/127 | 0→0 | 0/14/0 |
| G→S | 2.93%→2.25% | 7.41%→6.71% | 189→145/6449 | 85→77/1147 | 129→128/127 | 0→0 | 1/13/0 |
| G→B | 2.26%→2.26% | 6.45%→6.45% | 146→146/6449 | 74→74/1147 | 127→127/127 | 0→0 | 0/14/0 |
| G→S→B | 1.81%→1.81% | 5.93%→5.93% | 117→117/6449 | 68→68/1147 | 127→127/127 | 0→0 | 0/14/0 |
| G→B→S | 5.66%→5.57% | 9.94%→9.85% | 365→359/6449 | 114→113/1147 | 132→131/127 | 0→0 | 1/13/0 |

## Three semi-synthetic inputs derived from the original pages

| Branch | CER V9→V10 | WER V9→V10 | Character edits / reference | Word edits / reference | Detected / reference rows | Failures | CER better / equal / worse |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 66.82%→66.82% | 83.42%→83.42% | 737→737/1103 | 166→166/199 | 20→20/25 | 0→0 | 0/3/0 |
| G | 61.74%→61.74% | 80.90%→80.90% | 681→681/1103 | 161→161/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→S | 15.96%→15.96% | 25.63%→25.63% | 176→176/1103 | 51→51/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→B | 31.10%→31.10% | 44.72%→44.72% | 343→343/1103 | 89→89/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→S→B | 13.33%→13.33% | 22.61%→22.61% | 147→147/1103 | 45→45/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→B→S | 13.60%→13.60% | 22.61%→22.61% | 150→150/1103 | 45→45/199 | 25→25/25 | 0→0 | 0/3/0 |

## Secondary subset: five complete pilot tilts

| Branch | CER V9→V10 | WER V9→V10 | Character edits / reference | Word edits / reference | Detected / reference rows | Failures | CER better / equal / worse |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 6.15%→6.15% | 13.41%→13.41% | 113→113/1838 | 44→44/328 | 42→42/42 | 0→0 | 0/5/0 |
| G | 1.20%→1.20% | 3.05%→3.05% | 22→22/1838 | 10→10/328 | 42→42/42 | 0→0 | 0/5/0 |
| G→S | 0.92%→0.92% | 3.35%→3.35% | 17→17/1838 | 11→11/328 | 42→42/42 | 0→0 | 0/5/0 |
| G→B | 1.14%→1.14% | 3.35%→3.35% | 21→21/1838 | 11→11/328 | 42→42/42 | 0→0 | 0/5/0 |
| G→S→B | 1.31%→1.31% | 3.96%→3.96% | 24→24/1838 | 13→13/328 | 42→42/42 | 0→0 | 0/5/0 |
| G→B→S | 1.14%→1.14% | 3.66%→3.66% | 21→21/1838 | 12→12/328 | 42→42/42 | 0→0 | 0/5/0 |

## Secondary subset: three moderate pilot tilts

| Branch | CER V9→V10 | WER V9→V10 | Character edits / reference | Word edits / reference | Detected / reference rows | Failures | CER better / equal / worse |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 5.71%→5.71% | 12.56%→12.56% | 63→63/1103 | 25→25/199 | 25→25/25 | 0→0 | 0/3/0 |
| G | 0.45%→0.45% | 2.01%→2.01% | 5→5/1103 | 4→4/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→S | 0.73%→0.73% | 3.02%→3.02% | 8→8/1103 | 6→6/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→B | 0.45%→0.45% | 2.01%→2.01% | 5→5/1103 | 4→4/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→S→B | 1.00%→1.00% | 3.52%→3.52% | 11→11/1103 | 7→7/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→B→S | 1.18%→1.18% | 4.02%→4.02% | 13→13/1103 | 8→8/199 | 25→25/25 | 0→0 | 0/3/0 |

## Secondary subset: four clear extension captures

| Branch | CER V9→V10 | WER V9→V10 | Character edits / reference | Word edits / reference | Detected / reference rows | Failures | CER better / equal / worse |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 1.14%→1.14% | 3.98%→3.98% | 21→21/1842 | 13→13/327 | 37→37/37 | 0→0 | 0/4/0 |
| G | 1.14%→1.14% | 3.98%→3.98% | 21→21/1842 | 13→13/327 | 37→37/37 | 0→0 | 0/4/0 |
| G→S | 1.25%→1.25% | 4.28%→4.28% | 23→23/1842 | 14→14/327 | 37→37/37 | 0→0 | 0/4/0 |
| G→B | 0.92%→0.92% | 3.67%→3.67% | 17→17/1842 | 12→12/327 | 37→37/37 | 0→0 | 0/4/0 |
| G→S→B | 1.52%→1.52% | 4.89%→4.89% | 28→28/1842 | 16→16/327 | 37→37/37 | 0→0 | 0/4/0 |
| G→B→S | 2.71%→2.71% | 6.73%→6.73% | 50→50/1842 | 22→22/327 | 38→38/37 | 0→0 | 0/4/0 |

## Secondary subset: ten shadowed extension captures

| Branch | CER V9→V10 | WER V9→V10 | Character edits / reference | Word edits / reference | Detected / reference rows | Failures | CER better / equal / worse |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 3.21%→3.21% | 8.29%→8.29% | 148→148/4607 | 68→68/820 | 90→90/90 | 0→0 | 0/10/0 |
| G | 3.21%→3.21% | 8.29%→8.29% | 148→148/4607 | 68→68/820 | 90→90/90 | 0→0 | 0/10/0 |
| G→S | 3.60%→2.65% | 8.66%→7.68% | 166→122/4607 | 71→63/820 | 92→91/90 | 0→0 | 1/9/0 |
| G→B | 2.80%→2.80% | 7.56%→7.56% | 129→129/4607 | 62→62/820 | 90→90/90 | 0→0 | 0/10/0 |
| G→S→B | 1.93%→1.93% | 6.34%→6.34% | 89→89/4607 | 52→52/820 | 90→90/90 | 0→0 | 0/10/0 |
| G→B→S | 6.84%→6.71% | 11.22%→11.10% | 315→309/4607 | 92→91/820 | 94→93/90 | 0→0 | 1/9/0 |

## What the row images show

On p09 in soft shadow, the two corrected branches went from nine detections to eight while retaining line starts including *The*, *Several* and *We*. On p08 in soft shadow, G→B→S changed 43 hole-rim pixels in the false row and 46 to the left of *Oliver*. The main handwriting was outside those pixels and OCR scores stayed the same. [Full before/after row images](results/v10-margin-artifacts/audit/writer1-p08-shadow-soft.png)

Three failures remain particularly visible. In clear p08, G→B→S still outputs a blank ninth row and an oversized tail on row eight. In soft-shadow p08 it still returns a false top row. In deep-shadow p09, a paper corner, a C-shaped punch hole and desk-mat texture survive G→B→S processing. Visual checks and correct line counts cannot quantify ink preservation without independent pixel annotations. The seven known pages do not establish generalization to new writers or cameras.

## Figures

![Pilot CER for the six pipelines](results/v10-margin-artifacts/figures/01-legacy_real11-cer.png)

![Extension CER for the six pipelines](results/v10-margin-artifacts/figures/02-extension_real14-cer.png)

![Semi-synthetic CER for the six pipelines](results/v10-margin-artifacts/figures/03-mixed3-cer.png)

![p09 soft shadow: page context and first G→S and G→B→S row](results/v10-margin-artifacts/figures/04-p09-soft-paper-edge.png)

![Full proposals on p09 soft and p08 clear](results/v10-margin-artifacts/figures/05-S-full-proposals.png)

![All current row crops on the selected examples](results/v10-margin-artifacts/figures/06-S-all-current-crops.png)

![Leading-I, deep-shadow and p09 punch-hole checks](results/v10-margin-artifacts/figures/07-old-I-deep-guards-p09-holes.png)

## Verification

The experiment verified all 1,464 current crops, 168 paired scores and 42 summaries. One final recognition run evaluated 17 previously unseen RGB crop keys and retained 4,308 historical cache entries. At the time of the run, 494 project tests, 14 evaluation-tool tests and 19 delivery-helper tests passed. The reported 34.26 seconds covers model construction, decoding and final checks after imports and preliminary verification. Restoration timings came from V9. End-to-end latency was not measured.

The original experiment records capture the source versions, output hashes and local paths used at execution time. The checksums refer to the original run. The archived replay programs and signed-off observations preserve their original wording. The tables and observations above present the same scored data in English. [Frozen protocol](results/v10-margin-artifacts/protocol.json) · [Independent verification](results/v10-margin-artifacts/audit/postflight-review.json) · [Original image-observation record](results/v10-margin-artifacts/audit/interpretation-audit.json)
