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
LABELS = {"none": "原图", "fixed": "固定窗口", "stroke_aware": "笔画保护改进版", "docres": "DocRes"}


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
    title = context.get("title", "去阴影：三页墨水笔先导实验")
    scope = context.get("scope", "3 张清晰参考、9 张真实阴影照片、21 张合成阴影图。前两页调参，第 3 页留出测试。")
    limitations = context.get("limitations", "仅 1 位作者、1 张独立留出页面，且该页曾用于去模糊先导实验。拍摄设备为 Sony α7C II + Tamron 28–200；不据此宣称手机、铅笔或跨作者泛化。第 1 页阴影图尺寸较小，压缩历史未知。s1/s2/s3 为拍摄意图标签，不保证实测暗度递增。曝光与白平衡也与旧参考不同。")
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
    content = ["<!doctype html><html lang='zh-CN'><meta charset='utf-8'><title>" + html.escape(title) + "</title>",
               "<style>body{font:16px/1.65 system-ui,sans-serif;color:#20313e;background:#f5f7fa;max-width:1320px;margin:32px auto;padding:0 20px}h1,h2,h3{line-height:1.3}section{background:white;padding:22px;margin:20px 0;border-radius:12px}table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:8px 12px;border-bottom:1px solid #dce3ea;text-align:left;white-space:nowrap}th{background:#edf3f7}.scroll{overflow:auto}img{width:100%;height:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px}details{margin:16px 0}.note{border-left:4px solid #367f9c;padding-left:16px}a{color:#236d94}</style>",
               "<h1>" + html.escape(title) + "</h1>",
               "<p class='note'>" + html.escape(scope) + "所有真实照片都在下面展示；测试结果不用于重新选参。</p>",
               "<section><h2>阅读口径</h2><p>CER/WER 越低越好，按编辑错误总数汇总。真实图未配准，PSNR/SSIM 留空；合成图严格配对计算。行框经原图目视检查并固定，因此这是修复方法配合审核行框的评测，不是完全自动切行成绩。耗时只含修复步骤，不含 OCR 与模型加载，未做独立计时重复实验。</p>",
               "<p>" + html.escape(limitations) + "</p></section>"]
    titles = context.get("split_titles", {"test": "留出测试：第 3 页", "tuning": "调参集与消融：前两页"})
    for split, title in (("test", titles["test"]), ("tuning", titles["tuning"])):
        content.append("<section><h2>" + title + "</h2>")
        for kind, subtitle in (("real_shadow", "真实阴影"), ("synthetic", "合成阴影"), ("clear", "清晰参考上的误处理检查")):
            content.append("<h3>" + subtitle + "</h3>")
            selected_groups = [r for r in groups if r["split"] == split and r["kind"] == kind]
            content.append(table([r for r in selected_groups if r["method"] in CORE],
                                 ("method", "pages", "photos", "cer", "wer", "psnr_db", "ssim", "elapsed_ms")))
            ablations = [r for r in selected_groups if r["method"] not in CORE]
            if ablations:
                content.append("<details><summary>预先声明的消融对照（不根据测试结果回调参数）</summary>" +
                               table(ablations, ("method", "pages", "photos", "cer", "wer", "psnr_db", "ssim")) + "</details>")
        content.append("</section>")
    content.append("<section><h2>真实阴影：逐页汇总</h2>")
    content.append(table(by_page, ("split", "page_id", "method", "photos", "cer", "wer")))
    content.append("</section>")
    content.append("<section><h2>真实图：按拍摄条件</h2>" + table([r for r in by_capture_condition if r["method"] in CORE],
                   ("split", "condition", "method", "pages", "photos", "cer", "wer")) + "</section>")
    content.append("<section><h2>真实图：作者与手机组合</h2>" + table([r for r in by_domain if r["method"] in CORE],
                   ("split", "writer", "device_model", "method", "pages", "photos", "cer", "wer")) + "</section>")
    for split in ("test", "tuning"):
        content.append("<section><h2>" + split + "：合成阴影单因素扫描</h2>" + inline_image(sweep_figure(rows, inputs, split, target)) + "</section>")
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
        content.append("<details><summary>暗区文字局部：原图均值最低的第 " + str(dark_line + 1) + " 行</summary>")
        content.append("<p>仅由原图选择位置，四种方法使用相同坐标；此图用于目视诊断，不是额外的笔画保留真值指标。</p>" + inline_image(line_path) + "</details>")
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
        content.append("<details><summary>改进版诊断：背景、文字遮罩、相对增益</summary>")
        for name, path in diagnostic_images:
            content.append("<h3>" + name + "</h3>" + inline_image(path, width=640))
        content.append("<p>增益预览按本图最大值归一化；原始数值保存在 diagnostics 中的 gain.npy。</p></details>")
        content.append("<details><summary>逐行 OCR：参考与四种方法</summary>")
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
        content.append("<section><details><summary>评测前记录的实验协议</summary><pre>" + html.escape(protocol.read_text(encoding="utf-8")) + "</pre></details></section>")
    for split, (_, value) in evaluations.items():
        content.append("<section><details><summary>" + split + " · 模型、配置与来源记录</summary><pre>" + html.escape(json.dumps(value["provenance"], ensure_ascii=False, indent=2)) + "</pre></details></section>")
    content.append("</html>")
    (target / "REPORT.html").write_text("\n".join(content), encoding="utf-8")
    return target / "REPORT.html"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    print(generate(parser.parse_args().root))
