"""Render saved Geometry pilot evidence into one offline Chinese HTML report."""

import argparse
import base64
import html
import io
import json
import math
from pathlib import Path
import re
import statistics

from PIL import Image, ImageOps


METHODS = ("none", "contour", "confidence_guided", "no_fallback")
LABELS = {"none": "Raw input", "contour": "Contour baseline", "confidence_guided": "Confidence-guided", "no_fallback": "Hough fallback disabled"}
V2_LABELS = {**LABELS, "confidence_guided": "Confidence-guided (including V2 region candidates)",
             "no_fallback": "Hough fallback disabled, region candidates enabled"}
STATUS = {"identity": "Unchanged", "rectified": "Rectified", "skipped": "Skipped: low reliability", "error": "Processing failure"}
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\Z")


def _read_json(path):
    def invalid_constant(value):
        raise ValueError(f"Non-finite JSON number {value} in {path}")
    return json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=invalid_constant)


def _escape(value):
    return html.escape(str(value), quote=True)


def _number(value, digits=2, percent=False):
    if value is None:
        return "Unavailable"
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"Expected a finite metric, received {value!r}")
    return f"{value * 100 if percent else value:.{digits}f}" + ("%" if percent else "")


def _fraction(numerator, denominator):
    if numerator is None or denominator is None:
        return "Unavailable"
    return f"{_number(numerator, 0)}/{_number(denominator, 0)}"


def _manifest(path):
    if not path.exists():
        return {}
    value = _read_json(path)
    rows = value.get("records") if isinstance(value, dict) else value
    if not isinstance(rows, list):
        raise ValueError(f"Manifest records must be a list: {path}")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or not SAFE_ID.fullmatch(row.get("sample_id", "")):
            raise ValueError(f"Invalid manifest record: {path}")
        if row["sample_id"] in result:
            raise ValueError(f"Duplicate manifest sample_id: {row['sample_id']}")
        result[row["sample_id"]] = row
    return result


def _is_exploratory(root):
    if (root / "previous-frozen.json").is_file():
        return True
    path = root / "manifest.test.json"
    value = _read_json(path) if path.exists() else {}
    return isinstance(value, dict) and any(value.get(key) == "seen_data_exploratory_v2"
                                          for key in ("status", "evaluation_role"))


def _aggregate(records, method):
    rows = [row for row in records if row["method"] == method]
    if not rows:
        return None
    result = {"inputs": len(rows), "rectified": sum(row["status"] == "rectified" for row in rows),
              "skipped": sum(row["status"] == "skipped" for row in rows),
              "errors": sum(row["status"] == "error" for row in rows)}
    for key in ("char_errors", "char_count", "word_errors", "word_count", "retained_line_count", "annotated_line_count"):
        result[key] = sum(row[key] for row in rows) if all(row.get(key) is not None for row in rows) else None
    for metric, errors, count in [("cer", "char_errors", "char_count"), ("wer", "word_errors", "word_count")]:
        result[metric] = result[errors] / result[count] if result[errors] is not None and result[count] else None
    return result


def _paired_comparison(root, groups, manifests):
    current = {str(group["directory"].relative_to(root)): group for group in groups}
    pairs = {}
    for name in ("tuning", "test", "challenges-tuning", "challenges-test"):
        previous = _group(root / "previous" / name, "", manifests["challenges" if name.startswith("challenges") else name])
        if previous is None or name not in current:
            continue
        old, new = previous["records"], current[name]["records"]
        old_by_key = {(row["sample_id"], row["method"]): row for row in old}
        new_by_key = {(row["sample_id"], row["method"]): row for row in new}
        if old_by_key.keys() != new_by_key.keys():
            raise ValueError(f"Previous/current method-input pairs differ: {name}")
        for key, row in old_by_key.items():
            for field in ("char_count", "word_count", "annotated_line_count"):
                if row.get(field) is not None and new_by_key[key].get(field) is not None and row[field] != new_by_key[key][field]:
                    raise ValueError(f"Previous/current reference denominator differs: {name} {key} {field}")
        pairs[name] = (old, new)
    populations = []
    if all(name in pairs for name in ("tuning", "test")):
        old = pairs["tuning"][0] + pairs["test"][0]
        new = pairs["tuning"][1] + pairs["test"][1]
        populations.append(("All complete pages", old, new))
        main = {**manifests["tuning"], **manifests["test"]}
        tilted = {sid for sid, row in main.items() if row.get("capture_condition") in {"tilt_medium", "tilt_strong"}}
        populations.append((f"Moderate/strong perspective subset ({len(tilted)} captures)",
                            [row for row in old if row["sample_id"] in tilted],
                            [row for row in new if row["sample_id"] in tilted]))
    labels = {"tuning": "Original g01/g02 group", "test": "Original g03 group",
              "challenges-tuning": "Original g01/g02 challenges", "challenges-test": "Original g03 challenges"}
    populations.extend((labels[name], *pair) for name, pair in pairs.items())
    body = ['<section class="group"><h2>V1 and V2 paired development comparison</h2><p>The paired records supply the V1→V2 changes. Main photographs and challenges are scored separately. CER/WER use total edits and full reference denominators. A higher warp count alone does not establish an OCR gain.</p>']
    if not populations:
        return "".join(body) + '<p class="muted">Paired results incomplete.</p></section>'
    body.append('<div class="scroll"><table><thead><tr><th>Subset</th><th>Method</th><th>Inputs</th><th>Rectified / inputs</th><th>Skipped</th><th>Failed</th><th>CER</th><th>WER</th><th>Character edits / reference</th><th>Word edits / reference</th><th>Available rows / reference rows</th></tr></thead><tbody>')
    for label, old_rows, new_rows in populations:
        for method in METHODS:
            old, new = _aggregate(old_rows, method), _aggregate(new_rows, method)
            if old is None or new is None:
                continue
            def pair_value(formatter):
                return formatter(old) + " → " + formatter(new)
            cells = [label, V2_LABELS[method], pair_value(lambda r: _number(r["inputs"], 0)),
                     pair_value(lambda r: _fraction(r["rectified"], r["inputs"]) + " · " + _number(r["rectified"] / r["inputs"], percent=True)),
                     pair_value(lambda r: _number(r["skipped"], 0)), pair_value(lambda r: _number(r["errors"], 0)),
                     pair_value(lambda r: _number(r["cer"], percent=True)), pair_value(lambda r: _number(r["wer"], percent=True)),
                     pair_value(lambda r: _fraction(r["char_errors"], r["char_count"])),
                     pair_value(lambda r: _fraction(r["word_errors"], r["word_count"])),
                     pair_value(lambda r: _fraction(r["retained_line_count"], r["annotated_line_count"]))]
            body.append("<tr>" + "".join(f"<td>{_escape(cell)}</td>" for cell in cells) + "</tr>")
    return "".join(body) + "</tbody></table></div></section>"


def _group(directory, title, manifest):
    result_path = directory / "results.json"
    if not result_path.exists():
        return None
    value, run = _read_json(result_path), _read_json(directory / "run.json")
    if not isinstance(value, dict) or not isinstance(value.get("records"), list) or not isinstance(value.get("summary"), list):
        raise ValueError(f"Invalid results schema: {result_path}")
    if not value["records"]:
        raise ValueError(f"Results contain no records: {result_path}")
    if not isinstance(run, dict):
        raise ValueError(f"Run metadata must be an object: {directory / 'run.json'}")
    seen = set()
    for row in value["records"]:
        if not isinstance(row, dict) or not SAFE_ID.fullmatch(row.get("sample_id", "")) or row.get("method") not in METHODS:
            raise ValueError(f"Invalid result sample_id/method: {result_path}")
        if row.get("status") not in STATUS:
            raise ValueError(f"Invalid result status: {result_path}")
        key = (row["sample_id"], row["method"])
        if key in seen:
            raise ValueError(f"Duplicate method/input result: {key}")
        seen.add(key)
    summarized = set()
    for row in value["summary"]:
        if not isinstance(row, dict) or row.get("method") not in METHODS:
            raise ValueError(f"Invalid method summary: {result_path}")
        if row["method"] in summarized:
            raise ValueError(f"Duplicate method summary: {result_path}")
        summarized.add(row["method"])
    return {"directory": directory, "title": title, "manifest": manifest, "run": run, **value}


def _picture(path, alt):
    if not path.is_file():
        return '<p class="muted">Image unavailable</p>'
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
        image.thumbnail((420, 560), Image.Resampling.BICUBIC)
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=83, optimize=True)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f'<img loading="lazy" alt="{_escape(alt)}" src="data:image/jpeg;base64,{encoded}">'


def _summary(group):
    rows = []
    labels = group.get("labels", LABELS)
    summaries = {row["method"]: row for row in group["summary"]}
    for method in METHODS:
        item = summaries.get(method)
        if item is None:
            rows.append(f'<tr><th>{labels[method]}</th><td colspan="11">No result recorded for this method</td></tr>')
            continue
        timings = [row["elapsed_ms"] for row in group["records"] if row["method"] == method and row.get("elapsed_ms") is not None]
        average = statistics.mean(timings) if timings else None
        corner = _number(item.get("mean_corner_error_successes_only"), percent=True)
        if item.get("corner_error_sample_count"):
            corner += f" ({item['corner_error_sample_count']} captures)"
        available = _fraction(item.get("retained_line_count"), item.get("annotated_line_count"))
        if item.get("line_crop_availability") is not None:
            available += " · " + _number(item["line_crop_availability"], percent=True)
        cells = [labels[method], item.get("inputs", "Unavailable"), _number(item.get("cer"), percent=True),
                 _number(item.get("wer"), percent=True), _fraction(item.get("char_errors"), item.get("char_count")),
                 _fraction(item.get("word_errors"), item.get("word_count")), item.get("rectified", "Unavailable"),
                 item.get("skipped", "Unavailable"), item.get("errors", "Unavailable"), corner, available, _number(average)]
        rows.append("<tr>" + "".join(f"<td>{_escape(cell)}</td>" for cell in cells) + "</tr>")
    headings = ["Method", "Inputs", "CER", "WER", "Character edits / reference", "Word edits / reference", "Rectified", "Skipped", "Failed", "Corner error / diagonal", "Row-crop availability", "Mean module time (ms)"]
    return '<div class="scroll"><table><thead><tr>' + "".join(f"<th>{x}</th>" for x in headings) + "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"


def _ocr_table(directory, row):
    path = directory / "ocr.json"
    if not path.exists():
        return '<p class="muted">Line-level predictions unavailable.</p>'
    value = _read_json(path)
    if not isinstance(value, dict):
        raise ValueError(f"OCR record must be an object: {path}")
    refs, preds = value.get("reference"), value.get("prediction")
    if not isinstance(refs, list) or not isinstance(preds, list) or len(refs) != len(preds) or not all(isinstance(x, str) for x in refs + preds):
        raise ValueError(f"Invalid line OCR schema: {path}")
    missing = set(row.get("missing_line_indices", []))
    result = ['<details><summary>References and predictions with original case and punctuation</summary><div class="scroll"><table><tr><th>Row</th><th>Reference</th><th>Prediction</th></tr>']
    for index, (ref, pred) in enumerate(zip(refs, preds)):
        prediction = _escape(pred) if pred else '<span class="bad">Empty prediction</span>'
        note = " · crop unavailable" if index in missing else ""
        result.append(f"<tr><td>{index + 1}{note}</td><td>{_escape(ref)}</td><td>{prediction}</td></tr>")
    result.append("</table></div></details>")
    return "".join(result)


def _sample(group, sample_id):
    labels = group.get("labels", LABELS)
    lookup = {row["method"]: row for row in group["records"] if row["sample_id"] == sample_id}
    annotation = group["manifest"].get(sample_id, {})
    condition = annotation.get("capture_condition") or annotation.get("planned_condition") or "Condition unspecified"
    body = [f'<article><h3>{_escape(sample_id)}</h3><p class="muted">{_escape(condition)}</p>']
    if annotation.get("qc_note"):
        body.append(f'<p>{_escape(annotation["qc_note"])}</p>')
    refs = annotation.get("lines")
    if isinstance(refs, list) and all(isinstance(x, str) for x in refs):
        body.append('<details><summary>Verified physical-line transcription</summary><ol class="transcript">' + "".join(f"<li>{_escape(line)}</li>" for line in refs) + "</ol></details>")
    body.append('<div class="methods">')
    for method in METHODS:
        row = lookup.get(method)
        body.append(f'<section class="method"><h4>{labels[method]}</h4>')
        if row is None:
            body.append('<p class="muted">No result recorded for this method</p></section>')
            continue
        directory = group["directory"] / sample_id / method
        status = STATUS[row["status"]]
        available = _fraction(row.get("retained_line_count"), row.get("annotated_line_count"))
        body.append(f'<p><strong>{status}</strong> · CER {_number(row.get("cer"), percent=True)} · WER {_number(row.get("wer"), percent=True)}<br>Crop available {available} · module {_number(row.get("elapsed_ms"))} ms</p>')
        if row.get("error"):
            body.append(f'<p class="bad">{_escape(row["error"])}</p>')
        body.append(_picture(directory / "restored.png", sample_id + " " + labels[method] + " Output"))
        if method != "none":
            body.append('<details><summary>Candidate boundary and confidence</summary>')
            body.append(_picture(directory / "overlay.png", sample_id + " " + labels[method] + " Boundary"))
            diagnostic = directory / "diagnostics.json"
            if diagnostic.exists():
                value = _read_json(diagnostic)
                if not isinstance(value, dict):
                    raise ValueError(f"Diagnostics must be an object: {diagnostic}")
                fields = ("status", "source", "reason", "confidence", "confidence_kind", "candidate_count", "rejected_candidates", "fallback_attempted", "edge_support", "boundary_evidence", "boundary_evidence_policy", "warnings")
                if group.get("exploratory"):
                    fields += ("corners_input_xy", "region_fit", "region_area_fraction", "region_border_contact",
                               "boundary_contrast", "boundary_transition_support", "boundary_weak_transition_support",
                               "effective_side_support", "interior_texture", "region_interior_cut")
                body.append('<pre>' + _escape(json.dumps({key: value[key] for key in fields if key in value}, ensure_ascii=False, indent=2)) + "</pre>")
            body.append('</details>')
        body.append(_ocr_table(directory, row))
        body.append('</section>')
    return "".join(body) + "</div></article>"


def _render_group(group):
    samples = list(dict.fromkeys(row["sample_id"] for row in group["records"]))
    pages = sorted({row["page_id"] for row in group["records"]})
    population = (f'{len(pages)}  synthetic source/control IDs' if group["directory"].parent.name == "numerical"
                  else f'{len(pages)}  distinct pages')
    result = [f'<section class="group"><h2>{_escape(group["title"])}</h2><p>{population}, {len(samples)}  input images, {len(group["records"])}  method results. Pages: {_escape(", ".join(pages))}.</p>', _summary(group)]
    result.append('<details><summary>Run configuration and model record</summary><pre>' + _escape(json.dumps(group["run"], ensure_ascii=False, indent=2)) + '</pre></details>')
    result.extend(_sample(group, sample_id) for sample_id in samples)
    return "".join(result) + "</section>"


def generate_report(root):
    root = Path(root).resolve()
    if not root.is_dir():
        raise NotADirectoryError(f"Study directory does not exist: {root}")
    target = root / "REPORT.html"
    if target.is_symlink():
        raise ValueError("REPORT.html must not be a symlink")
    tuning = _manifest(root / "manifest.tuning.json")
    test = _manifest(root / "manifest.test.json")
    challenges = _manifest(root / "manifest.challenges.json")
    exploratory = _is_exploratory(root)
    groups = []
    specifications = [("tuning", "Development captures used before freezing", tuning), ("test", "Held-out g03: four views of one page", test),
                      ("challenges-tuning", "Development-page challenges (separate)", challenges),
                      ("challenges-test", "Test-page challenges (separate)", challenges),
                      ("numerical/evaluation", "Numerical tests with synthetic patterns", {})]
    if exploratory:
        specifications = [("tuning", "Original g01/g02 development results", tuning),
                          ("test", "Original g03 development results", test),
                          ("challenges-tuning", "Original g01/g02 challenges", challenges),
                          ("challenges-test", "Original g03 challenges", challenges),
                          ("numerical/evaluation", "Synthetic development controls", {})]
    if not (root / "tuning/results.json").exists():
        specifications.insert(0, ("tuning-geometry", "Development geometry run, OCR pending", tuning))
    for directory, title, manifest in specifications:
        value = _group(root / directory, title, manifest)
        if value is not None:
            if exploratory:
                value.update(labels=V2_LABELS, exploratory=True)
            groups.append(value)
    if not groups:
        raise FileNotFoundError("No supported saved results.json found under the study directory")
    heldout = next((group for group in groups if group["directory"].name == "test"), None) if not exploratory else None
    lead = "Held-out results are pending."
    if heldout:
        values = {row["method"]: row for row in heldout["summary"]}
        raw, improved = values.get("none", {}), values.get("confidence_guided", {})
        if raw.get("cer") is not None and improved.get("cer") is not None:
            lead = f'Held-out raw CER was {_number(raw["cer"], percent=True)} and confidence-guided CER was {_number(improved["cer"], percent=True)}. This comparison covers one physical page under fixed manual guides.'
            lead += f' The confidence-guided method rectified {improved.get("rectified", 0)}/{improved.get("inputs", 0)} captures. Strong perspective remains difficult.'
        else:
            lead = "Held-out geometry is available, but OCR metrics were not recorded."
    title = "Three-page Geometry pilot"
    introduction = "This offline report reads saved per-capture results and embeds JPEG previews. The quantitative metrics come from the original records."
    population_note = "g01/g02 supplied development data. The four g03 holdout captures represent one sheet and one writer. Paper, device, writer and environment vary together."
    method_note = "All four methods use the same inputs and guides. Raw and skipped inputs retain their pixels. Single-run module times exclude I/O and OCR."
    if exploratory:
        title = "Geometry V2 on the original three pages"
        lead = "All inputs had previously been inspected and are development data."
        main_rows = [row for group in groups if group["directory"].name in {"tuning", "test"} for row in group["records"]]
        raw, improved = _aggregate(main_rows, "none"), _aggregate(main_rows, "confidence_guided")
        if raw is not None and improved is not None:
            lead += (f' Recorded raw CER on the main inputs:  {_number(raw["cer"], percent=True)}, '
                     f'V2 confidence-guided CER:  {_number(improved["cer"], percent=True)}. '
                     f'Rectified {improved["rectified"]}/{improved["inputs"]} captures. See the paired table and individual regressions.')
            if raw.get("cer") is not None and improved.get("cer") is not None and improved["cer"] > raw["cer"]:
                lead += " OCR worsened in V2. The result supports a page-detection comparison rather than an improvement in recognition."
        introduction = "This report reads the current and previous saved results and embeds offline JPEG previews. Missing metrics are marked unavailable."
        population_note = "The g01/g02/g03 sheets are all development data. The original split labels identify their source groups. Multiple views and lines from the same physical page are correlated, and writer, device, paper and environment vary together."
        method_note = "All methods share inputs and fixed guides. The V2 no_fallback ablation disables Hough while retaining region proposals. The contour baseline is unchanged. Scores and angles are heuristic. Module times exclude I/O and OCR."
    parts = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>',
             '<style>body{font:16px/1.65 system-ui,-apple-system,sans-serif;color:#182838;max-width:1250px;margin:30px auto;padding:0 20px}h1{font-size:30px}h2{margin-top:36px}h3{font-size:21px}h4{margin:0 0 8px}.note{padding:16px;background:#fff1d7;border-radius:8px}.muted{color:#526373}.bad{color:#a32922}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:14px}th,td{padding:9px;border:1px solid #d0d8df;vertical-align:top;text-align:left}thead{background:#edf2f6}pre{font:12px/1.5 ui-monospace,monospace;white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f5f8;padding:12px}.group{border-top:2px solid #bac8d4;margin-top:30px}article{padding:22px 0;border-top:1px solid #ccd7df}.methods{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}.method{background:#f7f9fb;border:1px solid #d4dfe7;padding:12px;border-radius:8px}.method img{width:100%;height:auto;max-height:430px;object-fit:contain}details{margin:12px 0}summary{cursor:pointer;font-weight:600;min-height:30px}.transcript{font-size:14px}.method td{overflow-wrap:anywhere}.method table{table-layout:fixed}.method td:first-child,.method th:first-child{width:35px}@media(max-width:1000px){.methods{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:600px){body{padding:0 12px}.methods{grid-template-columns:1fr}h1{font-size:25px}}@media print{details{display:block}.methods{grid-template-columns:repeat(2,minmax(0,1fr))}article{break-inside:avoid}}</style></head><body>',
             '<h1>' + title + '</h1><p>' + lead + '</p><p>' + introduction + '</p>',
             '<div class="note"><strong>Warp counts alone cannot establish detection accuracy.</strong> Inspect rejected and wrong boundaries alongside corner error and row OCR. Mean corner error covers accepted transforms with manual annotations. The successes_only field refers to this subset.</div>',
             '<h2>Data and evaluation</h2><ul><li>' + population_note + '</li>',
             '<li>Full EXIF-oriented frames use a 1280-pixel long side. Physical dimensions are unknown, so projected side lengths supply the output ratio. A homography cannot flatten a curled page.</li>',
             '<li>Page transcripts are lowercased, stripped of punctuation and space-normalized for scoring. Edits accumulate by line. Failed lines retain an empty prediction and full reference.</li>',
             '<li>Mapped manual polygons are cropped as axis-aligned boxes. Oblique or curved handwriting can bring neighboring text into these supervised crops.</li>',
             '<li><strong>line_crop_availability</strong>  measures the proportion of mapped boxes that fit inside the output after size and rounding constraints. Visible corner labels have about 8–12 pixels of uncertainty.</li>',
             '<li>g01 retains the handwritten spelling  <code>angel</code>, and g02 omits  <code>was</code>  and keeps its original punctuation. For g03 lines 5–6, the transcription follows the final legible writing. The canceled strokes remain in the photo.</li>',
             '<li>' + method_note + '</li>',
             '<li>Real captures lack strict pixel alignment, so PSNR and SSIM are unavailable. Synthetic patterns test numerical behavior.</li></ul>']
    if exploratory:
        parts.append(_paired_comparison(root, groups, {"tuning": tuning, "test": test, "challenges": challenges}))
    figures = ([("comparison-figure.png", "Development V1/V2 comparison. CER may exceed 100% due to insertion errors."),
                ("line-crop-problem.jpg", "Mapped rectangular crops can mix lines. This example shows additional neighboring text entering the corrected crop.")]
               if exploratory else [("heldout-cer.png", "Held-out OCR by condition. The unchanged strong-perspective input accounts for most errors."),
                                    ("safety-before-after.jpg", "The earlier detector used an internal line as a page edge. The final guard skipped that warp and kept the raw image, reducing coverage.")])
    for filename, caption in figures:
        path = root / filename
        if path.is_file():
            mime = "image/png" if path.suffix == ".png" else "image/jpeg"
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            parts.append(f'<figure style="margin:24px 0"><img style="max-width:100%;height:auto" alt="{_escape(caption)}" src="data:{mime};base64,{encoded}"><figcaption>{_escape(caption)}</figcaption></figure>')
    parts.extend(_render_group(group) for group in groups)
    if exploratory and (root / "diagnostics/polygon-isolation/results.json").is_file():
        diagnostic = _read_json(root / "diagnostics/polygon-isolation/results.json")
        parts.append('<details><summary>Polygon-mask diagnostic on one strong-perspective capture</summary><p>This diagnostic blanks pixels outside each row polygon and leaves row orientation unchanged. The changed cropping protocol still shows an OCR regression.</p><pre>' + _escape(json.dumps(diagnostic, ensure_ascii=False, indent=2)) + '</pre></details>')
    parts.append('<h2>Scope and remaining comparisons</h2><p>Both lower corners in strong g02 touched or crossed the image border. This capture belongs to the separate challenge set. Only g01 and g03 contributed complete strong-perspective views. Challenge inputs retain their original splits.</p><p>This pilot predates the DocRes geometry comparison, dense-coordinate integration and combined G/S/B experiments.</p>')
    metadata = [("frozen.json", "Configuration and source freeze"), ("verification.json", "Verification record with original values")]
    if exploratory:
        metadata += [("previous-frozen.json", "V1 historical freeze"),
                     ("previous-result-hashes.json", "Paired V1 result checksums")]
    for filename, title in metadata:
        path = root / filename
        parts.append(f'<details><summary>{title}</summary>')
        parts.append('<pre>' + _escape(json.dumps(_read_json(path), ensure_ascii=False, indent=2)) + '</pre>' if path.exists() else '<p class="muted">Record unavailable.</p>')
        parts.append('</details>')
    parts.append('</body></html>')
    target.write_text("\n".join(parts), encoding="utf-8")
    return target


def main():
    parser = argparse.ArgumentParser(description="Build an offline Geometry pilot report from saved evidence; no inference or downloads")
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(generate_report(args.root))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(2, f"error: {exc}\n")


if __name__ == "__main__":
    main()
