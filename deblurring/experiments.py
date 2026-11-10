"""Manifest-based synthetic data and paired image metrics. No OCR claims here."""

import csv
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np
from skimage.metrics import structural_similarity

from framework.io import read_image, write_image, write_json
from .api import DeblurConfig, DeblurModule
from .estimation import estimate_gaussian_blur
from .psf import blur_image, gaussian_psf, motion_psf


def read_manifest(path: str | Path) -> list[dict]:
    source = Path(path).resolve()
    records = []
    pages = {}
    ids = set()
    for line_number, line in enumerate(source.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        for key in ("page_id", "split", "clean"):
            if not isinstance(row.get(key), str) or not row[key]:
                raise ValueError(f"{source.name}:{line_number}: missing/non-string {key}")
        if row["split"] not in {"tuning", "test"}:
            raise ValueError("split must be tuning or test")
        previous = pages.setdefault(row["page_id"], row["split"])
        if previous != row["split"]:
            raise ValueError(f"Page leakage across splits: {row['page_id']}")
        sample_id = row.get("sample_id", row["page_id"])
        if not isinstance(sample_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", sample_id):
            raise ValueError("sample_id (or page_id) must be a safe filename using ASCII letters, digits, _, . or -")
        if sample_id in ids:
            raise ValueError(f"Duplicate sample ID: {sample_id}")
        ids.add(sample_id)
        row["sample_id"] = sample_id
        for key in ("clean", "input", "transcript"):
            if key in row:
                row[key] = str((source.parent / row[key]).resolve())
        records.append(row)
    if not records:
        raise ValueError("Empty manifest")
    return records


def kernel_from_spec(spec: dict) -> np.ndarray:
    if spec["kind"] == "gaussian":
        return gaussian_psf(float(spec["sigma"]))
    if spec["kind"] == "motion":
        return motion_psf(float(spec["length"]), float(spec["angle"]))
    raise ValueError(f"Unsupported PSF kind: {spec['kind']}")


def synthesize(manifest: str, output: str, *, sigmas: list[float], motion_lengths: list[float],
               motion_angles: list[float], noise_std: float, seed: int) -> Path:
    if not np.isfinite(noise_std) or noise_std < 0:
        raise ValueError("noise_std must be finite and nonnegative")
    records = read_manifest(manifest)
    target = Path(output).resolve()
    result_manifest = target / "manifest.jsonl"
    if target.exists() and any(target.iterdir()):
        raise FileExistsError(f"Use an empty output directory; existing dataset files are preserved: {target}")
    specs = [{"kind": "gaussian", "sigma": sigma} for sigma in sigmas]
    specs += [{"kind": "motion", "length": length, "angle": angle}
              for length in motion_lengths for angle in motion_angles]
    if not specs:
        raise ValueError("At least one blur specification is required")
    # Validate before producing files.
    for spec in specs:
        kernel_from_spec(spec)
    generated = []
    for record in records:
        clean = read_image(record["clean"], grayscale=True)
        for index, spec in enumerate(specs):
            sample_id = f"{record['sample_id']}-{index:02d}-{spec['kind']}"
            # Independent per-page/condition seeds make generation stable to manifest reordering.
            digest = hashlib.sha256(f"{seed}:{sample_id}".encode()).digest()
            sample_seed = int.from_bytes(digest[:8], "little")
            rng = np.random.default_rng(sample_seed)
            observed = blur_image(clean, kernel_from_spec(spec))
            observed = np.clip(observed + rng.normal(0, noise_std, observed.shape), 0, 1).astype(np.float32)
            relative = f"images/{sample_id}.png"
            write_image(target / relative, observed)
            metadata = {key: record[key] for key in ("writer_id", "phone_id", "writing_tool", "transcript", "transcript_verified") if key in record}
            generated.append({**metadata, "sample_id": sample_id, "page_id": record["page_id"], "split": record["split"],
                              "clean": record["clean"], "input": relative, "psf": spec,
                              "noise_std": noise_std, "seed": sample_seed, "aligned": True,
                              "source": "synthetic", "boundary": "reflect", "storage": "8-bit grayscale PNG"})
    target.mkdir(parents=True, exist_ok=True)
    result_manifest.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in generated), encoding="utf-8")
    return result_manifest


def image_metrics(reference: np.ndarray, image: np.ndarray) -> dict:
    if reference.shape != image.shape:
        raise ValueError("Paired metrics require exactly aligned, equal-shaped images; no automatic resizing")
    mse = float(np.mean((reference.astype(np.float64) - image)**2))
    size = min(7, min(image.shape[:2]))
    size -= 1 - size % 2
    ssim = float(structural_similarity(reference, image, data_range=1.0, win_size=size,
                                      channel_axis=-1 if image.ndim == 3 else None))
    return {"psnr_db": None if mse == 0 else float(-10 * np.log10(mse)), "ssim": ssim, "exact_match": mse == 0}


def benchmark(manifest: str, output: str, *, config: DeblurConfig, methods: list[str],
              psf_source: str, split: str) -> Path:
    if len(methods) != len(set(methods)) or "none" in methods:
        raise ValueError("Methods must be unique; the none baseline is always included")
    if psf_source not in {"fixed", "estimated", "oracle"}:
        raise ValueError("Unknown psf_source")
    all_records = read_manifest(manifest)
    records = [row for row in all_records if row["split"] == split]
    if not records:
        raise ValueError(f"No records for split={split}")
    if config.iteration_table and split == "test":
        table = json.loads(Path(config.iteration_table).read_text(encoding="utf-8"))
        if "page_ids" not in table:
            raise ValueError("Testing with a tuned iteration table requires its tuning page_ids provenance")
        overlap = set(table["page_ids"]) & {row["page_id"] for row in records}
        if overlap:
            raise ValueError(f"Calibration/test page leakage: {sorted(overlap)}")
    for row in records:
        if "input" not in row or row.get("aligned") is not True:
            raise ValueError("Paired benchmark requires input and aligned=true; register real photos first")
        if psf_source == "oracle" and "psf" not in row:
            raise ValueError("Oracle mode requires ground-truth PSF metadata")
    target = Path(output).resolve()
    if (target / "results.csv").exists():
        raise FileExistsError("Use a new output directory; existing experiment results are preserved")
    target.mkdir(parents=True, exist_ok=True)
    rows = []
    for record in records:
        reference = read_image(record["clean"], grayscale=True)
        image = read_image(record["input"], grayscale=True)
        # Fail before running methods if references are not comparable.
        baseline = image_metrics(reference, image)
        context = {"sample_id": record["sample_id"], "page_id": record["page_id"], "split": split,
                   "psf_source": psf_source, "degradation": json.dumps(record.get("psf", {}), sort_keys=True)}
        rows.append({**context, "method": "none", **baseline, "elapsed_ms": 0.0})
        for method in methods:
            current = replace(config, method=method)
            psf = None
            if method != "docres":
                if psf_source == "oracle":
                    psf = kernel_from_spec(record["psf"])
                elif psf_source == "estimated":
                    current = replace(current, psf_kind="gaussian", sigma=estimate_gaussian_blur(image)["sigma"])
            result = DeblurModule(current, psf=psf).run(image)
            folder = target / record["sample_id"]
            write_image(folder / f"{method}.png", result.image)
            write_json(folder / f"{method}.json", result.diagnostics)
            # Score the saved 8-bit image, so the PNG and reported numbers agree.
            stored = read_image(folder / f"{method}.png", grayscale=True)
            rows.append({**context, "method": method, **image_metrics(reference, stored), "elapsed_ms": result.elapsed_ms})
    result_csv = target / "results.csv"
    with result_csv.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    import PIL
    import scipy
    import skimage
    write_json(target / "run.json", {"manifest": str(Path(manifest).resolve()),
                                    "manifest_sha256": hashlib.sha256(Path(manifest).read_bytes()).hexdigest(),
                                    "split": split, "psf_source": psf_source,
                                    "config": asdict(config), "methods": methods, "grayscale": True,
                                    "metrics": "saved 8-bit PNG; aligned full image; data_range=1",
                                    "ocr": "not run; CER/WER require fixed recognizer and transcriptions",
                                    "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
                                    "skimage": skimage.__version__, "pillow": PIL.__version__})
    return result_csv


def calibrate_iterations(manifest: str, output: str, *, config: DeblurConfig,
                         sigmas: list[float], candidates: list[int]) -> Path:
    """Tune Gaussian iteration caps by mean *per-page* PSNR gain, tuning only.

    Images are assigned to bins using their estimated sigma, never the test PSF.
    The selected cap is specific to this Gaussian heuristic, TV and stop settings.
    """
    if not sigmas or any(not np.isfinite(s) or s <= 0 for s in sigmas) or sigmas != sorted(set(sigmas)):
        raise ValueError("sigma bounds must be positive, finite and strictly increasing")
    if not candidates or any(not isinstance(n, int) or n < config.min_iterations for n in candidates):
        raise ValueError("candidate iteration caps must be integers >= min_iterations")
    records = read_manifest(manifest)
    if any(row["split"] != "tuning" for row in records):
        raise ValueError("Calibration refuses manifests containing test pages; supply a tuning-only manifest")
    for row in records:
        if row.get("aligned") is not True or "input" not in row or row.get("psf", {}).get("kind") != "gaussian":
            raise ValueError("Calibration requires aligned Gaussian tuning pairs")
    buckets = [[] for _ in sigmas]
    for row in records:
        image = read_image(row["input"], grayscale=True)
        reference = read_image(row["clean"], grayscale=True)
        sigma = estimate_gaussian_blur(image)["sigma"]
        bucket = min(int(np.searchsorted(sigmas, sigma)), len(sigmas)-1)
        image_metrics(reference, image)
        buckets[bucket].append((row, sigma))
    bins = []
    for bound, samples in zip(sigmas, buckets):
        if not samples:
            raise ValueError(f"No tuning samples in sigma bin ending at {bound}; change bounds or collect more data")
        scores = []
        for count in candidates:
            per_page = {}
            for row, sigma in samples:
                image = read_image(row["input"], grayscale=True)
                reference = read_image(row["clean"], grayscale=True)
                current = replace(config, method="adaptive_rl", psf_kind="gaussian", sigma=sigma,
                                  iterations=count, iteration_table=None)
                restored = DeblurModule(current).run(image).image
                result_mse = max(float(np.mean((restored.astype(float)-reference)**2)), 1e-15)
                base_mse = max(float(np.mean((image.astype(float)-reference)**2)), 1e-15)
                per_page.setdefault(row["page_id"], []).append(float(10*np.log10(base_mse/result_mse)))
            scores.append({"iterations": count, "mean_page_psnr_gain_db": float(np.mean([np.mean(v) for v in per_page.values()]))})
        chosen = max(scores, key=lambda entry: (entry["mean_page_psnr_gain_db"], -entry["iterations"]))
        bins.append({"sigma_max": bound, "iterations": chosen["iterations"], "samples": len(samples), "scores": scores})
    path = Path(output)
    if path.exists():
        raise FileExistsError(path)
    write_json(path, {"split": "tuning", "psf_kind": "gaussian", "bins": bins,
                      "estimator": "gaussian_edge_spread_heuristic", "config": asdict(config),
                      "manifest_sha256": hashlib.sha256(Path(manifest).read_bytes()).hexdigest(),
                      "page_ids": sorted({row["page_id"] for row in records}),
                      "objective": "mean per-page PSNR gain on float outputs; not OCR-validated"})
    return path
