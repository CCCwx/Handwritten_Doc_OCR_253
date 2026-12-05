"""Combine saved tuning/test results into an offline, photo-by-photo pilot report."""

import argparse
import base64
from collections import defaultdict
import html
import io
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from framework.io import read_image, write_image, write_json
from .api import ShadowConfig, ShadowModule
from .study import load_manifest


CORE = ("none", "fixed", "stroke_aware", "docres")
LABELS = {"none": "Input", "fixed": "Fixed window", "stroke_aware": "Stroke-aware", "docres": "DocRes"}


def aggregate(rows, fields):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[key] for key in fields)].append(row)
    result = []
    for key, items in groups.items():
        chars = sum(r.get("char_count", 0) for r in items)
        words = sum(r.get("word_count", 0) for r in items)
        summary = dict(zip(fields, key))
        summary.update(photos=len(items), pages=len({r["page_id"] for r in items}),
                       char_errors=sum(r.get("char_errors", 0) for r in items), char_count=chars,
                       word_errors=sum(r.get("word_errors", 0) for r in items), word_count=words)
        summary["cer"] = summary["char_errors"] / chars if chars else None
        summary["wer"] = summary["word_errors"] / words if words else None
        for metric in ("psnr_db", "ssim", "elapsed_ms"):
            values = [r[metric] for r in items if r.get(metric) is not None]
            summary[metric] = float(np.mean(values)) if values else None
        result.append(summary)
    return result


def number(value, percentage=False):
    if value is None:
        return "N/A"
    return f"{value * 100:.2f}%" if percentage else f"{value:.3f}"


def table(rows, fields):
    output = ["<div class='scroll'><table><thead><tr>"]
    output.extend("<th>" + html.escape(key) + "</th>" for key in fields)
    output.append("</tr></thead><tbody>")
    for row in rows:
        output.append("<tr>")
        for key in fields:
            value = row.get(key)
            label = number(value, key in {"cer", "wer"}) if isinstance(value, float) or value is None else str(value)
            output.append("<td>" + html.escape(label) + "</td>")
        output.append("</tr>")
    return "".join(output) + "</tbody></table></div>"


def inline_image(path, width=1440):
    with Image.open(path) as source:
        source = source.convert("RGB")
        source.thumbnail((width, width * 3))
        stream = io.BytesIO()
        source.save(stream, "JPEG", quality=88)
    return "<img loading='lazy' alt='" + html.escape(path.stem) + "' src='data:image/jpeg;base64," + base64.b64encode(stream.getvalue()).decode() + "'>"


def sweep_figure(rows, inputs, split, target):
    cache = Path(".tmp/matplotlib").resolve()
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cache))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    figure, axes = plt.subplots(3, 3, figsize=(14, 11))
    for i, factor in enumerate(("darkness", "coverage", "softness")):
        for method in CORE:
            points = defaultdict(list)
            for row in rows:
                if row["split"] != split or row["kind"] != "synthetic" or row["method"] != method:
                    continue
                record = inputs[row["sample_id"]]
                condition = record["sample_id"].split("-synthetic-", 1)[1]
                if condition == "center" or condition.startswith(factor + "-"):
                    points[record["shadow_spec"][factor]].append(row)
            values = sorted(points)
            summaries = [aggregate(points[v], ("method",))[0] for v in values]
            for j, metric in enumerate(("cer", "psnr_db", "ssim")):
                multiplier = 100 if metric == "cer" else 1
                axes[i, j].plot(values, [r[metric] * multiplier for r in summaries], marker="o", label=method)
                axes[i, j].set_xlabel(factor)
                axes[i, j].set_ylabel({"cer": "CER (%) - lower is better", "psnr_db": "PSNR (dB) - higher is better", "ssim": "SSIM - higher is better"}[metric])
                axes[i, j].grid(alpha=.25)
    axes[0, 0].legend(fontsize=8)
    figure.suptitle(split + ": one-factor synthetic sweeps; shared center; page variants are not independent")
    figure.tight_layout()
    path = target / ("sweeps-" + split + ".png")
    figure.savefig(path, dpi=140)
    plt.close(figure)
    return path


def generate(root):
    root = Path(root).resolve()
    target = root / "report"
    target.mkdir(exist_ok=True)
    rows, evaluations = [], {}
    for split in ("tuning", "test"):
        folder = root / ("eval-" + split)
        value = json.loads((folder / "metrics.json").read_text(encoding="utf-8"))
        evaluations[split] = (folder, value)
        rows.extend(value["rows"])
    context_path = root / "audit/report-context.json"
    context = json.loads(context_path.read_text(encoding="utf-8")) if context_path.exists() else {}
    manifest = load_manifest(root / context.get("manifest_path", "synthetic/records.json"))
    inputs = {r["sample_id"]: r for r in manifest}
    title = context.get("title", "Shadow removal on three handwritten ink pages")
    scope = context.get("scope", "Three clear references, nine shadow photographs and 21 synthetic variants. Two pages were used for tuning and page 3 for testing.")
    limitations = context.get("limitations", "One writer contributed one independent test page, also used in the deblurring pilot. Photographs were taken with a Sony α7C II and Tamron 28–200 lens. Page 1 shadow photos have lower resolution and unknown compression history. The s1/s2/s3 labels describe intended severity. Exposure and white balance differ from the earlier references. Pencil and cross-writer performance remain untested.")
    groups = aggregate(rows, ("split", "kind", "method"))
    by_page = aggregate([r for r in rows if r["kind"] == "real_shadow"], ("split", "page_id", "method"))
    real_rows = [dict(r, condition=inputs[r["sample_id"]].get("condition") or "unspecified",
                     writer=inputs[r["sample_id"]].get("writer") or "unspecified",
                     device_model=inputs[r["sample_id"]].get("device_model") or "unspecified") for r in rows if r["kind"] == "real_shadow"]
    by_capture_condition = aggregate(real_rows, ("split", "condition", "method"))
    by_domain = aggregate(real_rows, ("split", "writer", "device_model", "method"))
    condition_rows = [dict(r, condition=r["sample_id"].split("-synthetic-", 1)[1]) for r in rows if r["kind"] == "synthetic"]
    by_condition = aggregate(condition_rows, ("split", "condition", "method"))
    write_json(target / "summary.json", {"groups": groups, "real_by_page": by_page,
                                         "real_by_condition": by_capture_condition, "real_by_domain": by_domain,
                                         "synthetic_by_condition": by_condition,
                                         "note": "CER/WER from edit counts; variants are not independent pages."})
    content = ["<!doctype html><html lang='en'><meta charset='utf-8'><title>" + html.escape(title) + "</title>",
               "<style>body{font:16px/1.65 system-ui,sans-serif;color:#20313e;background:#f5f7fa;max-width:1320px;margin:32px auto;padding:0 20px}h1,h2,h3{line-height:1.3}section{background:white;padding:22px;margin:20px 0;border-radius:12px}table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:8px 12px;border-bottom:1px solid #dce3ea;text-align:left;white-space:nowrap}th{background:#edf3f7}.scroll{overflow:auto}img{width:100%;height:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px}details{margin:16px 0}.note{border-left:4px solid #367f9c;padding-left:16px}a{color:#236d94}</style>",
               "<h1>" + html.escape(title) + "</h1>",
               "<p class='note'>" + html.escape(scope) + " All real shadow captures are shown below. Parameters were fixed before testing.</p>",
               "<section><h2>Metrics and scope</h2><p>CER and WER pool edit counts over reference characters and words. Lower values are better. PSNR and SSIM use paired synthetic inputs. Each method uses the same line boxes reviewed on the input photograph. Timings cover restoration only and exclude model loading and OCR. Each timing was measured once.</p>",
               "<p>" + html.escape(limitations) + "</p></section>"]
    titles = context.get("split_titles", {"test": "Held-out test (page 3)", "tuning": "Tuning and ablations (pages 1–2)"})
    for split, title in (("test", titles["test"]), ("tuning", titles["tuning"])):
        content.append("<section><h2>" + title + "</h2>")
        for kind, subtitle in (("real_shadow", "Real shadows"), ("synthetic", "Synthetic shadows"), ("clear", "Clear reference controls")):
            content.append("<h3>" + subtitle + "</h3>")
            selected_groups = [r for r in groups if r["split"] == split and r["kind"] == kind]
            content.append(table([r for r in selected_groups if r["method"] in CORE],
                                 ("method", "pages", "photos", "cer", "wer", "psnr_db", "ssim", "elapsed_ms")))
            ablations = [r for r in selected_groups if r["method"] not in CORE]
            if ablations:
                content.append("<details><summary>Prespecified ablation comparisons</summary>" +
                               table(ablations, ("method", "pages", "photos", "cer", "wer", "psnr_db", "ssim")) + "</details>")
        content.append("</section>")
    content.append("<section><h2>Real shadows by page</h2>")
    content.append(table(by_page, ("split", "page_id", "method", "photos", "cer", "wer")))
    content.append("</section>")
    content.append("<section><h2>Real shadows by capture condition</h2>" + table([r for r in by_capture_condition if r["method"] in CORE],
                   ("split", "condition", "method", "pages", "photos", "cer", "wer")) + "</section>")
    content.append("<section><h2>Real shadows by writer and device</h2>" + table([r for r in by_domain if r["method"] in CORE],
                   ("split", "writer", "device_model", "method", "pages", "photos", "cer", "wer")) + "</section>")
    for split in ("test", "tuning"):
        content.append("<section><h2>" + split + " synthetic one-factor sweeps</h2>" + inline_image(sweep_figure(rows, inputs, split, target)) + "</section>")
    config = ShadowConfig(**evaluations["test"][1]["provenance"]["config"])
    for record in (r for r in manifest if r["kind"] == "real_shadow"):
        sample = record["sample_id"]
        folder, _ = evaluations[record["split"]]
        items = [r for r in rows if r["sample_id"] == sample and r["method"] in CORE]
        content.append("<section><h2>" + html.escape(sample) + " · " + record["split"] + "</h2>")
        content.append(table(items, ("method", "cer", "wer", "char_errors", "char_count")))
        panels = []
        for method in CORE:
            source = Image.open(folder / "restored" / sample / (method + ".png")).convert("RGB")
            bottom = min(source.height, max(b[3] for b in record["line_boxes"]) + 35)
            source = source.crop((0, 0, source.width, bottom))
            source.thumbnail((640, 650))
            panels.append((method, source))
        row_height = max(panel.height for _, panel in panels) + 40
        board = Image.new("RGB", (1280, row_height * 2), "#edf1f4")
        draw = ImageDraw.Draw(board)
        for index, (method, panel) in enumerate(panels):
            x, y = (index % 2) * 640, (index // 2) * row_height
            draw.text((x + 12, y + 8), method, fill="black")
            board.paste(panel, (x + (640 - panel.width) // 2, y + 32))
        comparison = target / (sample + ".jpg")
        board.save(comparison, quality=91)
        content.append(inline_image(comparison))
        image = read_image(record["input"])
        # Choose a diagnostic line from the raw input, independent of restoration/OCR outcomes.
        dark_line = min(range(len(record["line_boxes"])),
                        key=lambda index: float(image[record["line_boxes"][index][1]:record["line_boxes"][index][3],
                                                      record["line_boxes"][index][0]:record["line_boxes"][index][2]].mean()))
        box = record["line_boxes"][dark_line]
        line_panels = []
        for method in CORE:
            with Image.open(folder / "restored" / sample / (method + ".png")) as restored:
                patch = restored.convert("RGB").crop(tuple(box))
                patch = patch.resize((1280, round(patch.height * 1280 / patch.width)), Image.Resampling.LANCZOS)
            line_panels.append((method, patch))
        line_height = max(patch.height for _, patch in line_panels) + 32
        line_board = Image.new("RGB", (1280, line_height * len(CORE)), "#edf1f4")
        line_draw = ImageDraw.Draw(line_board)
        for index, (method, patch) in enumerate(line_panels):
            line_draw.text((10, index * line_height + 5), method, fill="black")
            line_board.paste(patch, (0, index * line_height + 26))
        line_path = target / (sample + "-dark-line.jpg")
        line_board.save(line_path, quality=95)
        content.append("<details><summary>Darkest input line (line " + str(dark_line + 1) + ")</summary>")
        content.append("<p>The input determines the line with the lowest mean intensity. All four crops use identical coordinates. These are visual diagnostics.</p>" + inline_image(line_path) + "</details>")
        _, artifacts = ShadowModule(config).run_with_artifacts(image)
        artifact_folder = target / "diagnostics" / sample
        diagnostic_images = []
        for name in ("background", "text_mask", "gain"):
            if name not in artifacts:
                continue
            array = artifacts[name]
            if name == "gain":
                artifact_folder.mkdir(parents=True, exist_ok=True)
                np.save(artifact_folder / "gain.npy", array)
                array = array / max(1, float(np.max(array)))
            artifact_path = artifact_folder / (name + ".png")
            write_image(artifact_path, np.clip(array, 0, 1).astype(np.float32))
            diagnostic_images.append((name, artifact_path))
        content.append("<details><summary>Stroke-aware diagnostics: background, text mask and relative gain</summary>")
        for name, path in diagnostic_images:
            content.append("<h3>" + name + "</h3>" + inline_image(path, width=640))
        content.append("<p>The display normalizes gain by the maximum for this image. The original array is gain.npy in the sample diagnostics directory.</p></details>")
        content.append("<details><summary>Line recognition: transcript and four methods</summary>")
        content.append("<pre>" + html.escape("REFERENCE\n" + "\n".join(record["lines"])) + "</pre>")
        for method in CORE:
            value = json.loads((folder / "restored" / sample / (method + ".json")).read_text(encoding="utf-8"))
            content.append("<h3>" + LABELS[method] + "</h3><pre>" + html.escape("\n".join(value["predicted_lines"] or [])) + "</pre>")
        content.append("</details></section>")
    for split in ("test", "tuning"):
        folder, _ = evaluations[split]
        for kind in ("real_shadow", "synthetic"):
            path = folder / ("metrics_" + kind + ".png")
            if path.exists():
                content.append("<section><h2>" + split + " · " + kind + "</h2>" + inline_image(path) + "</section>")
    protocol = root / "audit/protocol-before-evaluation.json"
    if protocol.exists():
        content.append("<section><details><summary>Protocol recorded before evaluation</summary><pre>" + html.escape(protocol.read_text(encoding="utf-8")) + "</pre></details></section>")
    for split, (_, value) in evaluations.items():
        content.append("<section><details><summary>" + split + " · Model, configuration and provenance</summary><pre>" + html.escape(json.dumps(value["provenance"], ensure_ascii=False, indent=2)) + "</pre></details></section>")
    content.append("</html>")
    (target / "REPORT.html").write_text("\n".join(content), encoding="utf-8")
    return target / "REPORT.html"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    print(generate(parser.parse_args().root))
