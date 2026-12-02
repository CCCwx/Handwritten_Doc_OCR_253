"""Matched line-processing ablation with frozen page transforms and local OCR.

This study uses manual guide count/order on already-seen captures. It does not
rerun a detector or estimate a separate transform for any text line.
"""

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shutil
import sys

import numpy as np

from framework.io import read_image, write_image, write_json
from framework.ocr import FixedTrOCR, recognition_metrics
from .line_extraction import isolate_lines
from .line_sampling import sample_body
from .study import mapped_line_crops
from .transforms import map_points

GEOMETRIES = ("raw", "v1", "v2")
PROTOCOLS = ("prepared_bbox", "prepared_isolated", "native_bbox", "native_isolated")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def crop_key(image):
    """Key the exact RGB bytes consumed by the unchanged OCR processor."""
    values = np.rint(np.clip(image, 0, 1) * 255).astype(np.uint8)
    if values.ndim == 2:
        values = np.repeat(values[..., None], 3, axis=2)
    return hashlib.sha256(str(values.shape).encode() + values.tobytes()).hexdigest()


def score_record(record, predictions):
    """Missing crops remain empty predictions with the complete denominator."""
    expected = len(record["reference"])
    if len(predictions) != expected:
        raise ValueError("Predictions must preserve every reference line slot")
    if any(predictions[i] for i in record["missing_line_indices"]):
        raise ValueError("Missing line predictions must be empty")
    return {**record, "prediction": predictions,
            **recognition_metrics(record["reference"], predictions)}


def summarize(records):
    output = []
    for subset in ("all11", "five_tilts"):
        selected = [r for r in records if subset == "all11" or r["capture_condition"] in {"tilt_medium", "tilt_strong"}]
        for protocol in PROTOCOLS:
            for geometry in GEOMETRIES:
                group = [r for r in selected if r["protocol"] == protocol and r["geometry"] == geometry]
                if not group:
                    continue
                errors = {k: sum(r[k] for r in group) for k in ("char_errors", "char_count", "word_errors", "word_count")}
                output.append({"subset": subset, "protocol": protocol, "geometry": geometry,
                               "captures": len(group), "annotated_lines": sum(len(r["reference"]) for r in group),
                               "available_lines": sum(len(r["reference"]) - len(r["missing_line_indices"]) for r in group),
                               "extraction_errors": sum(r["status"] == "error" for r in group),
                               **errors, "cer": errors["char_errors"] / errors["char_count"],
                               "wer": errors["word_errors"] / errors["word_count"]})
    return output


def build(manifest, output):
    manifest = Path(manifest).resolve()
    root = manifest.parent
    value = json.loads(manifest.read_text())
    rows = value["records"]
    legacy_freeze = root / "previous-model-freeze.json"
    if not legacy_freeze.is_file():
        raise ValueError("Frozen legacy model/source checksums are required for archived OCR replay")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(legacy_freeze, output / "legacy-model-freeze.json")
    cache = {}
    records = []
    for row in rows:
        if row.get("transcript_verified") is not True or len(row["lines"]) != len(row["line_polygons"]):
            raise ValueError("Verified references and matching manual guides are required")
        for field, digest in (("input", "prepared_sha256"), ("source_input", "source_sha256")):
            if sha256(root / row[field]) != row[digest]:
                raise ValueError(f"Input changed: {row['sample_id']} / {field}")
        native = None
        for geometry in GEOMETRIES:
            info = row["geometry"][geometry]
            matrix = np.asarray(info["H_input_to_output"], dtype=float)
            saved = root / "geometry" / geometry / row["sample_id"]
            prepared = read_image(saved / "restored.png")
            old = json.loads((saved / "legacy-ocr.json").read_text())
            if old["reference"] != row["lines"]:
                raise ValueError("Legacy references differ from the frozen manifest")
            mapped = map_points(np.asarray(row["line_polygons"]).reshape(-1, 2), matrix).reshape(-1, 4, 2)
            legacy_crops, legacy_missing = mapped_line_crops(prepared, row["line_polygons"], matrix)
            for i, crop in enumerate(legacy_crops):
                if crop is not None:
                    key = crop_key(crop)
                    prediction = old["prediction"][i]
                    if key in cache and cache[key] != prediction:
                        raise ValueError("Conflicting legacy predictions for identical OCR pixels")
                    cache[key] = prediction
            native_body = None
            for protocol in PROTOCOLS:
                directory = output / protocol / geometry / row["sample_id"]
                directory.mkdir(parents=True)
                record = {"sample_id": row["sample_id"], "page_id": row["page_id"],
                          "capture_condition": row["capture_condition"], "geometry": geometry,
                          "geometry_status": info["status"], "protocol": protocol,
                          "reference": row["lines"], "status": "ok", "missing_line_indices": [],
                          "crop_paths": [None] * len(row["lines"]), "crop_keys": [None] * len(row["lines"]),
                          "manual_guide_count_and_order": True}
                try:
                    if protocol.startswith("native"):
                        if native is None:
                            native = read_image(root / row["source_input"])
                        if native_body is None:
                            native_body = sample_body(native, matrix, row["prepared_size"], row["line_polygons"], density_mode="native")
                        image, guides, sampling, valid = native_body
                        record["sampling"] = sampling
                        if protocol == "native_bbox":
                            write_image(directory / "body.png", image)
                            write_image(directory / "source_support.png", valid.astype(np.float32))
                    else:
                        image, guides = prepared, mapped
                    if protocol.endswith("isolated"):
                        crops, diagnostics, overlay = isolate_lines(image, guides)
                        missing = diagnostics["missing_line_indices"]
                        write_json(directory / "isolation.json", diagnostics)
                        overlay.save(directory / "seams.png")
                    elif protocol == "prepared_bbox":
                        crops, missing = legacy_crops, legacy_missing
                        record["prediction_source"] = "frozen_legacy_exact_crop_pixels"
                    else:
                        crops, missing = mapped_line_crops(image, guides, np.eye(3))
                    if len(crops) != len(row["lines"]):
                        raise ValueError("Line extraction changed the annotated line count")
                    record["missing_line_indices"] = missing
                    for i, crop in enumerate(crops):
                        if crop is None or i in missing:
                            continue
                        path = directory / f"line-{i+1:02d}.png"
                        write_image(path, crop)
                        record["crop_paths"][i] = str(path.relative_to(output))
                        record["crop_keys"][i] = crop_key(crop)
                    if protocol == "prepared_bbox":
                        record["legacy_prediction"] = old["prediction"]
                except (ValueError, RuntimeError, OSError, np.linalg.LinAlgError) as exc:
                    record.update(status="error", error=str(exc), missing_line_indices=list(range(len(row["lines"]))),
                                  crop_paths=[None] * len(row["lines"]), crop_keys=[None] * len(row["lines"]))
                records.append(record)
                write_json(directory / "record.json", record)
            print(f"prepared {row['sample_id']} / {geometry}", flush=True)
        del native
    source = Path(__file__).parent
    files = list(source.glob("*.py")) + [source.parent / "framework" / f for f in ("ocr.py", "io.py")]
    frozen = output / "frozen-source"
    frozen.mkdir()
    hashes = {}
    for path in sorted(files):
        relative = path.relative_to(source.parent)
        target = frozen / relative
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(path, target)
        hashes[str(relative)] = sha256(path)
    write_json(output / "run.json", {"manifest_sha256": sha256(manifest), "manifest": str(manifest),
               "evaluation_role": "All captures previously seen; exploratory manual-guide diagnostic, no fresh held-out test",
               "geometry": "Frozen raw identity / V1 / V2 page H; no detector rerun and no per-line homography",
               "protocols": {"prepared_bbox": "Historical 1280-long-side page pixels and axis-aligned mapped guide boxes; archived OCR reused only for exact RGB crop bytes",
                             "prepared_isolated": "Same saved prepared page pixels; image-derived row ridges/seams and whole small components; no rotation/resampling",
                             "native_bbox": "One original-source to body-tile bicubic sampling; uniform source-density grid (sampling plus resolution change); mapped guide boxes",
                             "native_isolated": "Same native body grid; same image-only isolation policy as prepared_isolated"},
               "reference_policy": "Fixed original physical lines; no reference-assisted pixels/ridges; missing lines retain full denominator; CER may exceed 1",
               "ocr_cache_policy": "Exact RGB shape+byte SHA256; fixed local model; cache never keyed by reference text",
               "source_sha256": hashes, "python": sys.version,
               "dependencies": {name: importlib.metadata.version(name) for name in ("numpy", "scipy", "scikit-image", "Pillow", "torch", "transformers", "jiwer")}})
    write_json(output / "plan.json", {"records": records})
    write_json(output / "ocr-cache.json", cache)
    return output


def recognize(output, model_path, reuse_cache=None):
    output = Path(output).resolve()
    plan = json.loads((output / "plan.json").read_text())
    cache = json.loads((output / "ocr-cache.json").read_text())
    for record in plan["records"]:
        for key, relative in zip(record["crop_keys"], record["crop_paths"]):
            if key is not None and crop_key(read_image(output / relative)) != key:
                raise ValueError("Saved crop pixels changed after the extraction freeze")
    ocr = FixedTrOCR(str(model_path))
    run = json.loads((output / "run.json").read_text())
    previous_ocr = run.get("ocr")
    if previous_ocr is not None and previous_ocr != ocr.metadata:
        raise ValueError("Resume requires the identical OCR configuration")
    if sha256(Path(__file__).parent.parent / "framework" / "ocr.py") != run["source_sha256"]["framework/ocr.py"]:
        raise ValueError("OCR source changed after the extraction freeze")
    model_hashes = {str(p.relative_to(model_path)): sha256(p) for p in sorted(Path(model_path).rglob("*")) if p.is_file()}
    if run.get("model_files_sha256", model_hashes) != model_hashes:
        raise ValueError("Local OCR files changed after the run freeze")
    legacy = json.loads((output / "legacy-model-freeze.json").read_text())
    if legacy["source_sha256"]["framework/ocr.py"] != run["source_sha256"]["framework/ocr.py"]:
        raise ValueError("Legacy OCR cache requires the unchanged recognizer source")
    for item in legacy["ocr"]["files"]:
        if model_hashes.get(item["file"]) != item["sha256"]:
            raise ValueError("Legacy OCR cache requires the identical fixed model files")
    run["ocr"] = ocr.metadata
    run["model_files_sha256"] = model_hashes
    if reuse_cache is not None:
        reuse_cache = Path(reuse_cache).resolve()
        previous = json.loads((reuse_cache / "run.json").read_text())
        if (previous["model_files_sha256"] != model_hashes or previous["ocr"] != ocr.metadata
                or previous["source_sha256"]["framework/ocr.py"] != run["source_sha256"]["framework/ocr.py"]):
            raise ValueError("Reused predictions require identical OCR files, code and settings")
        reused = json.loads((reuse_cache / "ocr-cache.json").read_text())
        requested = {key for r in plan["records"] for key in r["crop_keys"] if key is not None}
        count = 0
        for key in requested & reused.keys():
            if not isinstance(reused[key], str) or (key in cache and cache[key] != reused[key]):
                raise ValueError("Reused OCR cache has invalid or conflicting predictions")
            if key not in cache:
                count += 1
                cache[key] = reused[key]
        run["reused_exact_pixels"] = {"directory": str(reuse_cache), "new_cache_hits": count,
                                       "run_sha256": sha256(reuse_cache / "run.json"),
                                       "cache_sha256": sha256(reuse_cache / "ocr-cache.json")}
    write_json(output / "run.json", run)
    write_json(output / "ocr-cache.json", cache)
    pending = {}
    for record in plan["records"]:
        for key, relative in zip(record["crop_keys"], record["crop_paths"]):
            if key is not None and key not in cache:
                pending.setdefault(key, relative)
    items = list(pending.items())
    for start in range(0, len(items), ocr.batch_size):
        batch = items[start:start + ocr.batch_size]
        images = [read_image(output / relative) for _, relative in batch]
        if any(crop_key(image) != key for image, (key, _) in zip(images, batch)):
            raise ValueError("Saved crop pixels changed after the extraction freeze")
        predictions = ocr.predict(images)
        if len(predictions) != len(batch):
            raise RuntimeError("OCR returned the wrong number of lines")
        for (key, _), prediction in zip(batch, predictions):
            cache[key] = prediction
        write_json(output / "ocr-cache.json", cache)
        print(f"recognized {min(start + len(batch), len(items))}/{len(items)} unique new crops", flush=True)
    results = []
    for record in plan["records"]:
        predictions = [cache[key] if key is not None else "" for key in record["crop_keys"]]
        if record.get("legacy_prediction") is not None and predictions != record["legacy_prediction"]:
            raise ValueError("Historical bbox predictions did not replay exactly")
        scored = score_record(record, predictions)
        results.append(scored)
        directory = output / record["protocol"] / record["geometry"] / record["sample_id"]
        write_json(directory / "ocr.json", {"reference": scored["reference"], "prediction": predictions})
    write_json(output / "results.json", {"records": results, "summary": summarize(results),
               "unique_new_ocr_crops_this_invocation": len(items), "unique_cached_crops_total": len(cache)})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--model", type=Path, default=Path("weights/trocr"))
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--reuse-cache", type=Path, help="Reuse only exact RGB pixels from a completed run with identical OCR")
    args = parser.parse_args()
    if not args.resume:
        if args.manifest is None:
            parser.error("--manifest is required unless resuming a frozen extraction")
        build(args.manifest, args.output)
    import torch
    torch.set_num_threads(4)
    recognize(args.output, args.model.resolve(), args.reuse_cache)


if __name__ == "__main__":
    main()
