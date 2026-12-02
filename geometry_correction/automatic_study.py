"""Expected-count-free line proposals, frozen Geometry and matched page OCR."""

import argparse
import importlib.metadata
import json
from pathlib import Path
import shutil
import sys

import numpy as np

from framework.io import read_image, write_image, write_json
from framework.ocr import FixedTrOCR
from .automatic_lines import propose_guides
from .line_extraction import isolate_lines
from .line_matching import match_lines, matched_line_metrics, page_metrics
from .line_sampling import sample_body
from .line_study import crop_key, sha256
from .study import mapped_line_crops
from .transforms import map_points

GEOMETRIES = ("raw", "v1", "v2")
PROTOCOLS = ("manual_native", "automatic_native")


def build(study):
    study = Path(study).resolve()
    output = study / "evaluation"
    output.mkdir(parents=True, exist_ok=False)
    manifest = json.loads((study / "manifest.json").read_text())
    rows = manifest["records"]
    records = []
    for row in rows:
        for field, digest in (("input", "prepared_sha256"), ("source_input", "source_sha256")):
            if sha256(study / row[field]) != row[digest]:
                raise ValueError(f"Changed source pixels: {row['sample_id']} / {field}")
        native = read_image(study / row["source_input"])
        for geometry in GEOMETRIES:
            page_h = np.asarray(row["geometry"][geometry]["H_input_to_output"], dtype=float)
            saved = study / "geometry" / geometry / row["sample_id"] / "restored.png"
            image = read_image(saved)
            directory = output / "automatic" / geometry / row["sample_id"]
            directory.mkdir(parents=True)
            record = {"sample_id": row["sample_id"], "page_id": row["page_id"],
                      "capture_condition": row["capture_condition"], "geometry": geometry,
                      "geometry_status": row["geometry"][geometry]["status"],
                      "protocol": "automatic_native", "status": "ok", "reference": row["lines"],
                      "guides_page_xy": [], "guides_input_xy": [], "crop_paths": [], "crop_keys": [],
                      "unavailable_detection_indices": [], "expected_count_used": False,
                      "manual_guides_used_for_detection": False, "saved_page_sha256": sha256(saved)}
            try:
                # Only full saved page pixels enter the proposal function. References,
                # manual corners/line guides/count and OCR never enter its API.
                guides, diagnostics, overlay = propose_guides(image)
                guides = np.asarray(guides, dtype=float).reshape(-1, 4, 2)
                record["guides_page_xy"] = guides.tolist()
                record["detector_diagnostics"] = diagnostics
                write_json(directory / "proposals.json", diagnostics)
                overlay.save(directory / "proposals.png")
                count = len(guides)
                record["crop_paths"], record["crop_keys"] = [None] * count, [None] * count
                if not count:
                    record.update(status="no_lines", extraction_mode="no_detected_rows")
                else:
                    # Inverting the frozen page matrix restores sampling coordinates;
                    # it does not estimate or rectify any separate line transform.
                    input_guides = map_points(guides.reshape(-1, 2), np.linalg.inv(page_h)).reshape(-1, 4, 2)
                    record["guides_input_xy"] = input_guides.tolist()
                    body, local_guides, sampling, support = sample_body(
                        native, page_h, row["prepared_size"], input_guides, density_mode="native")
                    record["sampling"] = sampling
                    write_image(directory / "body.png", body)
                    write_image(directory / "source-support.png", support)
                    if count >= 2:
                        try:
                            crops, extraction, seams = isolate_lines(body, local_guides)
                            missing = extraction["missing_line_indices"]
                            write_json(directory / "isolation.json", extraction)
                            seams.save(directory / "seams.png")
                            record["extraction_mode"] = "frozen_v3_isolation"
                        except ValueError as exc:
                            # A distant false row must not erase every valid row.
                            # Keep all proposals and expose a uniform bbox fallback.
                            crops, missing = mapped_line_crops(body, local_guides, np.eye(3))
                            record.update(extraction_mode="isolation_failed_bbox_all_rows",
                                          isolation_failure=str(exc))
                    else:
                        crops, missing = mapped_line_crops(body, local_guides, np.eye(3))
                        record["extraction_mode"] = "single_detection_bbox_without_invented_neighbor"
                    if len(crops) != count:
                        raise ValueError("Extraction changed the detected row count")
                    record["unavailable_detection_indices"] = missing
                    for i, crop in enumerate(crops):
                        if crop is None or i in missing:
                            continue
                        path = directory / f"line-{i+1:02d}.png"
                        write_image(path, crop)
                        record["crop_paths"][i] = str(path.relative_to(study))
                        record["crop_keys"][i] = crop_key(crop)
            except (OSError, ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
                record.update(status="error", error=str(exc),
                              unavailable_detection_indices=list(range(len(record["guides_page_xy"]))),
                              crop_paths=[None] * len(record["guides_page_xy"]),
                              crop_keys=[None] * len(record["guides_page_xy"]))
            records.append(record)
            write_json(directory / "record.json", record)
            print(f"prepared {row['sample_id']} / {geometry}: {len(record['guides_page_xy'])} proposals / {record['status']}", flush=True)
        del native
    sources = [Path(__file__).parent / name for name in
               ("automatic_lines.py", "automatic_study.py", "line_matching.py", "line_extraction.py",
                "line_sampling.py", "line_study.py", "study.py", "transforms.py", "api.py", "detection.py", "regions.py")]
    sources += [Path(__file__).parent.parent / "framework" / name for name in ("ocr.py", "io.py", "contracts.py")]
    hashes = {}
    for path in sources:
        relative = path.relative_to(Path(__file__).parent.parent)
        target = output / "frozen-source" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        hashes[str(relative)] = sha256(path)
    write_json(output / "plan.json", {"records": records})
    write_json(output / "run.json", {"evaluation_role": "All3pages/11captures already seen; exploratory development, no new heldout claim",
               "manifest_sha256": sha256(study / "manifest.json"), "manual_control_sha256": sha256(study / "manual-control.json"),
               "source_sha256": hashes, "python": sys.version,
               "dependencies": {n: importlib.metadata.version(n) for n in ("numpy", "scipy", "scikit-image", "Pillow", "torch", "transformers", "jiwer")},
               "proposal_contract": "Full saved page image only; no expected count, reference text, manual guides/corners/ROI, or OCR selection",
               "geometry_contract": "Frozen raw identity/V1/V2 page H; no detector rerun; inverse map auto guides only for original-source one-pass sampling",
               "primary_ocr": "Join ALL reference rows and ALL predicted rows in reading order, one page per capture; extras/missing never discarded; manual control recomputed with same page metric",
               "diagnostic_matching": "Manual guides enter only post-freeze geometric agreement; line-wise score secondary with insertions for extra detections",
               "sampling": "Same V3 source-density one-pass body sampler and source-grid isolation; only automatically estimated count/guide input changes",
               "zero_or_single_row": "Zero proposals -> empty page with full reference denominator; one proposal -> its bbox, no fabricated second row",
               "isolation_failure": "If joint isolation rejects the automatically proposed set, use mapped bboxes for ALL detections; preserve extra rows and record the reason",
               "cache_policy": "Exact RGB shape+bytes, identical fixed local model files/recognizer source/settings; no reference text cache"})
    return output


def score_records(automatic, controls, rows):
    by_id = {r["sample_id"]: r for r in rows}
    result = []
    for record in controls + automatic:
        row = by_id[record["sample_id"]]
        matrix = row["geometry"][record["geometry"]]["H_input_to_output"]
        truth = map_points(np.asarray(row["line_polygons"]).reshape(-1, 2), matrix).reshape(-1, 4, 2)
        manual = record["protocol"] == "manual_native"
        proposed = truth if manual else record["guides_page_xy"]
        matching = match_lines(proposed, truth)
        predictions = record["prediction"]
        if len(predictions) != len(proposed):
            raise ValueError("Prediction slots must preserve all detected rows")
        scored = {**record, **page_metrics(row["lines"], predictions),
                  "guide_agreement": matching,
                  "matched_line_ocr": matched_line_metrics(row["lines"], predictions, matching),
                  "reference_line_count": len(row["lines"]), "detected_line_count": len(proposed),
                  "usable_crop_count": sum(p is not None for p in record["crop_paths"])}
        result.append(scored)
    return result


def summaries(records):
    output = []
    for subset in ("all11", "five_tilts"):
        for protocol in PROTOCOLS:
            for geometry in GEOMETRIES:
                group = [r for r in records if r["protocol"] == protocol and r["geometry"] == geometry
                         and (subset == "all11" or r["capture_condition"] in {"tilt_medium", "tilt_strong"})]
                counts = {k: sum(r[k] for r in group) for k in ("char_errors", "char_count", "word_errors", "word_count")}
                output.append({"subset": subset, "protocol": protocol, "geometry": geometry, "captures": len(group),
                               **counts, "cer": counts["char_errors"] / counts["char_count"],
                               "wer": counts["word_errors"] / counts["word_count"],
                               "reference_lines": sum(r["reference_line_count"] for r in group),
                               "detected_lines": sum(r["detected_line_count"] for r in group),
                               "usable_crops": sum(r["usable_crop_count"] for r in group),
                               "exact_count_captures": sum(r["detected_line_count"] == r["reference_line_count"] for r in group),
                               "absolute_count_error": sum(abs(r["detected_line_count"] - r["reference_line_count"]) for r in group),
                               "failed_captures": sum(r["status"] in {"error", "no_lines"} for r in group)})
    return output


def recognize(study, model_path):
    study, model_path = Path(study).resolve(), Path(model_path).resolve()
    output = study / "evaluation"
    run = json.loads((output / "run.json").read_text())
    source_root = Path(__file__).parent.parent
    for name, digest in run["source_sha256"].items():
        if sha256(source_root / name) != digest:
            raise ValueError(f"Numerical source changed after crop/policy freeze: {name}")
    records = json.loads((output / "plan.json").read_text())["records"]
    controls = json.loads((study / "manual-control.json").read_text())["records"]
    if sha256(study / "manual-control.json") != run["manual_control_sha256"] or sha256(study / "manifest.json") != run["manifest_sha256"]:
        raise ValueError("References/controls changed after freeze")
    for record in records + controls:
        for relative, key in zip(record["crop_paths"], record["crop_keys"]):
            if relative is not None and crop_key(read_image(study / relative)) != key:
                raise ValueError("OCR input pixels changed after the crop freeze")
    ocr = FixedTrOCR(str(model_path))
    model_hashes = {str(p.relative_to(model_path)): sha256(p) for p in sorted(model_path.rglob("*")) if p.is_file()}
    previous = json.loads((study / "manual-run.json").read_text())
    if (model_hashes != previous["model_files_sha256"] or ocr.metadata != previous["ocr"]
            or run["source_sha256"]["framework/ocr.py"] != previous["source_sha256"]["framework/ocr.py"]):
        raise ValueError("Manual/automatic comparison requires identical OCR weights, code and settings")
    if run.get("model_files_sha256", model_hashes) != model_hashes:
        raise ValueError("Resume model files changed")
    run.update(ocr=ocr.metadata, model_files_sha256=model_hashes)
    cache_path = output / "ocr-cache.json"
    cache = json.loads((cache_path if cache_path.exists() else study / "manual-ocr-cache.json").read_text())
    for record in controls:
        for key, prediction in zip(record["crop_keys"], record["prediction"]):
            if key is not None and cache.get(key) != prediction:
                raise ValueError("Archived manual prediction/cache replay differs")
    requested = {}
    for record in records:
        for key, relative in zip(record["crop_keys"], record["crop_paths"]):
            if key is not None and key not in cache:
                requested.setdefault(key, relative)
    run["reused_cache_sha256"] = sha256(study / "manual-ocr-cache.json")
    write_json(output / "run.json", run)
    pending = list(requested.items())
    for start in range(0, len(pending), ocr.batch_size):
        batch = pending[start:start + ocr.batch_size]
        predictions = ocr.predict([read_image(study / relative) for _, relative in batch])
        if len(predictions) != len(batch):
            raise RuntimeError("OCR changed the detected row count")
        cache.update({key: prediction for (key, _), prediction in zip(batch, predictions)})
        write_json(cache_path, cache)
        print(f"recognized {min(start + len(batch), len(pending))}/{len(pending)} unique automatic crops", flush=True)
    for record in records:
        record["prediction"] = [cache[key] if key is not None else "" for key in record["crop_keys"]]
    rows = json.loads((study / "manifest.json").read_text())["records"]
    scored = score_records(records, controls, rows)
    write_json(output / "results.json", {"records": scored, "summary": summaries(scored),
                                         "unique_new_crops_this_invocation": len(pending), "unique_cache_crops": len(cache)})
    return scored


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--model", type=Path, default=Path("weights/trocr"))
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if not args.resume:
        build(args.study)
    if not args.prepare_only:
        import torch
        torch.set_num_threads(4)
        recognize(args.study, args.model)


if __name__ == "__main__":
    main()
