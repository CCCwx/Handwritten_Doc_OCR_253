# Frozen V7 on four additional pages

The 14 photographs of p06–p09 were previously unseen during Geometry development. They came from four physical pages and two writer/phone groups in the shadow extension dataset. Some had already been used to develop or test shadow removal.

## Extension photographs

| Branch | CER (edits / characters) | WER (edits / words) | Detected / reference rows | Zero-row captures |
| --- | --- | --- | --- | --- |
| Raw | 38.86% (2506/6449) | 42.98% (493/1147) | 103/127 | 2 |
| G | 42.77% (2758/6449) | 46.47% (533/1147) | 93/127 | 3 |
| G→S | 23.62% (1523/6449) | 27.29% (313/1147) | 101/127 | 3 |
| G→B | 42.04% (2711/6449) | 45.95% (527/1147) | 94/127 | 2 |
| G→S→B | 23.82% (1536/6449) | 27.72% (318/1147) | 102/127 | 3 |
| G→B→S | 23.46% (1513/6449) | 27.11% (311/1147) | 101/127 | 3 |

G denotes geometry correction, S shadow removal and B deblurring. Every branch used the same image-only row detector, row processing and fixed TrOCR. Raw skips all page restoration. Full references and all detections were joined in reading order, including missing and extra lines.

Geometry skipped 13 pages, including 11 with a clipped boundary and two missed complete pages. Its one accepted frame on p07 in hard shadow followed the shadow edge and discarded handwriting. That input went from 217/469 raw character errors to 100% CER and zero rows in G and all downstream branches. Compared with raw, G tied 13 captures and worsened one.

Deep shadow suppressed every shape-qualified component on p08 under an absolute background threshold of 0.48. All six branches returned zero rows. On p08 clear, the raw detector found the correct count but clipped the beginning of each of the first three rows. Paper corners generated false rows, and the final *We* on p09 clear entered the preceding row in G→B→S. The page-level metric can mask such cross-row moves.

The independent check covered 84 comparisons, 594 actual row crops and 54 summaries. All 16 zero-row records remain in the results. V7 is the only Geometry-blind result for these four extension pages. Later versions used them in development. [Protocol](CROSS_PAGE_V7_STUDY.md) · [Scores and predictions](results/v7-crosspage/results.json)

![Character errors by branch](results/v7-crosspage/figures/01-crosspage-cer.png)

![Shadow mistaken for the page boundary](results/v7-crosspage/figures/02-shadow-false-boundary.png)

![Clipping at the beginning of a row](results/v7-crosspage/figures/03-row-prefix-loss.png)
