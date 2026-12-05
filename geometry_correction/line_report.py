"""Chinese offline report and matched crop sheets for the frozen line study."""

import argparse
import html
import json
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageFont

GEOMETRIES = ("raw", "v1", "v2")
PROTOCOLS = ("prepared_bbox", "prepared_isolated", "native_bbox", "native_isolated")
LABELS = {"raw": "Raw page", "v1": "V1 page transform", "v2": "V2 page transform",
          "prepared_bbox": "1280-pixel grid with boxes", "prepared_isolated": "1280-pixel grid with row isolation",
          "native_bbox": "Native sampling with boxes", "native_isolated": "Native sampling with row isolation"}


def esc(value):
    return html.escape(str(value), quote=True)


def percent(value):
    return f"{float(value) * 100:.2f}%"


def href(study, path):
    return quote(Path(path).resolve().relative_to(study).as_posix(), safe="/")


def crop_path(study, relative, evaluation=None):
    if relative is None:
        return None
    evaluation = evaluation or study / "evaluation"
    path = (evaluation / relative).resolve()
    if not path.is_relative_to(evaluation) or not path.is_file():
        raise ValueError(f"Missing or unsupported crop path: {relative}")
    return path


def indexed_records(records, scored=False):
    indexed, samples = {}, []
    for record in records:
        sample, protocol, geometry = (record[k] for k in ("sample_id", "protocol", "geometry"))
        if protocol not in PROTOCOLS or geometry not in GEOMETRIES:
            raise ValueError("Unknown line-study protocol or geometry")
        if sample not in samples:
            samples.append(sample)
        key = (sample, protocol, geometry)
        if key in indexed:
            raise ValueError("Duplicate line-study record")
        indexed[key] = record
        count = len(record["reference"])
        if len(record["crop_paths"]) != count or (scored and len(record["prediction"]) != count):
            raise ValueError("Physical line correspondence changed")
        missing = record["missing_line_indices"]
        if len(set(missing)) != len(missing) or any(i < 0 or i >= count for i in missing):
            raise ValueError("Invalid missing-line indices")
        if scored and any(record["prediction"][i] for i in missing):
            raise ValueError("Missing line must retain an empty prediction")
    for sample in samples:
        reference = indexed[(sample, PROTOCOLS[0], GEOMETRIES[0])]["reference"]
        for protocol in PROTOCOLS:
            for geometry in GEOMETRIES:
                record = indexed.get((sample, protocol, geometry))
                if record is None or record["reference"] != reference:
                    raise ValueError("Matched comparison requires all four protocols and three geometries")
    return samples, indexed


def sheet_font(size):
    for path in ("/System/Library/Fonts/Supplemental/Arial.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def contact_sheet(study, sample, protocol, records, evaluation):
    """Preserve aspect ratios; every physical row shares one untruncated height."""
    column_width, padding, row_label = 720, 16, 28
    font = sheet_font(18)
    thumbs, heights = [], []
    for i in range(len(records[0]["reference"])):
        row = []
        for record in records:
            path = crop_path(study, record["crop_paths"][i], evaluation)
            image = None
            if path is not None:
                with Image.open(path) as source:
                    image = source.convert("RGB")
                factor = min((column_width - 2 * padding) / image.width, 320 / image.height)
                image = image.resize((max(1, round(image.width * factor)),
                                      max(1, round(image.height * factor))), Image.Resampling.LANCZOS)
            row.append(image)
        thumbs.append(row)
        heights.append(max(104, max((im.height for im in row if im is not None), default=0) + row_label + 16))
    header = 88
    canvas = Image.new("RGB", (column_width * 3, header + sum(heights)), "#eef0f3")
    draw = ImageDraw.Draw(canvas)
    draw.text((padding, 10), f"{sample} | {protocol} | fixed physical rows", fill="#17212d", font=font)
    for col, record in enumerate(records):
        text = record["geometry"].upper()
        if "cer" in record:
            text += f" | CER {percent(record['cer'])} | WER {percent(record['wer'])}"
        draw.text((col * column_width + padding, 46), text, fill="#17212d", font=font)
    top = header
    for i, (row, height) in enumerate(zip(thumbs, heights)):
        for col, image in enumerate(row):
            left = col * column_width
            draw.rectangle((left, top, left + column_width - 1, top + height - 1),
                           fill="white", outline="#c5cbd3")
            draw.text((left + padding, top + 6), f"Line {i + 1:02d}", fill="#536175", font=font)
            if image is None:
                draw.text((left + padding, top + row_label + 8), "MISSING — empty prediction", fill="#9c2f2f", font=font)
            else:
                canvas.paste(image, (left + padding, top + row_label + 8))
        top += height
    directory = "contact-sheets" if evaluation.name == "evaluation" else f"contact-sheets-{evaluation.name}"
    target = study / directory / f"{sample}--{protocol}.png"
    target.parent.mkdir(exist_ok=True)
    canvas.save(target)
    return target


def make_sheets(study, samples, indexed, evaluation):
    sheets = {}
    for sample in samples:
        for protocol in PROTOCOLS:
            sheets[(sample, protocol)] = contact_sheet(
                study, sample, protocol, [indexed[(sample, protocol, geo)] for geo in GEOMETRIES], evaluation)
    return sheets


def isolation_info(evaluation, record):
    if not record["protocol"].endswith("isolated"):
        return None
    path = evaluation / record["protocol"] / record["geometry"] / record["sample_id"] / "isolation.json"
    if not path.is_file():
        if record["status"] == "ok":
            raise ValueError(f"Missing isolation audit: {path}")
        return None
    return json.loads(path.read_text())


def score_cell(record):
    available = len(record["reference"]) - len(record["missing_line_indices"])
    error = f'<br><span class="bad">Extraction failed: {esc(record.get("error", "unknown"))}</span>' if record["status"] == "error" else ""
    return (f'<strong>{percent(record["cer"])}</strong> / {percent(record["wer"])}'
            f'<small>Available rows {available}/{len(record["reference"])}, character edits '
            f'{record["char_errors"]}/{record["char_count"]}</small>{error}')


def summary_table(summary, subset):
    selected = {(r["protocol"], r["geometry"]): r for r in summary if r["subset"] == subset}
    parts = ['<table class="scores"><thead><tr><th>Matched row-processing protocol</th>']
    parts += [f'<th>{esc(LABELS[g])}<small>CER / WER</small></th>' for g in GEOMETRIES]
    parts.append('</tr></thead><tbody>')
    for protocol in PROTOCOLS:
        parts.append(f'<tr><th>{esc(LABELS[protocol])}</th>')
        for geometry in GEOMETRIES:
            r = selected[(protocol, geometry)]
            parts.append(f'<td><strong>{percent(r["cer"])}</strong> / {percent(r["wer"])}'
                         f'<small>Available rows {r["available_lines"]}/{r["annotated_lines"]}. '
                         f'Character edits {r["char_errors"]}/{r["char_count"]}, extraction failures {r["extraction_errors"]}</small></td>')
        parts.append('</tr>')
    parts.append('</tbody></table>')
    return ''.join(parts)


def line_comparison(study, records, audits, evaluation):
    parts = ['<div class="scroll"><table class="lines"><thead><tr><th>Fixed physical rows</th>']
    parts += [f'<th>{esc(LABELS[g])}</th>' for g in GEOMETRIES]
    parts.append('</tr></thead><tbody>')
    for i, reference in enumerate(records[0]["reference"]):
        parts.append(f'<tr class="reference"><th>Row {i + 1}</th><td colspan="3"><b>Fixed reference: </b>{esc(reference)}</td></tr><tr><th>Image / prediction</th>')
        for record, audit in zip(records, audits):
            path = crop_path(study, record["crop_paths"][i], evaluation)
            if path is None:
                image = '<p class="bad">Missing crop, scored as an empty prediction</p>'
            else:
                url = href(study, path)
                image = f'<a href="{url}" target="_blank" rel="noopener"><img loading="lazy" src="{url}" alt="Row {i + 1} {esc(record["geometry"])} (open at original size)"></a>'
            prediction = record["prediction"][i]
            hints = []
            if i in record["missing_line_indices"]:
                hints.append("Missing row")
            if audit is not None:
                info = next((r for r in audit.get("lines", []) if r["line_index"] == i), {})
                hints.append("Contrast support present" if info.get("has_support") else "No row contrast detected")
                crossings = info.get("seam_intersection_components", [])
                if crossings:
                    hints.append(f"Cross-seam components: {len(crossings)}")
            parts.append(f'<td>{image}<p class="prediction"><b>Prediction: </b>{esc(prediction) if prediction else "(empty)"}</p>'
                         f'<small>{esc(". ".join(hints))}</small></td>')
        parts.append('</tr>')
    parts.append('</tbody></table></div>')
    return ''.join(parts)


STYLE = """
body{font:16px/1.6 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;color:#1d2939;background:#f5f7fa;margin:0}
main{max-width:1480px;margin:auto;padding:32px 28px 80px}h1{font-size:30px;line-height:1.25}h2{margin-top:38px}h3{margin:24px 0 10px}
p{max-width:1120px}a{color:#1755a0}small{display:block;font-size:12px;color:#596579;font-weight:400}.notice{background:#eaf1fc;border-left:4px solid #4c77b3;padding:16px 20px}.warning{background:#fff5df;border-left:4px solid #bf8a24;padding:14px 18px}.bad{color:#9f2929}
table{border-collapse:collapse;width:100%;background:#fff;margin:14px 0}th,td{border:1px solid #d5dce6;padding:12px;vertical-align:top;text-align:left}thead th{background:#e9eef5}.scores td{width:25%}.scores th:first-child{width:25%}.scores strong{font-size:19px}
details{border:1px solid #ccd6e3;border-radius:8px;background:#fff;margin:14px 0;padding:14px}summary{cursor:pointer;font-weight:650}details.protocol{background:#f8fafc;margin-top:18px}.scroll{overflow:auto}.lines{min-width:1050px;table-layout:fixed}.lines th:first-child{width:85px}.lines td{width:30%}.lines img{display:block;width:100%;height:auto;max-height:none;background:white}.reference{background:#edf3fb}.prediction{white-space:pre-wrap;overflow-wrap:anywhere;margin:12px 0 4px;font:15px/1.55 Georgia,serif}.sheet{display:block;width:100%;height:auto;border:1px solid #d5dce6;margin-top:12px}.nav{display:flex;flex-wrap:wrap;gap:8px 18px}.audit td{font-variant-numeric:tabular-nums}code{overflow-wrap:anywhere}.muted{color:#596579}
@media(max-width:700px){main{padding:18px 12px}.scores{font-size:12px}.scores td,.scores th{padding:7px}.scores strong{font-size:15px}h1{font-size:25px}}@media print{details{break-inside:avoid}summary{display:block}main{max-width:none;padding:0}.nav{display:none}}
"""


def generate(study, contacts_only=False, evaluation=None):
    study = Path(study).resolve()
    evaluation = Path(evaluation).resolve() if evaluation is not None else study / "evaluation"
    if not evaluation.is_relative_to(study):
        raise ValueError("Evaluation directory must be inside the study directory for offline relative links")
    filename = "plan.json" if contacts_only else "results.json"
    data = json.loads((evaluation / filename).read_text())
    samples, indexed = indexed_records(data["records"], scored=not contacts_only)
    sheets = make_sheets(study, samples, indexed, evaluation)
    if contacts_only:
        return list(sheets.values())
    run = json.loads((evaluation / "run.json").read_text())
    audits = {key: isolation_info(evaluation, record) for key, record in indexed.items()}
    replay = [r for r in data["records"] if r["protocol"] == "prepared_bbox" and "legacy_prediction" in r]
    if any(r["prediction"] != r["legacy_prediction"] for r in replay):
        raise ValueError("Historical bbox prediction replay differs")
    line_count = sum(len(indexed[(sample, PROTOCOLS[0], GEOMETRIES[0])]["reference"]) for sample in samples)
    tilt_count = sum(indexed[(sample, PROTOCOLS[0], GEOMETRIES[0])]["capture_condition"] in {"tilt_medium", "tilt_strong"} for sample in samples)
    parts = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">',
             '<title>Matched row isolation and native sampling</title>', f'<style>{STYLE}</style><main>',
             '<h1>Row isolation and native sampling under matched controls</h1>',
             f'<p class="notice">{len(samples)} existing captures, {line_count} fixed physical-row instances, including {tilt_count} complete oblique views. '
             'All pages were seen in development. Existing tuning/test labels describe provenance. Every photograph and row protocol has raw, V1 and V2 controls.</p>',
             '<p>Page transforms, images, guide count and order, polygons, transcripts and TrOCR were fixed. Page detection was not repeated. '
             'Row isolation uses local ink density and interline gaps and records components that cross the separating seam. It needs manual guides and applies no per-line homography or rotation.</p>',
             '<p>The 1280-pixel grid uses stored prepared pages. Native sampling combines the page mapping, sampling density and body translation in one bicubic pass. '
             '<b>Native sampling also changes resolution and the image-derived isolation mask.</b> Compare raw, V1 and V2 within one extraction protocol to assess page geometry.</p>',
             '<p>Scoring lowercases, strips punctuation and normalizes spaces. Character and word edits accumulate across physical lines against fixed reference totals. Missing lines score as empty predictions. '
             '<b>CER is uncapped and difficult lines remain in the totals.</b> Historical rectangular crops reuse predictions only when dimensions and RGB hashes match. '
             f'Historical box predictions checked:  {len(replay)}  (all replayed exactly).</p>',
             '<p class="muted">Files and protocol'
             f'<a href="manifest.json">Frozen manifest</a> · <a href="{href(study, evaluation / "run.json")}">Run, model and source hashes</a> · '
             f'<a href="{href(study, evaluation / "plan.json")}">Crop plan</a> · <a href="{href(study, evaluation / "results.json")}">Complete predictions and scores</a>. '
             '<a href="verification.json">Freeze and verification</a> · <a href="REPRODUCE.txt">Reproduction notes</a>. '
             f'Recognizer: {esc(run.get("ocr", {}).get("model", "see run record"))}. '
             f'{esc(run.get("ocr", {}).get("device", ""))}, greedy decoding, fixed local weights.</p>',
             '<h2>All captures</h2><p>Bold figures are CER, followed by WER. Available crops and contrast support alone do not establish that all strokes survived.</p>',
             summary_table(data["summary"], "all11"),
             '<h2>Five complete oblique views</h2>', summary_table(data["summary"], "five_tilts"),
             '<h2>Isolation support and cross-seam components</h2>',
             '<p class="warning">Cross-seam components flag possible interference. A reassigned small component can enter the wrong line. A larger component left in place can straddle two lines. '
             'Contrast support records an image response. Counts are reported per protocol and page transform. Repeated captures are correlated.</p>',
             '<table class="audit"><thead><tr><th>Protocol / transform</th><th>Rows with contrast support / fixed rows</th><th>Cross-seam components</th><th>Components moved intact</th><th>Cross-seam components left in place</th><th>Missing prediction rows</th></tr></thead><tbody>']
    for protocol in ("prepared_isolated", "native_isolated"):
        for geometry in GEOMETRIES:
            records = [indexed[(sample, protocol, geometry)] for sample in samples]
            group = [audits[(sample, protocol, geometry)] for sample in samples]
            present = [audit for audit in group if audit is not None]
            supported = sum(a.get("supported_line_count", 0) for a in present)
            total = sum(len(r["reference"]) for r in records)
            crossed = sum(len(a.get("seam_intersection_components", [])) for a in present)
            assigned = sum(len(a.get("reassigned_components", [])) for a in present)
            unresolved = sum(a.get("unreassigned_crossing_component_count", 0) for a in present)
            missing = sum(len(r["missing_line_indices"]) for r in records)
            parts.append(f'<tr><th>{esc(LABELS[protocol])} / {esc(LABELS[geometry])}</th><td>{supported}/{total}</td><td>{crossed}</td><td>{assigned}</td><td>{unresolved}</td><td>{missing}</td></tr>')
    parts.append('</tbody></table><h2>Per-capture measurements and line images</h2><p>Each sheet aligns the three transforms by physical row. Images are scaled only for display. Open the sheet or individual crop to see the saved resolution.</p><nav class="nav">')
    parts += [f'<a href="#{esc(sample)}">{esc(sample)}</a>' for sample in samples]
    parts.append('</nav>')
    for sample in samples:
        base = indexed[(sample, PROTOCOLS[0], GEOMETRIES[0])]
        parts.append(f'<details id="{esc(sample)}"><summary>{esc(sample)} · {esc(base["capture_condition"])} · {len(base["reference"])}  fixed rows</summary>')
        parts.append('<table class="scores"><thead><tr><th>Protocol</th>')
        parts += [f'<th>{esc(LABELS[g])}<small>CER / WER</small></th>' for g in GEOMETRIES]
        parts.append('</tr></thead><tbody>')
        for protocol in PROTOCOLS:
            parts.append(f'<tr><th>{esc(LABELS[protocol])}</th>')
            parts += [f'<td>{score_cell(indexed[(sample, protocol, g)])}</td>' for g in GEOMETRIES]
            parts.append('</tr>')
        parts.append('</tbody></table>')
        for protocol in PROTOCOLS:
            records = [indexed[(sample, protocol, g)] for g in GEOMETRIES]
            group_audits = [audits[(sample, protocol, g)] for g in GEOMETRIES]
            sheet = href(study, sheets[(sample, protocol)])
            parts.append(f'<h3>{esc(LABELS[protocol])}</h3><p><a href="{sheet}" target="_blank" rel="noopener">Open three-column contact sheet</a></p>'
                         f'<a href="{sheet}" target="_blank" rel="noopener"><img class="sheet" loading="lazy" src="{sheet}" alt="{esc(sample)} {esc(protocol)} Raw, V1 and V2 aligned by physical row"></a>')
            if protocol.startswith("native"):
                sampling = records[0].get("sampling", {})
                if sampling:
                    parts.append(f'<small>Sampling density: {esc(sampling.get("density_used"))}×. Density capped: {esc(sampling.get("density_capped"))}. Sampling and resolution vary together.</small>')
            if protocol.endswith("isolated"):
                notices = []
                for record, audit in zip(records, group_audits):
                    if audit is None:
                        notices.append(f'{LABELS[record["geometry"]]}: extraction failed, diagnostics unavailable')
                    else:
                        notices.append(f'{LABELS[record["geometry"]]}: contrast support in {audit.get("supported_line_count", 0)}/{len(record["reference"])} rows, cross-seam components {len(audit.get("seam_intersection_components", []))}, left in place {audit.get("unreassigned_crossing_component_count", 0)} components')
                parts.append(f'<p class="muted">{esc(". ".join(notices))}</p>')
            parts.append('<details class="protocol"><summary>Open fixed references, full-resolution crops and predictions</summary>')
            parts.append(line_comparison(study, records, group_audits, evaluation))
            parts.append('</details>')
        parts.append('</details>')
    initial_results = study / "evaluation" / "results.json"
    if evaluation != study / "evaluation" and initial_results.is_file():
        initial = json.loads(initial_results.read_text())
        parts.append('<h2>Initial experiment and visual failures</h2><details><summary>Initial scores, failure descriptions and crops</summary>'
                     '<p class="warning">The first isolator found a spurious ridge near the short final line on g01 and removed letters from “were” and “saved” in a neighboring line. Native sampling made the failure more pronounced. '
                     '<b>A low CER can mask lost letters or words.</b> We bounded the support region and reran every protocol and transform. '
                     'Reference text was never used to edit pixels. This adjustment used known development pages.</p>'
                     '<p>The original scores, frozen source and negative examples remain available. The main table reports the final protocol for every case.</p>'
                     '<p><a href="evaluation/results.json">Initial results</a> · <a href="evaluation/plan.json">Initial crop paths</a> · '
                     '<a href="evaluation/run.json">Initial source hashes and model record</a> · '
                     '<a href="evaluation/frozen-source/geometry_correction/line_extraction.py">Initial isolation source</a></p>'
                     '<h3>Initial scores: all captures</h3>')
        parts.append(summary_table(initial["summary"], "all11"))
        parts.append('<h3>Initial scores: five oblique views</h3>')
        parts.append(summary_table(initial["summary"], "five_tilts"))
        parts.append('<p>Initial three-column sheet including failed crops: </p><nav class="nav">')
        for sample in samples:
            for protocol in PROTOCOLS:
                path = study / "contact-sheets-initial" / f"{sample}--{protocol}.png"
                if path.is_file():
                    parts.append(f'<a href="{href(study, path)}">{esc(sample)} · {esc(LABELS[protocol])}</a>')
        parts.append('</nav></details>')
    parts.append('<p class="muted">This offline report reads completed results and links crops, contact sheets and audit records by relative paths.</p></main></html>')
    target = study / "REPORT.html"
    target.write_text(''.join(parts), encoding="utf-8")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--evaluation", type=Path, help="Alternative evaluation directory inside the study")
    parser.add_argument("--contacts-only", action="store_true", help="Use completed plan.json; no OCR scores or report")
    args = parser.parse_args()
    result = generate(args.study, contacts_only=args.contacts_only, evaluation=args.evaluation)
    print(f"Created {len(result)} contact sheets" if isinstance(result, list) else result)


if __name__ == "__main__":
    main()
