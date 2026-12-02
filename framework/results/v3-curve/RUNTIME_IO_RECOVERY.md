# Runtime I/O recovery (same numerical experiment)

The frozen experiment encountered macOS cold-file I/O problems. This addendum records availability changes after the OCR freeze; it does not amend any frozen numerical source, input, crop, configuration, reference, or model.

- Process starts produced **296 + 0 + 332 = 628** new unique predictions. The first decoding process stopped on a transient PNG read failure. The next process stalled during imports and produced no predictions. The final decoding process completed the remaining 332.
- The failing PNG reread successfully with its original frozen SHA. No crop was regenerated. All 296 completed values and all 2,383 historical cache values remained unchanged; the final cache has 3,011 values.
- A local temporary input mirror contains 1,309 actual copied files, including all 1,299 frozen numerical artifacts and 657 crop PNGs. No symlinks were used. Consumed input bytes and the three copied-back result files were independently checked against their original counterparts.
- Transformers remained **4.57.6**. A temporary read cache was extracted from the same official wheel: all 2,240 package resources matched the original installed RECORD, and all 2,214 Python sources also matched actual original-source hashes observed before OCR. Only the read location changed through PYTHONPATH; the original environment was not upgraded or overwritten. Torch, Hugging Face Hub, the original model path, CPU threads, and decoding settings were unchanged.
- Earlier, three same-revision/hash model files were downloaded as a fallback while original cloud placeholders hydrated. Those fallback copies were never installed or used, then removed. All eight original model files passed identity checks.

The final raw results correctly retain **332 new crops and 166.33 seconds for the last decoding loop**. That duration excludes earlier attempts, model loading, I/O preparation, and extraction. It is not a complete experiment runtime or speed comparison.

The independent post check passed for all 84 page/method scores, 24 micro summaries, 657 prediction slots, 51 numerical sources, eight model files, 137 frozen evidence files, and 1,299 numerical artifacts. The original pre-OCR verifier remains unchanged; the versioned post verifier explicitly checks resumed execution and same-byte read caches.

Evidence: [resume freeze](ocr-resume-freeze.json), [mirror inventory](io-mirror-before.json), [copy-back completion](io-mirror-completion.json), [runtime cache](runtime-io-cache-before.json), [independent verification](verification.json). Detailed runtime scripts and snapshots are in the full study's `replay/runtime/` directory; [post-check explanation](/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/pipeline-v3-curve-20261129/replay/POST_RESUME_README.md) describes the versioned audit.
