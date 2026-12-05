# Six-branch restoration and line-extraction experiments

Eleven photographs of three handwritten pages were processed with six fixed branches. The first experiment tested whether the order of geometry (G), shadow removal (S) and deblurring (B) affects OCR. Later rounds reused the same restored images to test whether line extraction accounted for some of the errors. Three additional mixed-degradation images were generated from the same pages and scored separately.

## Character error rate on all 11 photographs

Each cell uses 4,044 reference characters. Each row links to its 84 per-input scores and 24 cohort summaries, including the overlapping tilt subsets. The six branches in each row use the same recognition settings.

| Extraction version | Raw | G | G→S | G→B | G→S→B | G→B→S |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [V1 · Initial order study](results/v1-combination/summary.json) | 24.80% | 2.97% | 5.14% | 3.54% | 18.00% | 14.39% |
| [V2 · Text region and line boxes](results/v2-region/summary.json) | 12.27% | 2.10% | 1.88% | 2.47% | 2.18% | 1.56% |
| [V3 · Curved line tracking](results/v3-curve/summary.json) | 9.08% | 0.91% | 1.58% | 1.01% | 1.36% | 1.16% |
| [V4 · Background rows and connected strokes](results/v4-ownership/summary.json) | 3.26% | 0.91% | 1.09% | 0.94% | 0.96% | 0.96% |
| [V5 · Whitening inside line boxes](results/v5-cleanrows/summary.json) | 3.19% | 0.91% | 1.36% | 0.94% | 0.96% | 0.96% |
| [V6 · Punch-hole margin slicing](results/v6-ocr-safe/summary.json) | 3.19% | 0.91% | 0.84% | 0.94% | 0.96% | 0.96% |
| [V7 · Off-paper margin slicing](results/v7-raw-prefix/summary.json) | 3.09% | 0.91% | 0.84% | 0.94% | 0.96% | 0.96% |

## V7 results by cohort

Rates are calculated from total edit distances divided by total reference length. The five tilted photographs and the three moderate-perspective photographs are subsets of the 11 real captures. The derived images have the same reference text as their source pages. A zero-line prediction contributes the entire reference to the error count.

| Cohort | Branch | Character edits / reference characters | CER | Word edits / reference words | WER | Detected / reference lines |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 11 photographs | Raw | 125/4044 | 3.09% | 50/726 | 6.89% | 92/92 |
| 11 photographs | G | 37/4044 | 0.91% | 22/726 | 3.03% | 92/92 |
| 11 photographs | G→S | 34/4044 | 0.84% | 23/726 | 3.17% | 92/92 |
| 11 photographs | G→B | 38/4044 | 0.94% | 24/726 | 3.31% | 92/92 |
| 11 photographs | G→S→B | 39/4044 | 0.96% | 23/726 | 3.17% | 92/92 |
| 11 photographs | G→B→S | 39/4044 | 0.96% | 23/726 | 3.17% | 92/92 |
| Five tilted views | Raw | 114/1838 | 6.20% | 41/328 | 12.50% | 42/42 |
| Five tilted views | G | 22/1838 | 1.20% | 10/328 | 3.05% | 42/42 |
| Five tilted views | G→S | 17/1838 | 0.92% | 11/328 | 3.35% | 42/42 |
| Five tilted views | G→B | 21/1838 | 1.14% | 11/328 | 3.35% | 42/42 |
| Five tilted views | G→S→B | 24/1838 | 1.31% | 13/328 | 3.96% | 42/42 |
| Five tilted views | G→B→S | 21/1838 | 1.14% | 12/328 | 3.66% | 42/42 |
| Three moderate views | Raw | 56/1103 | 5.08% | 21/199 | 10.55% | 25/25 |
| Three moderate views | G | 5/1103 | 0.45% | 4/199 | 2.01% | 25/25 |
| Three moderate views | G→S | 8/1103 | 0.73% | 6/199 | 3.02% | 25/25 |
| Three moderate views | G→B | 5/1103 | 0.45% | 4/199 | 2.01% | 25/25 |
| Three moderate views | G→S→B | 11/1103 | 1.00% | 7/199 | 3.52% | 25/25 |
| Three moderate views | G→B→S | 13/1103 | 1.18% | 8/199 | 4.02% | 25/25 |
| Three derived images | Raw | 967/1103 | 87.67% | 190/199 | 95.48% | 5/25 |
| Three derived images | G | 979/1103 | 88.76% | 180/199 | 90.45% | 8/25 |
| Three derived images | G→S | 176/1103 | 15.96% | 51/199 | 25.63% | 25/25 |
| Three derived images | G→B | 976/1103 | 88.49% | 180/199 | 90.45% | 8/25 |
| Three derived images | G→S→B | 147/1103 | 13.33% | 45/199 | 22.61% | 25/25 |
| Three derived images | G→B→S | 150/1103 | 13.60% | 45/199 | 22.61% | 25/25 |

## What changed across versions

- **V1, module order.** On real photographs, both complete orders performed worse than G alone. Changing from G→S→B to G→B→S helped three inputs, tied five and hurt three. One moderate-perspective page accounted for 336 fewer edits, while the strong-perspective view of the same page had 162 more. On the three derived inputs G→S→B reached 21.12% CER and G→B→S reached 16.95%, compared with 89.30% for G alone. Neither ranking generalized across inputs. [Order comparison](results/v1-combination/figures/02-paired-order-per-case.png)
- **V2, text region and line boxes.** Page support and text evidence rejected ruled lines and holes and extended candidate boxes to nearby writing. On the 11 photographs this reduced G→S→B from 18.00% to 2.18% CER and G→B→S from 14.39% to 1.56%. On derived inputs the ordering reversed by two character edits (184 versus 186). Some paper edges and curved word starts remained problematic. [First and last words](results/v2-region/figures/03-known-word-crops.png)
- **V3, curved lines.** Tracking handwriting from a supported body region toward both ends reduced G-only CER on strong-perspective g03 from 12.60% to 3.84%, but raw worsened from 11.23% to 13.15% on the same input. Detection counts and original boxes stayed fixed. Of 57 leading-word windows, 56 retained all measured foreground on the intended line. Seven of 490 pixels in the remaining window went to the neighboring line. [Leading-word crops](results/v3-curve/figures/03-leading-word-crops.png)
- **V4, background and connected strokes.** The detector removed nine paper-edge or mat proposals from 657 candidates. Of 67 components crossing a line boundary, only one had enough evidence for reassignment. Its 1,066 foreground pixels were divided between two lines (649 and 417). Measured across 84 page–branch pairs, eight improved in CER, 76 tied and none regressed. [Rejected background rows](results/v4-ownership/figures/03-background-candidates.png) · [Connected strokes](results/v4-ownership/figures/04-connected-word-crops.png)
- **V5, within-box whitening.** A fixed-box mask removed supported mat and punch-hole pixels in 12 crops. Raw CER improved slightly while its WER rose from 7.02% to 7.16%. G→S also regressed, from 1.09% to 1.36% CER. Across the 84 pairs one improved, 81 tied and two regressed. A development candidate that erased faint writing under a shadow was rejected before scoring. [Cleanup comparison](results/v5-cleanrows/figures/03-cleanup-before-after.png)
- **V6, punch-hole margins.** A left-margin slice was allowed only where reliable paper support, a repeated hole column and separation from writing agreed. Seven new crops reduced real G→S CER from 1.36% to 0.84%. One page–branch pair improved relative to V5. OCR diagnostics on these known pages informed the choice. Cropping the margin also changes text size at the fixed OCR input. [Diagnostic variants](results/v6-ocr-safe/development-ledger.json) · [Margin crops](results/v6-ocr-safe/figures/03-margin-before-after.png)
- **V7, margins without punch holes.** Existing protection rules also permitted a slice supported by observed off-paper texture. On raw g02-front, line 5 recovered the initial “I” in “I drew a simple map”, while line 2 lost a spurious “I” before “A narrow path”. The target page moved from eight character edits to four and from six word edits to four. Two of 648 crops were narrowed, by 29 and 40 columns. One of 84 scores improved against V6 and the rest tied. Development and final scoring each decoded the same two previously unseen RGB crops. [Diagnostic variants](results/v7-raw-prefix/development-ledger.json) · [Prefix crops](results/v7-raw-prefix/figures/03-raw-prefix-before-after.png)

The real V7 cohort had 92 detections for 92 reference lines in every branch. Severe blur, residual background texture and line omissions in the derived images remained. All three physical pages informed development. The later cross-page study added more pages and used a revised extractor, so its scores have their own table. [Experiment protocol](COMBINATION_STUDY.md) · [Geometry V10 results](../geometry_correction/CROSS_PAGE_V10_RESULTS.md)
