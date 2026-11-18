# Shadow removal evaluation

Saved-result report. Scope and selection policy are recorded below.

| kind | method | pages | photos | cer | wer | psnr_db | ssim |
|---|---|---|---|---|---|---|---|
| clear | none | 1 | 1 | 0.0249 | 0.0548 | N/A | 1.0000 |
| clear | fixed | 1 | 1 | 0.0100 | 0.0137 | 18.5722 | 0.9690 |
| clear | stroke_aware | 1 | 1 | 0.0100 | 0.0137 | 18.6738 | 0.9695 |
| clear | docres | 1 | 1 | 0.0125 | 0.0274 | 11.6455 | 0.8996 |
| synthetic | none | 1 | 2 | 0.0910 | 0.2123 | 13.1256 | 0.7815 |
| synthetic | fixed | 1 | 2 | 0.0112 | 0.0205 | 19.4265 | 0.9613 |
| synthetic | stroke_aware | 1 | 2 | 0.0150 | 0.0411 | 19.5592 | 0.9620 |
| synthetic | docres | 1 | 2 | 0.0137 | 0.0342 | 16.7051 | 0.9396 |

CER/WER above are fractions, aggregated from edit counts. Real unaligned pixel metrics are excluded.
Repeated variants of a page are not independent pages. Synthetic results do not validate real shadows.

## Protocol

```json
{
  "manifest_digest": "9ccbc507d2b4d05eb23b92d64723c5bf9203c34ab4c64788400a472c44f31cd8",
  "split": "tuning",
  "config": {
    "method": "stroke_aware",
    "window": 31,
    "smooth_sigma": 1.5,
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
    "input": "unaltered line crops replicated to RGB; standard TrOCR processor; no OCR fine tuning"
  },
  "model": {
    "architecture_revision": "d3e3a18c7c7ad10e4615ca2eb6a10f83128d8560",
    "weights_sha256": "1d6a89d754fe1e58ffd1865eab0ef3f03344798d39197b2d9a77ce4fbc8c02fd",
    "device": "cuda",
    "dtype": "torch.float16",
    "max_side": 512,
    "task": "deshadowing",
    "prompt": "upstream 1024x1024 channel dilation 7 and median 21; whole image",
    "source_note": "Existing community mirror; official OneDrive bytes not independently verified",
    "memory_policy": "aspect-preserving downscale and illumination reconstruction; no tiling"
  },
  "source_hashes": {
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\__init__.py": "a4eb5867bf71457894b9e83490e6601b5f4782ee38acc41fc15c5f03be9b15ad",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\__main__.py": "6d8b7d7846a845059d7a3107143f11131f63c5511d669b44085b15ec5e3d2279",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\api.py": "dd1a2448753185332f6071420eda033cc20506ddcea54cc3f90342aeb2d22dde",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\cli.py": "2e37f235d51af102b954998d1dc4874e7961d07bc0f722c7dfe5ed5d57112ae5",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\collection.py": "da7ecbf6e4c6699c883722a29be04ff5c89a281a3cabc3a67cd2e86eb2ac8488",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\docres.py": "96667e3c15a950fb7483f13869842ef8b6a7d1e13d004a1a3de9245dbfaf8ae6",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\report.py": "0eaf55e4e8cd36914043b76d872229b9fd05b7ca6b07a226db2471068286c9fe",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\smoke.py": "95a17abc074e5462b575390adab9e16c0d65dbcadcc33ee7ebb9ea54db3f78fb",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\study.py": "71ca3a8ba2a8f065094ea903d803f3732a7836b9178194ccfd0cad66d71c40ef",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\synthetic.py": "af6c0ebf6b659984481762ccfe1ec448f5bd83b5c561776a2e84de15fee5e607",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\verify_model.py": "e8393db92b405a793649dc4e00203850a526fdd64b8fc6aceeb073276678682f"
  },
  "scope": "No test-set selection. Real unaligned PSNR/SSIM excluded. Line boxes require visual review."
}
```
