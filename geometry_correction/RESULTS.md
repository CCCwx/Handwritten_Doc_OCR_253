# V1 · Page detection on real handwriting

On the four held-out photographs of g03, every method scored 11.66% character error rate (CER) and 17.06% word error rate (WER). Strong perspective accounted for 161 of the 167 character edits. The confidence-guided warp ran only on the clear view and removed part of the blank perforated margin. The moderate and strong views remained uncorrected.

## Held-out page, four photographs

| Method | Character edits / reference characters | CER | WER | Rectified | Skipped | Available lines |
| --- | --- | --- | --- | --- | --- | --- |
| Raw | 167/1432 | 11.66% | 17.06% | 0 | 0 | 32/32 |
| Contour | 167/1432 | 11.66% | 17.06% | 0 | 4 | 32/32 |
| Confidence-guided | 167/1432 | 11.66% | 17.06% | 1 | 3 | 32/32 |
| Hough fallback disabled | 167/1432 | 11.66% | 17.06% | 0 | 4 | 32/32 |

The per-condition CER was 0% for each frontal view, 1.68% for the moderate tilt and 44.97% for the strong tilt. The accepted clear view had an approximate corner error of 0.87% of the input diagonal. One accepted view cannot establish detection accuracy.

## Protocol and controls

The 11 complete-page captures came from three writers and three sheets. g01/g02 supplied seven tuning photographs. Their raw and contour CER was 1.50% (38/2,531), compared with 1.54% (39/2,531) for confidence-guided processing. Four challenging photographs and eight synthetic fixtures were analyzed separately. All classical methods skipped all four challenge photographs.

Every method used the full EXIF-oriented image resized to a 1,280-pixel long side, approximate manually marked corners and identical line quadrilaterals. We mapped each quadrilateral through the estimated homography, then cropped its axis-aligned bounding box. This can admit text from adjacent lines. Verified transcripts retained spelling and omissions present on the page. We summed line-level edit counts after lowercasing, removing punctuation and normalizing whitespace. Failed slots retain the reference with an empty prediction.

TrOCR ran on CPU in FP32 with greedy decoding, batches of eight and up to 96 new tokens. The eight model files matched revision `eaacaf452b06415df8f10bb6fad3a4c11e609406`. We checked 44 main method/capture records and 368 line predictions against saved text. The project suite at the time passed 121 tests. [Capture details](COLLECTION.md) · [Validation](VALIDATION.md)
