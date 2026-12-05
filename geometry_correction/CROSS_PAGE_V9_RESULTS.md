# V9 · Recovering line starts and rejecting paper background

The extension benefited most in G→S→B (CER 6.79% to 1.81%). On p09 the first word *The* became visible in soft-shadow raw, the first letter of *Several* was present in deep-shadow G→S, and the final *We* was back on its own line in clear G→B→S. Seven physical pages had already been used during development.

G denotes page geometry correction, S shadow removal and B deblurring. Raw omits page restoration but uses the same row extraction, isolation, cleanup and OCR. CER and WER sum character and word edits across complete pages, divided by their corresponding reference lengths. All predictions are joined in reading order, including extra detections. Missing lines, empty pages and processing failures retain their reference text. No branch was selected using the transcript or expected row count.

The original pilot has 4,044 reference characters, 726 words and 92 lines across captures. The extension has 6,449 characters, 1,147 words and 127 lines. The three semi-synthetic inputs have 1,103 characters, 199 words and 25 lines. They derive from the same three original sheets. Each cohort was scored separately. Multiple captures of one sheet are correlated, and the four secondary subsets reuse these inputs.

## Original pilot: 11 real photographs from three pages

| Branch | CER V8→V9 | WER V8→V9 | Character edits / reference | Word edits / reference | Detected / reference rows | Failures | CER better / equal / worse |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 3.09%→3.09% | 7.44%→7.44% | 125→125/4044 | 54→54/726 | 92→92/92 | 0→0 | 0/11/0 |
| G | 0.91%→0.91% | 3.03%→3.03% | 37→37/4044 | 22→22/726 | 92→92/92 | 0→0 | 0/11/0 |
| G→S | 0.84%→0.84% | 3.17%→3.17% | 34→34/4044 | 23→23/726 | 92→92/92 | 0→0 | 0/11/0 |
| G→B | 0.94%→0.94% | 3.31%→3.31% | 38→38/4044 | 24→24/726 | 92→92/92 | 0→0 | 0/11/0 |
| G→S→B | 0.96%→0.96% | 3.17%→3.17% | 39→39/4044 | 23→23/726 | 92→92/92 | 0→0 | 0/11/0 |
| G→B→S | 0.96%→0.96% | 3.17%→3.17% | 39→39/4044 | 23→23/726 | 92→92/92 | 0→0 | 0/11/0 |

## Extension: 14 real photographs from four pages

| Branch | CER V8→V9 | WER V8→V9 | Character edits / reference | Word edits / reference | Detected / reference rows | Failures | CER better / equal / worse |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 2.88%→2.62% | 7.76%→7.06% | 186→169/6449 | 89→81/1147 | 127→127/127 | 0→0 | 3/10/1 |
| G | 2.88%→2.62% | 7.76%→7.06% | 186→169/6449 | 89→81/1147 | 127→127/127 | 0→0 | 3/10/1 |
| G→S | 5.50%→2.93% | 10.37%→7.41% | 355→189/6449 | 119→85/1147 | 133→129/127 | 0→0 | 4/9/1 |
| G→B | 2.62%→2.26% | 7.41%→6.45% | 169→146/6449 | 85→74/1147 | 127→127/127 | 0→0 | 3/11/0 |
| G→S→B | 6.79%→1.81% | 12.73%→5.93% | 438→117/6449 | 146→68/1147 | 133→127/127 | 0→0 | 6/8/0 |
| G→B→S | 7.18%→5.66% | 11.77%→9.94% | 463→365/6449 | 135→114/1147 | 135→132/127 | 0→0 | 3/10/1 |

## Three semi-synthetic inputs derived from the original pages

| Branch | CER V8→V9 | WER V8→V9 | Character edits / reference | Word edits / reference | Detected / reference rows | Failures | CER better / equal / worse |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 66.82%→66.82% | 83.92%→83.42% | 737→737/1103 | 167→166/199 | 20→20/25 | 0→0 | 1/1/1 |
| G | 60.20%→61.74% | 79.40%→80.90% | 664→681/1103 | 158→161/199 | 25→25/25 | 0→0 | 0/2/1 |
| G→S | 15.96%→15.96% | 25.63%→25.63% | 176→176/1103 | 51→51/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→B | 30.83%→31.10% | 45.73%→44.72% | 340→343/1103 | 91→89/199 | 25→25/25 | 0→0 | 1/1/1 |
| G→S→B | 13.33%→13.33% | 22.61%→22.61% | 147→147/1103 | 45→45/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→B→S | 13.60%→13.60% | 22.61%→22.61% | 150→150/1103 | 45→45/199 | 25→25/25 | 0→0 | 0/3/0 |

## Secondary subset: five complete pilot tilts

| Branch | CER V8→V9 | WER V8→V9 | Character edits / reference | Word edits / reference | Detected / reference rows | Failures | CER better / equal / worse |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 6.15%→6.15% | 13.41%→13.41% | 113→113/1838 | 44→44/328 | 42→42/42 | 0→0 | 0/5/0 |
| G | 1.20%→1.20% | 3.05%→3.05% | 22→22/1838 | 10→10/328 | 42→42/42 | 0→0 | 0/5/0 |
| G→S | 0.92%→0.92% | 3.35%→3.35% | 17→17/1838 | 11→11/328 | 42→42/42 | 0→0 | 0/5/0 |
| G→B | 1.14%→1.14% | 3.35%→3.35% | 21→21/1838 | 11→11/328 | 42→42/42 | 0→0 | 0/5/0 |
| G→S→B | 1.31%→1.31% | 3.96%→3.96% | 24→24/1838 | 13→13/328 | 42→42/42 | 0→0 | 0/5/0 |
| G→B→S | 1.14%→1.14% | 3.66%→3.66% | 21→21/1838 | 12→12/328 | 42→42/42 | 0→0 | 0/5/0 |

## Secondary subset: three moderate pilot tilts

| Branch | CER V8→V9 | WER V8→V9 | Character edits / reference | Word edits / reference | Detected / reference rows | Failures | CER better / equal / worse |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 5.71%→5.71% | 12.56%→12.56% | 63→63/1103 | 25→25/199 | 25→25/25 | 0→0 | 0/3/0 |
| G | 0.45%→0.45% | 2.01%→2.01% | 5→5/1103 | 4→4/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→S | 0.73%→0.73% | 3.02%→3.02% | 8→8/1103 | 6→6/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→B | 0.45%→0.45% | 2.01%→2.01% | 5→5/1103 | 4→4/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→S→B | 1.00%→1.00% | 3.52%→3.52% | 11→11/1103 | 7→7/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→B→S | 1.18%→1.18% | 4.02%→4.02% | 13→13/1103 | 8→8/199 | 25→25/25 | 0→0 | 0/3/0 |

## Secondary subset: four clear extension captures

| Branch | CER V8→V9 | WER V8→V9 | Character edits / reference | Word edits / reference | Detected / reference rows | Failures | CER better / equal / worse |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 1.90%→1.14% | 6.12%→3.98% | 35→21/1842 | 20→13/327 | 37→37/37 | 0→0 | 1/3/0 |
| G | 1.90%→1.14% | 6.12%→3.98% | 35→21/1842 | 20→13/327 | 37→37/37 | 0→0 | 1/3/0 |
| G→S | 5.97%→1.25% | 10.70%→4.28% | 110→23/1842 | 35→14/327 | 39→37/37 | 0→0 | 2/2/0 |
| G→B | 1.90%→0.92% | 6.42%→3.67% | 35→17/1842 | 21→12/327 | 37→37/37 | 0→0 | 1/3/0 |
| G→S→B | 6.19%→1.52% | 11.62%→4.89% | 114→28/1842 | 38→16/327 | 39→37/37 | 0→0 | 2/2/0 |
| G→B→S | 7.44%→2.71% | 12.54%→6.73% | 137→50/1842 | 41→22/327 | 41→38/37 | 0→0 | 1/2/1 |

## Secondary subset: ten shadowed extension captures

| Branch | CER V8→V9 | WER V8→V9 | Character edits / reference | Word edits / reference | Detected / reference rows | Failures | CER better / equal / worse |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 3.28%→3.21% | 8.41%→8.29% | 151→148/4607 | 69→68/820 | 90→90/90 | 0→0 | 2/7/1 |
| G | 3.28%→3.21% | 8.41%→8.29% | 151→148/4607 | 69→68/820 | 90→90/90 | 0→0 | 2/7/1 |
| G→S | 5.32%→3.60% | 10.24%→8.66% | 245→166/4607 | 84→71/820 | 94→92/90 | 0→0 | 2/7/1 |
| G→B | 2.91%→2.80% | 7.80%→7.56% | 134→129/4607 | 64→62/820 | 90→90/90 | 0→0 | 2/8/0 |
| G→S→B | 7.03%→1.93% | 13.17%→6.34% | 324→89/4607 | 108→52/820 | 94→90/90 | 0→0 | 4/6/0 |
| G→B→S | 7.08%→6.84% | 11.46%→11.22% | 326→315/4607 | 94→92/820 | 94→94/90 | 0→0 | 2/8/0 |

## All paired regressions

Eight of 168 records worsened in normalized CER or WER. Twelve additional records worsened only in a raw-text metric. Equal normalized scores can mask punctuation, case, or substitutions with the same edit count.

| Capture | Cohort | Branch | Metrics that worsened | CER | WER | Character edits | Word edits | Detected / reference rows |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| charles-g02-tilt-medium | legacy_real11 | G→S→B | raw_wer | 2.45%→2.45% | 8.57%→8.57% | 9→9 | 6→6 | 8→8/8 |
| charles-g03-tilt-medium | legacy_real11 | G | raw_cer | 0.00%→0.00% | 0.00%→0.00% | 0→0 | 0→0 | 8→8/8 |
| charles-g03-tilt-medium | legacy_real11 | G→B | raw_cer | 0.00%→0.00% | 0.00%→0.00% | 0→0 | 0→0 | 8→8/8 |
| charles-g03-tilt-strong | legacy_real11 | G→B | raw_wer | 3.56%→3.56% | 9.52%→9.52% | 13→13 | 6→6 | 8→8/8 |
| charles-g01-tilt-medium-added-mixed | mixed3 | Raw | cer,raw_cer | 82.97%→83.51% | 92.42%→90.91% | 307→309 | 61→60 | 4→4/9 |
| charles-g01-tilt-medium-added-mixed | mixed3 | G | cer,wer,raw_cer,raw_wer | 54.59%→59.19% | 72.73%→78.79% | 202→219 | 48→52 | 9→9/9 |
| charles-g02-tilt-medium-added-mixed | mixed3 | Raw | wer,raw_wer | 70.92%→70.38% | 88.57%→90.00% | 261→259 | 62→63 | 8→8/8 |
| charles-g02-tilt-medium-added-mixed | mixed3 | G→B | cer,wer,raw_cer,raw_wer | 68.75%→70.92% | 90.00%→91.43% | 253→261 | 63→64 | 8→8/8 |
| writer1-p08-clear | extension_real14 | G→B→S | cer,wer,raw_cer,raw_wer | 3.84%→5.87% | 10.84%→13.25% | 17→26 | 9→11 | 9→9/8 |
| writer1-p08-shadow-hard-dark | extension_real14 | Raw | cer,wer,raw_cer,raw_wer | 6.55%→7.00% | 15.66%→16.87% | 29→31 | 13→14 | 8→8/8 |
| writer1-p08-shadow-hard-dark | extension_real14 | G | cer,wer,raw_cer,raw_wer | 6.55%→7.00% | 15.66%→16.87% | 29→31 | 13→14 | 8→8/8 |
| writer1-p09-shadow-soft | extension_real14 | G→S | cer,wer,raw_cer,raw_wer | 9.58%→12.29% | 10.84%→16.87% | 46→59 | 9→14 | 9→9/8 |
| writer1-p09-shadow-soft | extension_real14 | G→B→S | raw_wer | 6.88%→6.25% | 9.64%→9.64% | 33→30 | 8→8 | 9→9/8 |
| writer1-p09-shadow-hard | extension_real14 | Raw | raw_cer | 2.92%→2.92% | 8.43%→8.43% | 14→14 | 7→7 | 8→8/8 |
| writer1-p09-shadow-hard | extension_real14 | G | raw_cer | 2.92%→2.92% | 8.43%→8.43% | 14→14 | 7→7 | 8→8/8 |
| writer1-p09-shadow-hard | extension_real14 | G→B | raw_cer,raw_wer | 3.12%→3.12% | 7.23%→7.23% | 15→15 | 6→6 | 8→8/8 |
| writer1-p09-shadow-hard-dark | extension_real14 | Raw | raw_cer,raw_wer | 6.46%→6.46% | 14.46%→14.46% | 31→31 | 12→12 | 8→8/8 |
| writer1-p09-shadow-hard-dark | extension_real14 | G | raw_cer,raw_wer | 6.46%→6.46% | 14.46%→14.46% | 31→31 | 12→12 | 8→8/8 |
| writer1-p09-shadow-hard-dark | extension_real14 | G→B | raw_cer,raw_wer | 5.21%→5.21% | 10.84%→10.84% | 25→25 | 9→9 | 8→8/8 |
| writer1-p09-shadow-hard-dark | extension_real14 | G→B→S | raw_cer,raw_wer | 7.50%→7.50% | 14.46%→14.46% | 36→36 | 12→12 | 9→9/8 |

p09 soft-shadow G→S kept a false row along the paper edge. Its prediction changed from *THE COOPERATIONAL REPORT* to repeated *BITS*. The page gained 13 character edits and five word edits. p08 clear G→B→S retained *After* in the image but also a false ninth row and a large blank tail. Character and word edits increased by nine and two. In p08 deepest shadow, the raw and G branches each gained two character edits and one word edit while using identical source pixels. Four additional normalized regressions occurred on heavily blurred semi-synthetic captures.

Deep-shadow p08 still moved part of *stands* into the next row, while deep-shadow p09 still produced paper corners and desk fragments. The pages have no independent ink masks. The independent check covered all 168 records and 42 summary rows. [Protocol](CROSS_PAGE_V9_STUDY.md) · [Full predictions](results/v9-prefix-paper-domain/records.json) · [All regressions](results/v9-prefix-paper-domain/paired-regressions.json)

![Pilot CER](results/v9-prefix-paper-domain/figures/01-legacy_real11-cer.png)

![Extension CER](results/v9-prefix-paper-domain/figures/02-extension_real14-cer.png)

![Semi-synthetic CER](results/v9-prefix-paper-domain/figures/03-mixed3-cer.png)

![Line starts on p09 soft shadow](results/v9-prefix-paper-domain/figures/04-p09-prefix.png)

![Complete proposed rows for shadow-removal examples](results/v9-prefix-paper-domain/figures/05-S-full-proposals.png)

![Current row crops for the same inputs](results/v9-prefix-paper-domain/figures/06-S-all-current-crops.png)

![Earlier leading-I and deep-shadow checks](results/v9-prefix-paper-domain/figures/07-old-I-deep-guards.png)
