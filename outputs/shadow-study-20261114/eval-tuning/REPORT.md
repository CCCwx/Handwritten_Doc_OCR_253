# Shadow removal evaluation

Saved-result report. Scope and selection policy are recorded below.

| kind | method | pages | photos | cer | wer | psnr_db | ssim |
|---|---|---|---|---|---|---|---|
| clear | none | 2 | 2 | 0.0225 | 0.0748 | N/A | 1.0000 |
| clear | fixed | 2 | 2 | 0.0100 | 0.0272 | 15.8816 | 0.9351 |
| clear | adaptive_only | 2 | 2 | 0.0112 | 0.0340 | 15.9096 | 0.9357 |
| clear | adaptive_mask | 2 | 2 | 0.0125 | 0.0340 | 16.0819 | 0.9379 |
| clear | no_mask | 2 | 2 | 0.0100 | 0.0340 | 16.5357 | 0.9329 |
| clear | no_color | 2 | 2 | 0.0125 | 0.0340 | 16.6440 | 0.9394 |
| clear | gamma_095 | 2 | 2 | 0.0100 | 0.0340 | 16.1511 | 0.9323 |
| clear | stroke_aware | 2 | 2 | 0.0100 | 0.0340 | 16.7555 | 0.9354 |
| clear | docres | 2 | 2 | 0.0163 | 0.0612 | 19.1962 | 0.9575 |
| real_shadow | none | 2 | 6 | 0.1850 | 0.3175 | N/A | N/A |
| real_shadow | fixed | 2 | 6 | 0.0404 | 0.0907 | N/A | N/A |
| real_shadow | adaptive_only | 2 | 6 | 0.0421 | 0.0930 | N/A | N/A |
| real_shadow | adaptive_mask | 2 | 6 | 0.0450 | 0.0839 | N/A | N/A |
| real_shadow | no_mask | 2 | 6 | 0.0496 | 0.0975 | N/A | N/A |
| real_shadow | no_color | 2 | 6 | 0.0450 | 0.0839 | N/A | N/A |
| real_shadow | gamma_095 | 2 | 6 | 0.0462 | 0.0884 | N/A | N/A |
| real_shadow | stroke_aware | 2 | 6 | 0.0454 | 0.0884 | N/A | N/A |
| real_shadow | docres | 2 | 6 | 0.0383 | 0.0726 | N/A | N/A |
| synthetic | none | 2 | 14 | 0.0804 | 0.1817 | 15.5527 | 0.8685 |
| synthetic | fixed | 2 | 14 | 0.0127 | 0.0389 | 16.6166 | 0.9352 |
| synthetic | adaptive_only | 2 | 14 | 0.0134 | 0.0408 | 16.6391 | 0.9357 |
| synthetic | adaptive_mask | 2 | 14 | 0.0145 | 0.0428 | 16.7666 | 0.9371 |
| synthetic | no_mask | 2 | 14 | 0.0112 | 0.0389 | 17.4993 | 0.9345 |
| synthetic | no_color | 2 | 14 | 0.0145 | 0.0428 | 17.5256 | 0.9399 |
| synthetic | gamma_095 | 2 | 14 | 0.0134 | 0.0447 | 16.9959 | 0.9331 |
| synthetic | stroke_aware | 2 | 14 | 0.0136 | 0.0457 | 17.6457 | 0.9359 |
| synthetic | docres | 2 | 14 | 0.0196 | 0.0690 | 18.6886 | 0.9449 |

CER/WER above are fractions, aggregated from edit counts. Real unaligned pixel metrics are excluded.
Repeated variants of a page are not independent pages. Synthetic results do not validate real shadows.

## Protocol

```json
{
  "manifest_digest": "bf44290dabe269bf080ab60df29b82dd534a449c0a7b45b84bca2b8afe3026c8",
  "split": "tuning",
  "config": {
    "method": "stroke_aware",
    "window": 31,
    "smooth_sigma": 3.0,
    "adaptive_window": true,
    "protect_text": true,
    "per_channel": true,
    "stroke_multiplier": 10.0,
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
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\cli.py": "ac624a905b22f008a625194910f0c01b8c858541b7ebdf4f020d5b568be4b814",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\collection.py": "80fc520be32adf858e2963a668b9941c77de05a82b4e8c709b7b8f4d4c177bd7",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\docres.py": "96667e3c15a950fb7483f13869842ef8b6a7d1e13d004a1a3de9245dbfaf8ae6",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\pilot_report.py": "aef6cb625e194ff6543bceaf08891b6130d528f703d430ed366b251f10d1949d",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\report.py": "91b6910e505cde08c23eeb385f4028b597fb2f86d211358df7a0da8091ae26c3",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\smoke.py": "95a17abc074e5462b575390adab9e16c0d65dbcadcc33ee7ebb9ea54db3f78fb",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\study.py": "9763e55b9d8ad07e6ed0ed7c378071e3f8468a213a1e4ffe1c04a761da78eae8",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\synthetic.py": "af6c0ebf6b659984481762ccfe1ec448f5bd83b5c561776a2e84de15fee5e607",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\verify_model.py": "e8393db92b405a793649dc4e00203850a526fdd64b8fc6aceeb073276678682f"
  },
  "scope": "No test-set selection. Real unaligned PSNR/SSIM excluded. Line boxes require visual review."
}
```
