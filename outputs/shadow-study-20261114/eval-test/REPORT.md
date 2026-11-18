# Shadow removal evaluation

Saved-result report. Scope and selection policy are recorded below.

| kind | method | pages | photos | cer | wer | psnr_db | ssim |
|---|---|---|---|---|---|---|---|
| clear | none | 1 | 1 | 0.0320 | 0.0909 | N/A | 1.0000 |
| clear | fixed | 1 | 1 | 0.0099 | 0.0519 | 16.3288 | 0.9363 |
| clear | stroke_aware | 1 | 1 | 0.0099 | 0.0519 | 16.2830 | 0.9320 |
| clear | docres | 1 | 1 | 0.0099 | 0.0519 | 18.1359 | 0.9505 |
| real_shadow | none | 1 | 3 | 0.0805 | 0.1818 | N/A | N/A |
| real_shadow | fixed | 1 | 3 | 0.0115 | 0.0606 | N/A | N/A |
| real_shadow | stroke_aware | 1 | 3 | 0.0123 | 0.0606 | N/A | N/A |
| real_shadow | docres | 1 | 3 | 0.0090 | 0.0563 | N/A | N/A |
| synthetic | none | 1 | 7 | 0.0725 | 0.1688 | 15.6866 | 0.8699 |
| synthetic | fixed | 1 | 7 | 0.0144 | 0.0631 | 17.1942 | 0.9372 |
| synthetic | stroke_aware | 1 | 7 | 0.0137 | 0.0575 | 17.6091 | 0.9361 |
| synthetic | docres | 1 | 7 | 0.0155 | 0.0594 | 18.0065 | 0.9401 |

CER/WER above are fractions, aggregated from edit counts. Real unaligned pixel metrics are excluded.
Repeated variants of a page are not independent pages. Synthetic results do not validate real shadows.

## Protocol

```json
{
  "manifest_digest": "bf44290dabe269bf080ab60df29b82dd534a449c0a7b45b84bca2b8afe3026c8",
  "split": "test",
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
