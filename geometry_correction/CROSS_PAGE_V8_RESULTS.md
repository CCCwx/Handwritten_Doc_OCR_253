# V8 · Shadow boundaries, dark strokes and line starts

On the 14 extension photos, raw CER dropped from 38.86% to 2.88% and G from 42.77% to 2.88%. The revised detector skipped the page warp on all 14. These improvements came from retaining the full page and recovering text during line extraction. The seven physical pages had all been seen during development.

The page detector rejects candidate edges that cut strokes in at least two separate chains of text. This prevented the p07 hard-shadow false warp and recovered 11 lines. Row detection and leading-word extension now use local contrast, shape and line ownership instead of discarding dark backgrounds below 0.48. The deepest p08 and p09 photographs went from zero raw detections to eight lines each. Intersecting grid lines are excluded from the analysis mask.

## Extension (14 real photographs)

| Branch | CER V7→V8 (edits) | WER V7→V8 | Detected V7→V8 / reference rows | CER better / equal / worse |
| --- | --- | --- | --- | --- |
| Raw | 38.86%→2.88% (2506→186/6449) | 42.98%→7.76% | 103→127/127 | 11/2/1 |
| G | 42.77%→2.88% (2758→186/6449) | 46.47%→7.76% | 93→127/127 | 11/2/1 |
| G→S | 23.62%→5.50% (1523→355/6449) | 27.29%→10.37% | 101→133/127 | 3/6/5 |
| G→B | 42.04%→2.62% (2711→169/6449) | 45.95%→7.41% | 94→127/127 | 11/2/1 |
| G→S→B | 23.82%→6.79% (1536→438/6449) | 27.72%→12.73% | 102→133/127 | 3/6/5 |
| G→B→S | 23.46%→7.18% (1513→463/6449) | 27.11%→11.77% | 101→135/127 | 3/7/4 |

## Original pilot (11 real photographs)

| Branch | CER V7→V8 (edits) | WER V7→V8 | Detected V7→V8 / reference rows | CER better / equal / worse |
| --- | --- | --- | --- | --- |
| Raw | 3.09%→3.09% (125→125/4044) | 6.89%→7.44% | 92→92/92 | 1/8/2 |
| G | 0.91%→0.91% (37→37/4044) | 3.03%→3.03% | 92→92/92 | 0/11/0 |
| G→S | 0.84%→0.84% (34→34/4044) | 3.17%→3.17% | 92→92/92 | 0/11/0 |
| G→B | 0.94%→0.94% (38→38/4044) | 3.31%→3.31% | 92→92/92 | 0/11/0 |
| G→S→B | 0.96%→0.96% (39→39/4044) | 3.17%→3.17% | 92→92/92 | 0/11/0 |
| G→B→S | 0.96%→0.96% (39→39/4044) | 3.17%→3.17% | 92→92/92 | 0/11/0 |

## Semi-synthetic variants (three photographs)

| Branch | CER V7→V8 (edits) | WER V7→V8 | Detected V7→V8 / reference rows | CER better / equal / worse |
| --- | --- | --- | --- | --- |
| Raw | 87.67%→66.82% (967→737/1103) | 95.48%→83.92% | 5→20/25 | 3/0/0 |
| G | 88.76%→60.20% (979→664/1103) | 90.45%→79.40% | 8→25/25 | 3/0/0 |
| G→S | 15.96%→15.96% (176→176/1103) | 25.63%→25.63% | 25→25/25 | 0/3/0 |
| G→B | 88.49%→30.83% (976→340/1103) | 90.45%→45.73% | 8→25/25 | 3/0/0 |
| G→S→B | 13.33%→13.33% (147→147/1103) | 22.61%→22.61% | 25→25/25 | 0/3/0 |
| G→B→S | 13.60%→13.60% (150→150/1103) | 22.61%→22.61% | 25→25/25 | 0/3/0 |

On the original photographs all five restoration branches kept the same CER. The raw branch kept 125 character edits overall, while two individual captures worsened and one improved. Raw word errors rose from 50 to 54. The three synthetic images derive from the pilot pages, and raw still found only 20 of 25 rows.

p09 soft shadow still clipped *The* at the line start. Paper corners, desk texture, holes and movement of words between rows remained visible. No independent ink-pixel labels were available. The independent verification covered 168 records, 42 summaries and 1,479 actual crops. [Protocol](CROSS_PAGE_V8_STUDY.md) · [Full paired scores](results/v8-shadow-safety/records.json)

![Pilot CER](results/v8-shadow-safety/figures/01-legacy_real11-cer.png)

![Extension CER](results/v8-shadow-safety/figures/02-extension_real14-cer.png)

![Semi-synthetic CER](results/v8-shadow-safety/figures/03-mixed3-cer.png)

![Rejecting the p07 false page frame](results/v8-shadow-safety/figures/04-p07-hard-page.png)

![Rows recovered in deep shadow](results/v8-shadow-safety/figures/05-deep-shadow-rows.png)

![p08 clear leading-word coverage](results/v8-shadow-safety/figures/06-p08-clear-prefix.png)
