# Shadow removal evaluation

Saved-result report. Scope and selection policy are recorded below.

| kind | method | pages | photos | cer | wer | psnr_db | ssim |
|---|---|---|---|---|---|---|---|
| clear | none | 2 | 2 | 0.0220 | 0.0843 | N/A | 1.0000 |
| clear | fixed | 2 | 2 | 0.0220 | 0.0783 | 17.5113 | 0.8881 |
| clear | adaptive_only | 2 | 2 | 0.0242 | 0.0843 | 17.0909 | 0.8788 |
| clear | adaptive_mask | 2 | 2 | 0.0242 | 0.0843 | 17.7505 | 0.8942 |
| clear | no_adaptive_window | 2 | 2 | 0.0242 | 0.0843 | 20.3833 | 0.9058 |
| clear | no_mask | 2 | 2 | 0.0242 | 0.0843 | 19.3141 | 0.8841 |
| clear | no_color | 2 | 2 | 0.0242 | 0.0843 | 20.1276 | 0.8996 |
| clear | gamma_095 | 2 | 2 | 0.0209 | 0.0723 | 19.1105 | 0.8943 |
| clear | stroke_aware | 2 | 2 | 0.0242 | 0.0843 | 20.1512 | 0.8991 |
| clear | docres | 2 | 2 | 0.0198 | 0.0602 | 21.1876 | 0.9472 |
| real_shadow | none | 2 | 6 | 0.0271 | 0.0763 | N/A | N/A |
| real_shadow | fixed | 2 | 6 | 0.0205 | 0.0643 | N/A | N/A |
| real_shadow | adaptive_only | 2 | 6 | 0.0242 | 0.0743 | N/A | N/A |
| real_shadow | adaptive_mask | 2 | 6 | 0.0227 | 0.0683 | N/A | N/A |
| real_shadow | no_adaptive_window | 2 | 6 | 0.0191 | 0.0542 | N/A | N/A |
| real_shadow | no_mask | 2 | 6 | 0.0253 | 0.0743 | N/A | N/A |
| real_shadow | no_color | 2 | 6 | 0.0216 | 0.0643 | N/A | N/A |
| real_shadow | gamma_095 | 2 | 6 | 0.0202 | 0.0602 | N/A | N/A |
| real_shadow | stroke_aware | 2 | 6 | 0.0224 | 0.0663 | N/A | N/A |
| real_shadow | docres | 2 | 6 | 0.0231 | 0.0703 | N/A | N/A |
| synthetic | none | 2 | 14 | 0.0371 | 0.1033 | 17.4939 | 0.8626 |
| synthetic | fixed | 2 | 14 | 0.0220 | 0.0766 | 18.4960 | 0.8898 |
| synthetic | adaptive_only | 2 | 14 | 0.0228 | 0.0731 | 17.9726 | 0.8803 |
| synthetic | adaptive_mask | 2 | 14 | 0.0234 | 0.0783 | 18.4972 | 0.8923 |
| synthetic | no_adaptive_window | 2 | 14 | 0.0220 | 0.0749 | 22.2576 | 0.9135 |
| synthetic | no_mask | 2 | 14 | 0.0239 | 0.0766 | 21.4271 | 0.8981 |
| synthetic | no_color | 2 | 14 | 0.0234 | 0.0783 | 22.1301 | 0.9096 |
| synthetic | gamma_095 | 2 | 14 | 0.0231 | 0.0775 | 21.1035 | 0.9045 |
| synthetic | stroke_aware | 2 | 14 | 0.0231 | 0.0757 | 22.1187 | 0.9090 |
| synthetic | docres | 2 | 14 | 0.0218 | 0.0594 | 20.0412 | 0.9223 |

CER/WER above are fractions, aggregated from edit counts. Real unaligned pixel metrics are excluded.
Repeated variants of a page are not independent pages. Synthetic results do not validate real shadows.

## Protocol

```json
{
  "manifest_digest": "085290ad4878ce7fe03024428e55edf27eb105be4bb308edb473cf9c6b3ad05a",
  "split": "test",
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
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\pilot_report.py": "0f91416d821b5ebc4b537cc1d3203959973c72e4ae22ea4b3e315f3c993ddab6",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\report.py": "91b6910e505cde08c23eeb385f4028b597fb2f86d211358df7a0da8091ae26c3",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\smoke.py": "95a17abc074e5462b575390adab9e16c0d65dbcadcc33ee7ebb9ea54db3f78fb",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\study.py": "9c1dd9a98748d09849e2787060c166d41c4025fe4cf97ed426b6ff5155e906d6",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\synthetic.py": "af6c0ebf6b659984481762ccfe1ec448f5bd83b5c561776a2e84de15fee5e607",
    "D:\\Handwritten_Doc_OCR_253\\shadow_removal\\verify_model.py": "e8393db92b405a793649dc4e00203850a526fdd64b8fc6aceeb073276678682f"
  },
  "scope": "No test-set selection. Real unaligned PSNR/SSIM excluded. Line boxes require visual review."
}
```
