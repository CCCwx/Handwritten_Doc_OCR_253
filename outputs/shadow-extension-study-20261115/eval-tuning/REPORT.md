# Shadow removal evaluation

Saved-result report. Scope and selection policy are recorded below.

| kind | method | pages | photos | cer | wer | psnr_db | ssim |
|---|---|---|---|---|---|---|---|
| clear | none | 2 | 2 | 0.0500 | 0.1429 | N/A | 1.0000 |
| clear | fixed | 2 | 2 | 0.0522 | 0.1615 | 21.1271 | 0.9864 |
| clear | adaptive_only | 2 | 2 | 0.0500 | 0.1491 | 21.1418 | 0.9848 |
| clear | adaptive_mask | 2 | 2 | 0.0500 | 0.1491 | 21.3251 | 0.9854 |
| clear | no_adaptive_window | 2 | 2 | 0.0478 | 0.1491 | 21.2957 | 0.9864 |
| clear | no_mask | 2 | 2 | 0.0500 | 0.1491 | 21.0296 | 0.9842 |
| clear | no_color | 2 | 2 | 0.0500 | 0.1491 | 21.3251 | 0.9854 |
| clear | gamma_095 | 2 | 2 | 0.0500 | 0.1491 | 20.4739 | 0.9838 |
| clear | stroke_aware | 2 | 2 | 0.0500 | 0.1491 | 21.2369 | 0.9849 |
| clear | docres | 2 | 2 | 0.0400 | 0.1242 | 23.6345 | 0.9832 |
| real_shadow | none | 2 | 4 | 0.0417 | 0.0839 | N/A | N/A |
| real_shadow | fixed | 2 | 4 | 0.0206 | 0.0652 | N/A | N/A |
| real_shadow | adaptive_only | 2 | 4 | 0.0228 | 0.0745 | N/A | N/A |
| real_shadow | adaptive_mask | 2 | 4 | 0.0250 | 0.0776 | N/A | N/A |
| real_shadow | no_adaptive_window | 2 | 4 | 0.0350 | 0.1025 | N/A | N/A |
| real_shadow | no_mask | 2 | 4 | 0.0233 | 0.0745 | N/A | N/A |
| real_shadow | no_color | 2 | 4 | 0.0250 | 0.0776 | N/A | N/A |
| real_shadow | gamma_095 | 2 | 4 | 0.0278 | 0.0870 | N/A | N/A |
| real_shadow | stroke_aware | 2 | 4 | 0.0278 | 0.0870 | N/A | N/A |
| real_shadow | docres | 2 | 4 | 0.0167 | 0.0466 | N/A | N/A |
| synthetic | none | 2 | 14 | 0.0314 | 0.0949 | 13.2879 | 0.8585 |
| synthetic | fixed | 2 | 14 | 0.0513 | 0.1562 | 22.9116 | 0.9853 |
| synthetic | adaptive_only | 2 | 14 | 0.0522 | 0.1562 | 22.6626 | 0.9833 |
| synthetic | adaptive_mask | 2 | 14 | 0.0530 | 0.1579 | 22.7643 | 0.9837 |
| synthetic | no_adaptive_window | 2 | 14 | 0.0494 | 0.1508 | 22.8984 | 0.9848 |
| synthetic | no_mask | 2 | 14 | 0.0506 | 0.1508 | 22.5704 | 0.9828 |
| synthetic | no_color | 2 | 14 | 0.0530 | 0.1579 | 22.7643 | 0.9837 |
| synthetic | gamma_095 | 2 | 14 | 0.0522 | 0.1553 | 21.8667 | 0.9823 |
| synthetic | stroke_aware | 2 | 14 | 0.0524 | 0.1562 | 22.6817 | 0.9832 |
| synthetic | docres | 2 | 14 | 0.0395 | 0.1207 | 21.0591 | 0.9691 |

CER/WER above are fractions, aggregated from edit counts. Real unaligned pixel metrics are excluded.
Repeated variants of a page are not independent pages. Synthetic results do not validate real shadows.

## Protocol

```json
{
  "manifest_digest": "085290ad4878ce7fe03024428e55edf27eb105be4bb308edb473cf9c6b3ad05a",
  "split": "tuning",
  "config": {
    "method": "stroke_aware",
    "window": 31,
    "smooth_sigma": 3.0,
    "adaptive_window": true,
    "protect_text": true,
    "per_channel": true,
    "stroke_multiplier": 6.0,
    "sauvola_k": 0.15,
    "gamma": 1.0,
    "percentile": 95.0,
    "epsilon": 0.0001,
    "max_gain": 8.0
  },
  "methods": [
    "none",
    "fixed",
    "adaptive_only",
    "adaptive_mask",
    "no_adaptive_window",
    "no_mask",
    "no_color",
    "gamma_095",
    "stroke_aware",
    "docres"
  ],
  "ocr": {
    "model": "microsoft/trocr-base-handwritten",
    "path": "D:\\Handwritten_Doc_OCR_253\\weights\\trocr",
    "device": "cuda",
    "dtype": "float32",
    "num_beams": 1,
    "do_sample": false,
    "max_new_tokens": 96,
    "batch_size": 8,
    "input": "unaltered grayscale/RGB line crops; grayscale replicated to RGB; standard TrOCR processor; no OCR fine tuning"
  },
  "model": {
    "architecture_revision": "d3e3a18c7c7ad10e4615ca2eb6a10f83128d8560",
    "weights_sha256": "1d6a89d754fe1e58ffd1865eab0ef3f03344798d39197b2d9a77ce4fbc8c02fd",
    "device": "cuda",
    "dtype": "torch.float16",
    "max_side": 1024,
    "task": "deshadowing",
    "prompt": "upstream 1024x1024 channel dilation 7 and median 21; whole image",
    "source_note": "Existing community mirror; official OneDrive bytes not independently verified",
    "memory_policy": "aspect-preserving downscale and illumination reconstruction; no tiling"
  },
  "source_hashes": {
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\__init__.py": "a4eb5867bf71457894b9e83490e6601b5f4782ee38acc41fc15c5f03be9b15ad",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\__main__.py": "6d8b7d7846a845059d7a3107143f11131f63c5511d669b44085b15ec5e3d2279",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\api.py": "dd1a2448753185332f6071420eda033cc20506ddcea54cc3f90342aeb2d22dde",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\cli.py": "2cc3a56b298cf0d2e7be9c5a45d379d89dcb8a6ba361e8289727ff2caaa09506",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\collection.py": "80fc520be32adf858e2963a668b9941c77de05a82b4e8c709b7b8f4d4c177bd7",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\docres.py": "96667e3c15a950fb7483f13869842ef8b6a7d1e13d004a1a3de9245dbfaf8ae6",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\pilot_report.py": "e82e8d2c63cbb5a4ae37c11d46cb12c31b0702faf818e9a818fad40c57db9d7c",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\report.py": "91b6910e505cde08c23eeb385f4028b597fb2f86d211358df7a0da8091ae26c3",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\smoke.py": "95a17abc074e5462b575390adab9e16c0d65dbcadcc33ee7ebb9ea54db3f78fb",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\study.py": "9c1dd9a98748d09849e2787060c166d41c4025fe4cf97ed426b6ff5155e906d6",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\synthetic.py": "af6c0ebf6b659984481762ccfe1ec448f5bd83b5c561776a2e84de15fee5e607",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\verify_model.py": "e8393db92b405a793649dc4e00203850a526fdd64b8fc6aceeb073276678682f"
  },
  "scope": "No test-set selection. Real unaligned PSNR/SSIM excluded. Line boxes require visual review."
}
```
