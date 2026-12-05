# Deblurring capture protocol

The pilot comprises three English handwritten ink pages from one writer. Each page has a clear reference, three defocus photographs and three motion-blur photographs. The first two pages are tuning pages and the third is the held-out page. The original device label is `phone1`; the deblurring pilot did not independently verify the model. Raw files and the original filenames are retained. See [data access](../DATA_ACCESS.md).

| Capture | Procedure and filename |
|---|---|
| Clear | Flatten the paper, keep the camera parallel, use even light, focus on the thinnest strokes and hold still. The recorded batch uses `clear.jpg`; a new kit may suggest `clean.jpg`. Follow its manifest. |
| Defocus | Keep framing fixed and shift focus away from the writing by three intended amounts. Use `defocus_s1.jpg` through `defocus_s3.jpg`. |
| Motion | Keep focus fixed and move the camera during exposure in three intended amounts. Use `motion_s1.jpg` through `motion_s3.jpg`. |

Keep every attempt with the same physical page ID. Manual grades describe the intended blur. Actual sharpness can reverse between S2 and S3. Write eight lines on each page, then review spelling, case, punctuation and line breaks against the clear image. The second page in this batch used pen even though its copy passage mentions pencil. The original templates remain separate from the reviewed transcripts.

```shell
python -m deblurring.collection init --root data/new_capture --writer writer2 --phone phone2
python -m deblurring.collection audit --root data/deblur_capture_pilot --report outputs/capture-audit.json
python -m deblurring.collection export --root data/deblur_capture_pilot --output outputs/capture-manifests
```

Initialize only a new capture kit. The audit checks readability, missing or duplicate images, paths, verified transcripts, split consistency and file hashes. Export writes `clean.jsonl` for synthetic blur and `real_unaligned.jsonl` for real captures. Ground-truth point spread functions and pixel registration are unavailable for the real shots. The archived batch passed its 21-image completeness check.
