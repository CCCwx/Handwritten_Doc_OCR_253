# V3 · Line isolation and native-pixel sampling

Holding the V2 page homographies fixed, native-image sampling and row isolation reduced line-level CER from 13.22% to 0.50% on the 11 photographs. With the same extraction protocol the raw branch achieved 0.43%. Most of the observed gain accompanied row isolation and sampling.

## All 11 photographs

| Line protocol | Raw CER / WER | V1 CER / WER | V2 CER / WER |
| --- | --- | --- | --- |
| Prepared (1280 px), rectangular crop | 5.17% (205/3963) / 8.54% | 5.20% (206/3963) / 8.68% | 13.22% (524/3963) / 18.60% |
| Prepared (1280 px), row isolation | 0.73% (29/3963) / 2.34% | 0.66% (26/3963) / 2.07% | 1.11% (44/3963) / 3.31% |
| Native sampling, rectangular crop | 2.83% (112/3963) / 5.65% | 2.90% (115/3963) / 5.92% | 8.20% (325/3963) / 14.19% |
| Native sampling, row isolation | 0.43% (17/3963) / 2.34% | 0.30% (12/3963) / 1.93% | 0.50% (20/3963) / 2.62% |

## Five complete oblique photographs

| Line protocol | Raw CER / WER | V1 CER / WER | V2 CER / WER |
| --- | --- | --- | --- |
| Prepared (1280 px), rectangular crop | 10.77% (194/1801) / 16.46% | 10.77% (194/1801) / 16.46% | 28.71% (517/1801) / 39.02% |
| Prepared (1280 px), row isolation | 1.28% (23/1801) / 3.05% | 1.28% (23/1801) / 3.05% | 1.89% (34/1801) / 4.57% |
| Native sampling, rectangular crop | 5.66% (102/1801) / 10.06% | 5.66% (102/1801) / 10.06% | 17.66% (318/1801) / 28.66% |
| Native sampling, row isolation | 0.28% (5/1801) / 1.22% | 0.28% (5/1801) / 1.22% | 0.50% (9/1801) / 2.13% |

## Per-capture CER on the oblique subset

| Capture | Raw rectangle | V2 rectangle | Raw isolated/native | V2 isolated/native |
| --- | --- | --- | --- | --- |
| charles-g01-tilt-medium | 0.00% | 9.67% | 0.00% | 0.00% |
| charles-g01-tilt-strong | 4.97% | 18.78% | 0.00% | 0.00% |
| charles-g02-tilt-medium | 2.49% | 3.32% | 1.11% | 1.39% |
| charles-g03-tilt-medium | 1.68% | 2.51% | 0.00% | 0.28% |
| charles-g03-tilt-strong | 44.97% | 109.78% | 0.28% | 0.84% |

The experiment compared three fixed page transforms and four extraction protocols on identical 3-page inputs and manual guides. The 92 reference-row instances across captures came from 25 distinct written lines. All 132 method/capture records and 1,104 prediction positions were retained. The row-level character denominators are 3,963 (all) and 1,801 (tilts).

Ordered ridges and interline seams separate handwriting on the source grid. Native sampling maps from the original image through the page transform and the text tile in one interpolation. Sampling density also changes the resolution and therefore the image-derived separation mask. The short final line was restricted to its own horizontal guide so it could not absorb the previous line’s tail.

The manual guides supply line count, order and approximate extents. These measurements cannot establish fully automatic segmentation performance. All three physical pages had already been used for development. [Automatic page-level comparison](RESULTS_V4.md) · [Verification details](VALIDATION.md)
