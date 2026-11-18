"""Offline figures and HTML generated solely from saved evaluation outputs."""

import base64
import html
import json
import os
from pathlib import Path

import numpy as np

from framework.io import write_json


def generate_report(output):
    cache = Path(".tmp/matplotlib").resolve()
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cache))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    output = Path(output).resolve()
    value = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
    rows = value["rows"]
    method_order = value["provenance"]["methods"]
    groups = sorted({(r["kind"], r["method"]) for r in rows}, key=lambda pair: (pair[0], method_order.index(pair[1])))
    summary = []
    for kind, method in groups:
        items = [r for r in rows if r["kind"] == kind and r["method"] == method]
        def average(key):
            values = [r[key] for r in items if r.get(key) is not None]
            return float(np.mean(values)) if values else None
        chars = sum(r.get("char_count", 0) for r in items)
        words = sum(r.get("word_count", 0) for r in items)
        summary.append({"kind": kind, "method": method, "photos": len(items),
                        "pages": len({r["page_id"] for r in items}),
                        "cer": sum(r.get("char_errors", 0) for r in items) / chars if chars else None,
                        "wer": sum(r.get("word_errors", 0) for r in items) / words if words else None,
                        "psnr_db": average("psnr_db"), "ssim": average("ssim")})
    write_json(output / "summary.json", {"groups": summary, "provenance": value["provenance"]})
    images = []
    for kind in sorted({r["kind"] for r in rows}):
        items = [r for r in summary if r["kind"] == kind]
        measures = [k for k in ("cer", "wer", "psnr_db", "ssim") if any(r[k] is not None for r in items)]
        if not measures:
            continue
        fig, axes = plt.subplots(1, len(measures), figsize=(max(6, 4 * len(measures)), 4.6), squeeze=False)
        for ax, key in zip(axes[0], measures):
            available = [r for r in items if r[key] is not None]
            multiplier = 100 if key in {"cer", "wer"} else 1
            ax.bar([r["method"] for r in available], [r[key] * multiplier for r in available], color="#357b9b")
            label = {"psnr_db": "PSNR (dB)", "ssim": "SSIM", "cer": "CER", "wer": "WER"}[key]
            ax.set_title(label + (" (%) - lower is better" if multiplier == 100 else " - higher is better"))
            ax.tick_params(axis="x", labelrotation=40, labelsize=8)
            ax.grid(axis="y", alpha=.2)
        fig.suptitle(f"{kind}: {items[0]['pages']} page(s), {items[0]['photos']} captures per method")
        fig.tight_layout()
        target = output / ("metrics_" + kind + ".png")
        fig.savefig(target, dpi=150)
        plt.close(fig)
        images.append(target)
    methods = value["provenance"]["methods"]
    samples = list(dict.fromkeys(r["sample_id"] for r in rows if r["kind"] != "clear"))[:2]
    if samples:
        fig, axes = plt.subplots(len(samples), len(methods), figsize=(3.2 * len(methods), 3.2 * len(samples)), squeeze=False)
        for i, sample in enumerate(samples):
            for j, method in enumerate(methods):
                axes[i, j].imshow(plt.imread(output / "restored" / sample / (method + ".png")))
                axes[i, j].set_title(method)
                axes[i, j].axis("off")
        fig.tight_layout()
        target = output / "comparison.png"
        fig.savefig(target, dpi=140)
        plt.close(fig)
        images.append(target)
    keys = ["kind", "method", "pages", "photos", "cer", "wer", "psnr_db", "ssim"]
    markdown = ["# Shadow removal evaluation", "", "Saved-result report. Scope and selection policy are recorded below.", "",
                "| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
    for row in summary:
        markdown.append("| " + " | ".join("N/A" if row[k] is None else f"{row[k]:.4f}" if isinstance(row[k], float)
                                         else str(row[k]) for k in keys) + " |")
    markdown += ["", "CER/WER above are fractions, aggregated from edit counts. Real unaligned pixel metrics are excluded.",
                 "Repeated variants of a page are not independent pages. Synthetic results do not validate real shadows.", "",
                 "## Protocol", "", "```json", json.dumps(value["provenance"], ensure_ascii=False, indent=2), "```"]
    (output / "REPORT.md").write_text("\n".join(markdown) + "\n", encoding="utf-8")
    figures = "".join('<img alt="Evaluation figure" src="data:image/png;base64,' + base64.b64encode(p.read_bytes()).decode() + '">' for p in images)
    table = "<table><thead><tr>" + "".join("<th>" + k + "</th>" for k in keys) + "</tr></thead><tbody>"
    for row in summary:
        cells = ["N/A" if row[k] is None else f"{row[k]:.4f}" if isinstance(row[k], float) else str(row[k]) for k in keys]
        table += "<tr>" + "".join("<td>" + html.escape(cell) + "</td>" for cell in cells) + "</tr>"
    table += "</tbody></table>"
    document = '<!doctype html><meta charset="utf-8"><title>Shadow removal study</title><style>body{font:16px system-ui;margin:32px auto;max-width:1200px;padding:0 20px;background:#f8fafb;color:#172c38}img{width:100%;background:white;margin:12px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}table{border-collapse:collapse;width:100%;background:white}th,td{padding:9px;border-bottom:1px solid #ddd;text-align:left}details{margin:24px 0}</style><h1>Shadow removal study</h1>'
    document += "<p>Saved results. Compare real and synthetic groups separately; missing metrics are not zero.</p>" + table + figures
    document += "<p>Table CER/WER are fractions aggregated from edit counts. Variants of a page are not independent pages. Synthetic results do not validate real shadows.</p>"
    document += "<details><summary>Reproduction protocol</summary><pre>" + html.escape(json.dumps(value["provenance"], ensure_ascii=False, indent=2)) + "</pre></details>"
    (output / "REPORT.html").write_text(document, encoding="utf-8")
    return output / "REPORT.html"
