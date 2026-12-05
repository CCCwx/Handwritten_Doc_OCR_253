# V4 · Automatic row proposals and page-level OCR

The V2 page transform combined with automatic row proposals achieved 1.81% CER on 11 photographs, compared with 27.97% on unrectified pages. Native sampling, the fixed decoder and the row-isolation policy were shared. Two desk-background failures on g02 accounted for 969 of the 1,058 edits saved (91.59%). A crop-only control would be needed to isolate the contribution of rectifying perspective.

## All 11 photographs

| Page transform | Manual page CER / WER | Automatic page CER / WER | Detected / reference rows | Exact count (captures) |
| --- | --- | --- | --- | --- |
| raw | 0.42% / 2.34% | **27.97%** (1131/4044) / 27.41% | 101/92 | 7/11 |
| v1 | 0.30% / 1.93% | **27.62%** (1117/4044) / 26.45% | 100/92 | 8/11 |
| v2 | 0.49% / 2.62% | **1.81%** (73/4044) / 5.65% | 92/92 | 11/11 |

## Five complete oblique photographs

| Page transform | Manual page CER / WER | Automatic page CER / WER | Detected / reference rows | Exact count (captures) |
| --- | --- | --- | --- | --- |
| raw | 0.27% / 1.22% | **34.98%** (643/1838) / 33.54% | 44/42 | 4/5 |
| v1 | 0.27% / 1.22% | **34.98%** (643/1838) / 33.54% | 44/42 | 4/5 |
| v2 | 0.49% / 2.13% | **3.05%** (56/1838) / 8.23% | 42/42 | 5/5 |

## Per-capture results

| Capture | Raw rows | V2 rows | Raw page CER | V2 page CER |
| --- | --- | --- | --- | --- |
| charles-g01-clear | 10 | 9 | 0.81% | 1.35% |
| charles-g01-front | 9 | 9 | 0.00% | 0.00% |
| charles-g01-tilt-medium | 9 | 9 | 1.89% | 0.54% |
| charles-g01-tilt-strong | 9 | 9 | 17.03% | 0.00% |
| charles-g02-clear | 9 | 8 | 3.53% | 0.27% |
| charles-g02-front | 13 | 8 | 126.36% | 1.09% |
| charles-g02-tilt-medium | 10 | 8 | 142.12% | 4.08% |
| charles-g03-clear | 8 | 8 | 1.37% | 1.37% |
| charles-g03-front | 8 | 8 | 0.55% | 0.55% |
| charles-g03-tilt-medium | 8 | 8 | 4.66% | 4.93% |
| charles-g03-tilt-strong | 8 | 8 | 9.04% | 5.75% |

An image-only detector estimated ordered quadrilaterals. It used no reference count, corners, manual text region or transcripts. Five of 33 automatic groups fell back to rectangular crops for the entire group, retaining false detections. Every one of the 293 automatic proposals and 276 manual controls was scored. Rows and reference lines were joined separately in reading order. Page denominators of 4,044 and 1,838 characters include spaces between physical lines. V3 used line-wise denominators.

Both the g03 strong view and its V2 counterpart had eight detected rows. Inspection still showed missing leading words and fragments of neighboring lines. Correct counts alone do not establish stroke preservation. All three sheets were development pages. [66 method/capture records](results/v4-automatic/summary.json) · [Verification](VALIDATION.md)

![Page CER for manual and automatic guides](results/v4-automatic/figures/01-paired-page-cer.png)

![False background proposals in g02 frontal capture](results/v4-automatic/figures/02-g02-front-full-frame.png)

![Leading-word clipping in the strong g03 view](results/v4-automatic/figures/03-g03-strong-leading-word-failure.png)
