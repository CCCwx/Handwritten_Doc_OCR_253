# V2 · Recovering complete oblique page boundaries

V2 accepted all five complete moderate/strong tilts. Every reference line box was still available, but the original rectangular cropping protocol mixed adjacent lines and drove CER from 10.77% to 28.71% on those five captures. All three pages were already seen.

## Paired outcomes

| Measure | V1 | V2 |
| --- | --- | --- |
| Rectified, five oblique photographs | 0/5 | 5/5 |
| Available row crops, oblique subset | 42/42 | 42/42 |
| CER, oblique subset | 10.77% (194/1801) | 28.71% (517/1801) |
| WER, oblique subset | 16.46% (54/328) | 39.02% (128/328) |
| Rectified, all 11 photographs | 2/11 | 8/11 |
| Available row crops, all photographs | 92/92 | 92/92 |
| CER, all photographs | 5.20% (206/3963) | 13.22% (524/3963) |
| WER, all photographs | 8.68% (63/726) | 18.60% (135/726) |

## Five oblique captures

| Capture | V1 CER | V2 CER | V2 corner error / input diagonal |
| --- | --- | --- | --- |
| g01 medium | 0.00% | 9.67% | 1.25% |
| g01 strong | 4.97% | 18.78% | 1.28% |
| g02 medium | 2.49% | 3.32% | 0.29% |
| g03 medium | 1.68% | 2.51% | 0.75% |
| g03 strong | 44.97% | 109.78% | 0.30% |

The inputs, 1,280-pixel prepared frames, approximate manual corners, line guides, cached identical RGB crops and TrOCR decoder were held fixed. Corner labels have about 8–12 prepared-pixel uncertainty. Insertions can drive CER above 100%, as in the g03 strong view. The raw and contour controls were byte-identical to V1. All four challenge inputs remained unchanged.

V2 added bounded seeded watershed regions on color gradients, weak Canny contours, local edge refinement and a compact dark-stroke check before accepting a page candidate. It still assumes a page covering the image center. The Hough ablation disables only the Hough fallback and leaves region proposals active. The curved text on g01 remains curved after a planar warp.

The project suite at the time passed 130 tests. The independently checked 44 records included every one of the 368 line predictions. [Line isolation and sampling study](RESULTS_V3.md) · [Verification details](VALIDATION.md)
