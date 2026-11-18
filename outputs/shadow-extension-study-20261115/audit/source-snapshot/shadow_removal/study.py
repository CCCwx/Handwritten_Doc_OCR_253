"""RGB preparation, paired synthetic sweeps, tuning and frozen evaluation."""

import csv
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from framework.io import read_image, write_image, write_json
from framework.metrics import image_metrics
from framework.segmentation import line_boxes
from .api import ShadowConfig, ShadowModule, luminance
from .collection import audit, read_collection, sha256
from .synthetic import sweep_specs, synthesize


def new_directory(path):
    path = Path(path).resolve()
    if path.exists() and any(path.iterdir()):
        raise FileExistsError(f"Use a new empty output directory: {path}")
    path.mkdir(parents=True, exist_ok=True)
    return path


def load_manifest(path):
    path = Path(path).resolve()
    content = json.loads(path.read_text(encoding="utf-8-sig"))
    records = content["records"]
    ids, splits = set(), {}
    if not records:
        raise ValueError("Empty manifest")
    for row in records:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", row["sample_id"]):
            raise ValueError("Sample IDs must use letters, digits, underscore or hyphen")
        if row["sample_id"] in ids or row["split"] not in {"tuning", "test"}:
            raise ValueError("Duplicate sample or invalid split")
        ids.add(row["sample_id"])
        if row["page_id"] in splits and splits[row["page_id"]] != row["split"]:
            raise ValueError("Page leakage across tuning/test")
        splits[row["page_id"]] = row["split"]
        for name in ("input", "reference"):
            if row.get(name):
                row[name] = str((path.parent / row[name]).resolve())
                if not Path(row[name]).is_file():
                    raise FileNotFoundError(row[name])
    return records


def manifest_digest(records):
    entries = []
    for row in records:
        entries.append(dict(row, input_sha256=sha256(row["input"]),
                            reference_sha256=sha256(row["reference"]) if row.get("reference") else None))
    return hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()


def prepare(root, output, width=1280):
    root = Path(root).resolve()
    if not isinstance(width, int) or width < 128:
        raise ValueError("Preparation width must be integer >=128")
    check = audit(root)
    if not check["ready"]:
        raise ValueError("Capture audit failed: " + "; ".join(check["errors"][:5]))
    target = new_directory(output)
    records = []
    for page in read_collection(root)["pages"]:
        lines = (root / page["transcript"]).read_text(encoding="utf-8-sig").splitlines()
        lines = [line.strip() for line in lines if line.strip()]
        captures = [{"sample_id": page["page_id"] + "-clear", "input": page["clean"], "kind": "clear",
                     "line_boxes": page.get("clean_line_boxes")}]
        captures += [dict(c, kind="real_shadow") for c in page["captures"]]
        for capture in captures:
            source = root / capture["input"]
            with Image.open(source) as opened:
                image = ImageOps.exif_transpose(opened).convert("RGB")
                image = image.rotate(capture.get("rotation_ccw", page["rotation_ccw"]), expand=True)
                w, h = image.size
                region = capture.get("crop", page["crop"])
                if len(region) != 4 or not 0 <= region[0] < region[2] <= 1 or not 0 <= region[1] < region[3] <= 1:
                    raise ValueError("Invalid capture crop")
                crop = [round(v * (w if i % 2 == 0 else h)) for i, v in enumerate(region)]
                image = image.crop(crop)
                image = image.resize((width, round(image.height * width / image.width)), Image.Resampling.LANCZOS)
                array = np.asarray(image, dtype=np.float32) / 255
            boxes = capture.get("line_boxes")
            if boxes is None:
                boxes, segmentation = line_boxes(luminance(array), expected=len(lines))
            else:
                segmentation = {"mode": "provided_on_prepared_input", "detected_lines": len(boxes)}
            if len(boxes) != len(lines):
                raise ValueError(f"Line count mismatch: {capture['sample_id']}")
            for x0, y0, x1, y1 in boxes:
                if not 0 <= x0 < x1 <= array.shape[1] or not 0 <= y0 < y1 <= array.shape[0]:
                    raise ValueError("Invalid line box")
            destination = target / "images" / f"{capture['sample_id']}.png"
            write_image(destination, array)
            preview = image.copy()
            draw = ImageDraw.Draw(preview)
            for i, box in enumerate(boxes, 1):
                draw.rectangle(tuple(box), outline="red", width=2)
                draw.text(tuple(box[:2]), str(i), fill="red")
            (target / "line-previews").mkdir(exist_ok=True)
            preview.save(target / "line-previews" / (capture["sample_id"] + ".jpg"))
            records.append({"sample_id": capture["sample_id"], "page_id": page["page_id"], "split": page["split"],
                            "kind": capture["kind"], "input": str(destination),
                            "reference": str(target / "images" / f"{page['page_id']}-clear.png"),
                            "aligned": capture["kind"] == "clear", "lines": lines, "line_boxes": boxes,
                            "transcript_verified": page.get("transcript_verified", False), "pen": page["pen"],
                            "writer": page.get("writer"), "device_model": capture.get("device_model", page.get("device_model")),
                            "condition": capture.get("condition", "clear" if capture["kind"] == "clear" else None),
                            "nominal_severity": capture.get("severity"), "edge": capture.get("edge"),
                            "source_sha256": sha256(source), "segmentation": segmentation,
                            "preparation": {"crop": crop, "resize_width": width, "color": "RGB",
                                            "note": "No restoration-dependent crop or reference-based input alignment"}})
    write_json(target / "records.json", {"records": records, "audit": check,
               "protocol": "Frozen boxes on each raw input; inspect previews; expected-line fallback disclosed"})
    return target / "records.json"


def build_synthetic(manifest, output):
    records = load_manifest(manifest)
    target = new_directory(output)
    result = records.copy()
    for row in records:
        if row["kind"] != "clear":
            continue
        reference = read_image(row["input"])
        for name, spec in sweep_specs():
            name = name.replace(".", "p")
            sample_id = row["page_id"] + "-synthetic-" + name
            image, mask, illumination = synthesize(reference, spec)
            destination = target / "images" / (sample_id + ".png")
            write_image(destination, image)
            write_image(target / "masks" / (sample_id + ".png"), mask)
            (target / "illumination").mkdir(exist_ok=True)
            np.save(target / "illumination" / (sample_id + ".npy"), illumination)
            result.append(dict(row, sample_id=sample_id, kind="synthetic", input=str(destination),
                               reference=row["input"], aligned=True, shadow_spec=asdict(spec)))
    write_json(target / "records.json", {"records": result, "seed": 253})
    return target / "records.json"


def variants(config):
    return {"fixed": ShadowConfig(method="fixed", window=31, smooth_sigma=3.0),
            "adaptive_only": replace(config, protect_text=False, per_channel=False, gamma=1.0, max_gain=None),
            "adaptive_mask": replace(config, per_channel=False, gamma=1.0, max_gain=None),
            "no_mask": replace(config, protect_text=False),
            "no_adaptive_window": replace(config, adaptive_window=False),
            "no_color": replace(config, per_channel=False),
            "gamma_095": replace(config, gamma=.95), "stroke_aware": config}


def tune(manifest, output, objective="synthetic_psnr"):
    if objective not in {"synthetic_psnr", "real_cer"}:
        raise ValueError("Unknown tuning objective")
    records = load_manifest(manifest)
    tuning = [r for r in records if r["split"] == "tuning" and r["kind"] == "synthetic"]
    if not tuning:
        raise ValueError("Synthetic tuning records are required")
    real_tuning = [r for r in records if r["split"] == "tuning" and r["kind"] == "real_shadow"]
    recognizer = None
    if objective == "real_cer":
        if not real_tuning or any(not r.get("transcript_verified") or not r.get("line_boxes") for r in real_tuning):
            raise ValueError("Real CER tuning requires reviewed tuning transcripts and line boxes")
        from framework.ocr import FixedTrOCR
        recognizer = FixedTrOCR()
    target = new_directory(output)
    search = []
    for multiplier in (6.0, 10.0):
        for sigma in (1.5, 3.0):
            config = ShadowConfig(stroke_multiplier=multiplier, smooth_sigma=sigma)
            scores = []
            for row in tuning:
                restored = ShadowModule(config).run(read_image(row["input"])).image
                # Compare the same quantized RGB image that subsequent OCR will read.
                restored = np.rint(restored * 255).astype(np.float32) / 255
                score = image_metrics(read_image(row["reference"]), restored)["psnr_db"]
                scores.append(score if score is not None else 100.0)
            candidate = {"config": asdict(config), "mean_psnr_db": float(np.mean(scores))}
            if recognizer is not None:
                from framework.ocr import recognition_metrics
                counts = dict(char_errors=0, char_count=0, word_errors=0, word_count=0)
                predictions = []
                for row in real_tuning:
                    restored = ShadowModule(config).run(read_image(row["input"])).image
                    restored = np.rint(restored * 255).astype(np.float32) / 255
                    crops = [restored[y0:y1, x0:x1] for x0, y0, x1, y1 in row["line_boxes"]]
                    predicted = recognizer.predict(crops)
                    measured = recognition_metrics(row["lines"], predicted)
                    for key in counts:
                        counts[key] += measured[key]
                    predictions.append({"sample_id": row["sample_id"], "predicted_lines": predicted, "metrics": measured})
                candidate.update(counts, real_cer=counts["char_errors"] / counts["char_count"],
                                 real_wer=counts["word_errors"] / counts["word_count"], predictions=predictions)
            search.append(candidate)
            print("tune", config.stroke_multiplier, config.smooth_sigma,
                  candidate.get("real_cer", candidate["mean_psnr_db"]), flush=True)
    if objective == "real_cer":
        selected = max(search, key=lambda item: (-item["real_cer"], -item["real_wer"], item["mean_psnr_db"]))
    else:
        selected = max(search, key=lambda item: item["mean_psnr_db"])
    write_json(target / "frozen.json", {"schema": 1, "manifest_digest": manifest_digest(records),
               "config": selected["config"], "search": search,
               "selection": "Real tuning micro CER; tie-break WER, then synthetic PSNR" if objective == "real_cer" else "Mean paired synthetic tuning PSNR only; not an OCR-selected winner",
               "objective": objective, "ocr": recognizer.metadata if recognizer else None,
               "tuning_pages": sorted({r["page_id"] for r in tuning}),
               "fixed_baseline": {"window": 31, "smooth_sigma": 3.0}})
    return target / "frozen.json"


def benchmark(manifest, output, methods, split="tuning", frozen=None, ocr=False, max_side=1024):
    records = load_manifest(manifest)
    digest = manifest_digest(records)
    config = ShadowConfig()
    if frozen:
        frozen_value = json.loads(Path(frozen).read_text(encoding="utf-8"))
        if frozen_value["manifest_digest"] != digest:
            raise ValueError("Manifest/images differ from frozen tuning inputs")
        config = ShadowConfig(**frozen_value["config"])
    elif split == "test":
        raise ValueError("Test evaluation requires --frozen from tuning")
    definitions = variants(config)
    if not methods or len(set(methods)) != len(methods) or set(methods) - ({"none", "docres"} | set(definitions)):
        raise ValueError("Invalid or duplicate benchmark methods")
    selected = [r for r in records if r["split"] == split]
    if not selected:
        raise ValueError("No samples in selected split")
    if ocr and any(not r.get("transcript_verified") or not r.get("line_boxes") for r in selected):
        raise ValueError("OCR requires reviewed actual transcripts and frozen line boxes")
    target = new_directory(output)
    model = None
    if "docres" in methods:
        from .docres import DocResShadow
        model = DocResShadow(max_side=max_side)
    recognizer = None
    if ocr:
        from framework.ocr import FixedTrOCR
        recognizer = FixedTrOCR()
    rows = []
    for record in selected:
        image = read_image(record["input"])
        reference = read_image(record["reference"]) if record.get("reference") else None
        for method in methods:
            info, elapsed = {}, 0.0
            if method == "none":
                restored = image.copy()
            else:
                result = (model if method == "docres" else ShadowModule(definitions[method])).run(image)
                restored, info, elapsed = result.image, result.diagnostics, result.elapsed_ms
            destination = target / "restored" / record["sample_id"] / (method + ".png")
            write_image(destination, restored)
            stored = read_image(destination)
            row = {"sample_id": record["sample_id"], "page_id": record["page_id"], "kind": record["kind"],
                   "writer": record.get("writer"), "device_model": record.get("device_model"),
                   "condition": record.get("condition"), "edge": record.get("edge"),
                   "pen": record.get("pen"), "split": split, "method": method, "elapsed_ms": elapsed,
                   "psnr_db": None, "ssim": None, "cer": None, "wer": None,
                   "pixel_metric_note": "Unaligned real photos; pixel metrics intentionally unavailable"}
            if reference is not None and record.get("aligned"):
                row.update(image_metrics(reference, stored))
                row["pixel_metric_note"] = "Strictly aligned paired RGB, data_range=1"
            prediction = None
            if recognizer:
                from framework.ocr import recognition_metrics
                for x0, y0, x1, y1 in record["line_boxes"]:
                    if not 0 <= x0 < x1 <= stored.shape[1] or not 0 <= y0 < y1 <= stored.shape[0]:
                        raise ValueError("Frozen OCR line box falls outside image")
                crops = [stored[y0:y1, x0:x1] for x0, y0, x1, y1 in record["line_boxes"]]
                prediction = recognizer.predict(crops)
                row.update(recognition_metrics(record["lines"], prediction))
            write_json(destination.with_suffix(".json"), {"metrics": row, "diagnostics": info,
                       "reference_lines": record.get("lines"), "predicted_lines": prediction,
                       "line_boxes": record.get("line_boxes")})
            rows.append(row)
            print(record["sample_id"], method, "done", flush=True)
    write_json(target / "metrics.json", {"rows": rows, "provenance": {
        "manifest_digest": digest, "split": split, "config": asdict(config), "methods": methods,
        "ocr": recognizer.metadata if recognizer else None, "model": model.metadata if model else None,
        "source_hashes": {str(p): sha256(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
        "scope": "No test-set selection. Real unaligned PSNR/SSIM excluded. Line boxes require visual review."}})
    keys = sorted({key for row in rows for key in row})
    with (target / "metrics.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    from .report import generate_report
    generate_report(target)
    return target / "metrics.json"
