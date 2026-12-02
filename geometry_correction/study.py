"""Reproducible geometry checks and manifest evaluation; no model downloads."""

from dataclasses import asdict, replace
import base64
import csv
import hashlib
import html
import importlib.metadata
import json
from pathlib import Path
import re
import sys

import numpy as np
from PIL import Image, ImageDraw
from skimage.transform import ProjectiveTransform, resize

from framework.io import read_image, write_image, write_json
from framework.metrics import image_metrics
from .api import GeometryConfig, GeometryModule
from .transforms import image_corners, map_points, order_corners, warp_image


METHODS = ("none", "contour", "confidence_guided", "no_fallback")


def load_manifest(path):
    path = Path(path).resolve()
    text = path.read_text(encoding="utf-8-sig")
    value = [json.loads(line) for line in text.splitlines() if line.strip()] if path.suffix == ".jsonl" else json.loads(text)
    rows = value.get("records") if isinstance(value, dict) else value
    if not isinstance(rows, list) or not rows:
        raise ValueError("Manifest must contain a nonempty records list")
    ids, splits = set(), {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Each manifest record must be an object")
        for field in ("sample_id", "page_id", "split", "input"):
            if not isinstance(row.get(field), str) or not row[field]:
                raise ValueError(f"Manifest record requires nonempty {field}")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", row["sample_id"]):
            raise ValueError("sample_id must be a safe ASCII filename")
        if row["sample_id"] in ids:
            raise ValueError("Duplicate sample_id")
        ids.add(row["sample_id"])
        if row["split"] not in {"tuning", "test"}:
            raise ValueError("split must be tuning or test")
        if splits.setdefault(row["page_id"], row["split"]) != row["split"]:
            raise ValueError("All variants of a page must remain in the same split")
        if "corners" in row:
            order_corners(row["corners"])
        for field in ("input", "reference"):
            if field in row:
                row[field] = str((path.parent / row[field]).resolve())
    return rows


def mapped_line_crops(image, polygons, matrix):
    crops, missing = [], []
    for index, polygon in enumerate(polygons):
        points = np.asarray(polygon, dtype=float)
        if points.shape != (4, 2) or not np.isfinite(points).all():
            raise ValueError("Each line polygon must contain four finite (x,y) points")
        try:
            mapped = map_points(points, matrix)
        except ValueError:
            crops.append(None)
            missing.append(index)
            continue
        x0, y0 = np.floor(mapped.min(axis=0)).astype(int)
        x1, y1 = np.ceil(mapped.max(axis=0)).astype(int) + 1
        if x0 < 0 or y0 < 0 or x1 > image.shape[1] or y1 > image.shape[0] or x1 - x0 < 3 or y1 - y0 < 3:
            crops.append(None)
            missing.append(index)
        else:
            crops.append(image[y0:y1, x0:x1])
    return crops, missing


def _method_config(base, method):
    if method not in METHODS:
        raise ValueError(f"Unknown benchmark method: {method}")
    return replace(base, method="confidence_guided" if method == "no_fallback" else method,
                   fallback=False if method in {"contour", "no_fallback"} else base.fallback)


def benchmark(manifest, output, config=None, methods=METHODS, split="tuning", ocr_path=None):
    rows = load_manifest(manifest)
    selected = [row for row in rows if row["split"] == split]
    if not selected:
        raise ValueError(f"No records for split={split}")
    config = config or GeometryConfig()
    if not methods or len(set(methods)) != len(methods):
        raise ValueError("Methods must be nonempty and unique")
    modules = {name: GeometryModule(_method_config(config, name)) for name in methods}
    ocr = None
    if ocr_path is not None:
        if not Path(ocr_path).is_dir():
            raise FileNotFoundError("Local TrOCR directory is missing; no download will be attempted")
        for row in selected:
            if row.get("transcript_verified") is not True or not row.get("lines") or len(row["lines"]) != len(row.get("line_polygons", [])):
                raise ValueError("OCR requires verified lines and corresponding input-coordinate line_polygons")
            if any(not isinstance(line, str) or not line.strip() for line in row["lines"]):
                raise ValueError("OCR reference lines must be nonempty strings")
        from framework.ocr import FixedTrOCR
        ocr = FixedTrOCR(ocr_path)
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    manifest_path = Path(manifest)
    write_json(output / "run.json", {"config": asdict(config), "methods": list(methods), "split": split,
               "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
               "python": sys.version, "numpy": np.__version__, "ocr": ocr.metadata if ocr else None,
               "dependencies": {name: importlib.metadata.version(name) for name in ("numpy", "scipy", "scikit-image", "Pillow")},
               "source_sha256": {source.name: hashlib.sha256(source.read_bytes()).hexdigest()
                                 for source in sorted(Path(__file__).parent.glob("*.py"))},
               "protocol": "Fixed configs; original-input line polygons; axis-aligned crops without per-line rectification; no truth-assisted realignment",
               "independent_pages": sorted({r["page_id"] for r in selected})})
    results = []
    for row in selected:
        for name, module in modules.items():
            directory = output / row["sample_id"] / name
            directory.mkdir(parents=True)
            record = {"sample_id": row["sample_id"], "page_id": row["page_id"], "method": name,
                      "kind": row.get("kind", "real"), "status": "error", "elapsed_ms": None,
                      "corner_error_diagonal": None, "psnr_db": None, "ssim": None,
                      "cer": None, "wer": None}
            annotated = len(row.get("line_polygons", []))
            if annotated:
                record.update(annotated_line_count=annotated, retained_line_count=0,
                              missing_line_indices=list(range(annotated)))
            predictions = [""] * len(row.get("lines", []))
            try:
                image = read_image(row["input"])
                result, artifacts = module.run_with_artifacts(image)
                record.update(status=result.diagnostics["status"], elapsed_ms=result.elapsed_ms,
                              reason=result.diagnostics.get("reason"), source=result.diagnostics.get("source"))
                write_image(directory / "restored.png", result.image)
                for artifact, values in artifacts.items():
                    write_image(directory / f"{artifact}.png", values)
                write_json(directory / "diagnostics.json", result.diagnostics)
                if row.get("corners") is not None and record["status"] == "rectified":
                    truth = order_corners(row["corners"])
                    detected = np.asarray(result.diagnostics["corners_input_xy"])
                    record["corner_error_diagonal"] = float(np.linalg.norm(detected - truth, axis=1).mean() / np.hypot(*image.shape[:2]))
                # Raw perspective images and real photos are deliberately not resized into fake pairs.
                if row.get("kind") == "synthetic" and "reference" in row:
                    reference = read_image(row["reference"])
                    if record["status"] == "rectified" and reference.shape == result.image.shape and config.aspect_ratio is not None:
                        mask = artifacts["valid_mask"]
                        if np.all(mask == 1):
                            record.update(image_metrics(reference, result.image))
                        else:
                            record["pixel_metrics_note"] = "Incomplete source support; full-page pixel metrics withheld"
                    else:
                        record["pixel_metrics_note"] = "Requires rectification and matching known-ratio canonical canvas"
                # Crop availability also exposes unsafe rectification without an OCR model.
                if annotated:
                    crops, missing = mapped_line_crops(result.image, row["line_polygons"], result.diagnostics["H_input_to_output"])
                    record.update(retained_line_count=annotated - len(missing), missing_line_indices=missing)
                if ocr is not None:
                    present = [i for i, crop in enumerate(crops) if crop is not None]
                    if present:
                        recognized = ocr.predict([crops[i] for i in present])
                        if len(recognized) != len(present):
                            raise RuntimeError("OCR returned a different line count")
                        for i, prediction in zip(present, recognized):
                            predictions[i] = prediction
            except (OSError, ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
                record.update(status="error", error=str(exc))
                predictions = [""] * len(predictions)
            if ocr is not None:
                from framework.ocr import recognition_metrics
                record.update(recognition_metrics(row["lines"], predictions))
                write_json(directory / "ocr.json", {"reference": row["lines"], "prediction": predictions,
                           "protocol": "Unusable/failed lines retain their reference and receive an empty prediction"})
            results.append(record)
    summary = []
    for name in methods:
        group = [r for r in results if r["method"] == name]
        measured = [r for r in group if r["corner_error_diagonal"] is not None]
        item = {"method": name, "inputs": len(group), "rectified": sum(r["status"] == "rectified" for r in group),
                "skipped": sum(r["status"] == "skipped" for r in group), "errors": sum(r["status"] == "error" for r in group),
                "mean_corner_error_successes_only": float(np.mean([r["corner_error_diagonal"] for r in measured])) if measured else None,
                "corner_error_sample_count": len(measured)}
        annotated = sum(r.get("annotated_line_count", 0) for r in group)
        if annotated:
            retained = sum(r.get("retained_line_count", 0) for r in group)
            item.update(annotated_line_count=annotated, retained_line_count=retained,
                        line_crop_availability=retained / annotated)
        if ocr is not None:
            for unit in ("char", "word"):
                item[unit + "_errors"] = sum(r[unit + "_errors"] for r in group)
                item[unit + "_count"] = sum(r[unit + "_count"] for r in group)
            item["cer"] = item["char_errors"] / item["char_count"]
            item["wer"] = item["word_errors"] / item["word_count"]
        summary.append(item)
    write_json(output / "results.json", {"records": results, "summary": summary})
    columns = list(dict.fromkeys(key for row in results for key in row))
    with (output / "results.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(results)
    write_report(output, results, summary)
    return output


def write_report(output, results, summary):
    def embed(path):
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        return f'<img src="data:image/png;base64,{encoded}">'
    body = ["<h1>Geometry verification</h1><p>Numerical fixtures are not handwriting validation. "
            "Rectification counts are not detection accuracy: inspect corner errors, skips and failures. "
            "No OCR numbers are claimed unless local OCR was explicitly enabled. "
            "Thresholds are uncalibrated defaults; real page identity, curl and corner occlusion remain unvalidated. "
            "Individual fixtures were used for implementation development, not independent held-out testing.</p>",
            "<h2>Summary</h2><pre>" + html.escape(json.dumps(summary, indent=2)) + "</pre>"]
    for row in results:
        directory = output / row["sample_id"] / row["method"]
        body.append(f'<section><h2>{html.escape(row["sample_id"])} / {html.escape(row["method"])}</h2>')
        body.append("<pre>" + html.escape(json.dumps(row, indent=2)) + "</pre><div>")
        for name in ("overlay.png", "restored.png"):
            if (directory / name).exists():
                body.append(embed(directory / name))
        body.append("</div></section>")
    (output / "REPORT.html").write_text('<!doctype html><meta charset="utf-8"><title>Geometry verification</title>'
        '<style>body{font:16px system-ui;max-width:1100px;margin:32px auto;padding:16px;color:#17202a}'
        'pre{white-space:pre-wrap;background:#f3f5f7;padding:16px}section{border-top:1px solid #ccd;margin-top:32px}'
        'section div{display:flex;gap:16px;align-items:flex-start}img{max-width:47%;max-height:420px;object-fit:contain}</style>'
        + "".join(body), encoding="utf-8")


def artificial_page():
    image = Image.new("RGB", (220, 300), (242, 238, 230))
    draw = ImageDraw.Draw(image)
    for y in range(35, 270, 30):
        for x in range(25, 190, 18):
            draw.line([(x, y), (x, y + 12), (x + 9, y + 12)], fill=(25, 25, 25), width=3)
    return np.asarray(image, dtype=np.float32) / 255


def project_page(page, corners, shape):
    matrix = ProjectiveTransform()
    if not matrix.estimate(image_corners(page.shape), corners):
        raise ValueError("Synthetic homography estimation failed")
    return warp_image(page, matrix.params, shape, fill=.18), matrix.params


def smoke(output):
    root = Path(output).resolve()
    root.mkdir(parents=True, exist_ok=False)
    page = artificial_page()
    write_image(root / "reference.png", page)
    conditions = {
        "front": [[90, 40], [310, 40], [310, 340], [90, 340]],
        "tilt_left": [[90, 35], [360, 75], [400, 355], [50, 330]],
        "tilt_right": [[90, 75], [360, 35], [400, 330], [50, 355]],
        "strong": [[180, 40], [305, 85], [405, 355], [40, 330]],
        "broken_border": [[90, 35], [360, 75], [400, 355], [50, 330]],
        "clipped_corner": [[-40, 35], [360, 75], [400, 355], [50, 330]],
    }
    records = []
    for name, points in conditions.items():
        corners = np.asarray(points, dtype=float)
        image, matrix = project_page(page, corners, (400, 460))
        if name == "broken_border":
            midpoint = (corners[0] + corners[1]) / 2
            x, y = np.rint(midpoint).astype(int)
            image[:y + 12, x - 12:x + 12] = page[0, 0]
        write_image(root / f"{name}.png", image)
        records.append({"sample_id": name, "page_id": "artificial-marks-01", "split": "tuning",
                        "input": f"{name}.png", "reference": "reference.png",
                        "kind": "synthetic_boundary_gap" if name == "broken_border" else "synthetic",
                        "corners": corners.tolist(), "H_reference_to_input": matrix.tolist(),
                        "condition": name})
    for name, level in (("blank_white", 1.), ("blank_dark", .18)):
        write_image(root / f"{name}.png", np.full((400, 460, 3), level, np.float32))
        records.append({"sample_id": name, "page_id": name, "split": "tuning", "input": f"{name}.png", "kind": "negative_control"})
    write_json(root / "manifest.json", {"records": records,
               "notice": "Artificial repeated marks, one source page. No real handwriting, OCR, statistical generalization or physical tilt calibration."})
    return benchmark(root / "manifest.json", root / "evaluation",
                     GeometryConfig(aspect_ratio=220 / 300, output_long_side=300))


def synthesize(manifest, output, long_side=600):
    rows = load_manifest(manifest)
    if not 64 <= long_side <= 1600:
        raise ValueError("Synthetic reference long side must be in [64, 1600]")
    root = Path(output).resolve()
    root.mkdir(parents=True, exist_ok=False)
    records = []
    # These are image-plane quadrilaterals, not calibrated camera tilt angles.
    conditions = {"mild": [[.21,.10],[.75,.15],[.80,.88],[.17,.85]],
                  "moderate": [[.29,.08],[.72,.20],[.88,.88],[.12,.82]],
                  "strong": [[.43,.08],[.68,.20],[.90,.90],[.10,.82]]}
    for row in rows:
        page = read_image(row["input"])
        original_shape = page.shape
        factor = long_side / max(page.shape[:2])
        shape = tuple(max(3, round(d * factor)) for d in page.shape[:2])
        page = resize(page, shape, preserve_range=True, anti_aliasing=True).astype(np.float32)
        reference = f"{row['sample_id']}-reference.png"
        write_image(root / reference, page)
        side = round(long_side * 1.5)
        for name, normalized in conditions.items():
            corners = np.asarray(normalized) * (side - 1)
            image, matrix = project_page(page, corners, (side, side))
            sample_id = f"{row['sample_id']}-{name}"
            write_image(root / f"{sample_id}.png", image)
            generated = {"sample_id": sample_id, "page_id": row["page_id"], "split": row["split"],
                         "input": f"{sample_id}.png", "reference": reference, "kind": "synthetic",
                         "corners": corners.tolist(), "H_reference_to_input": matrix.tolist(), "condition": name}
            if row.get("line_polygons") is not None:
                fx, fy = page.shape[1] / original_shape[1], page.shape[0] / original_shape[0]
                # resize uses pixel-cell extents: preserve its half-pixel center convention.
                scale = np.array([[fx, 0, (fx - 1) / 2], [0, fy, (fy - 1) / 2], [0, 0, 1]])
                generated.update(lines=row.get("lines"), transcript_verified=row.get("transcript_verified", False),
                    line_polygons=[map_points(p, matrix @ scale).tolist() for p in row["line_polygons"]])
            records.append(generated)
    write_json(root / "manifest.json", {"records": records, "protocol": "Deterministic image-plane severity; single geometry degradation; no added blur/shadow/noise"})
    return root / "manifest.json"
