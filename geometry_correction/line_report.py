"""Chinese offline report and matched crop sheets for the frozen line study."""

import argparse
import html
import json
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageFont

GEOMETRIES = ("raw", "v1", "v2")
PROTOCOLS = ("prepared_bbox", "prepared_isolated", "native_bbox", "native_isolated")
LABELS = {"raw": "原始页", "v1": "V1 页变换", "v2": "V2 页变换",
          "prepared_bbox": "1280 网格 · 行框", "prepared_isolated": "1280 网格 · 行隔离",
          "native_bbox": "原始像素采样 · 行框", "native_isolated": "原始像素采样 · 行隔离"}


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
    error = f'<br><span class="bad">提取失败：{esc(record.get("error", "未知"))}</span>' if record["status"] == "error" else ""
    return (f'<strong>{percent(record["cer"])}</strong> / {percent(record["wer"])}'
            f'<small>可用行 {available}/{len(record["reference"])}；字符错误 '
            f'{record["char_errors"]}/{record["char_count"]}</small>{error}')


def summary_table(summary, subset):
    selected = {(r["protocol"], r["geometry"]): r for r in summary if r["subset"] == subset}
    parts = ['<table class="scores"><thead><tr><th>相同行处理协议</th>']
    parts += [f'<th>{esc(LABELS[g])}<small>CER / WER</small></th>' for g in GEOMETRIES]
    parts.append('</tr></thead><tbody>')
    for protocol in PROTOCOLS:
        parts.append(f'<tr><th>{esc(LABELS[protocol])}</th>')
        for geometry in GEOMETRIES:
            r = selected[(protocol, geometry)]
            parts.append(f'<td><strong>{percent(r["cer"])}</strong> / {percent(r["wer"])}'
                         f'<small>可用行 {r["available_lines"]}/{r["annotated_lines"]}；'
                         f'字符错误 {r["char_errors"]}/{r["char_count"]}；提取失败 {r["extraction_errors"]}</small></td>')
        parts.append('</tr>')
    parts.append('</tbody></table>')
    return ''.join(parts)


def line_comparison(study, records, audits, evaluation):
    parts = ['<div class="scroll"><table class="lines"><thead><tr><th>固定物理行</th>']
    parts += [f'<th>{esc(LABELS[g])}</th>' for g in GEOMETRIES]
    parts.append('</tr></thead><tbody>')
    for i, reference in enumerate(records[0]["reference"]):
        parts.append(f'<tr class="reference"><th>第 {i + 1} 行</th><td colspan="3"><b>固定参照：</b>{esc(reference)}</td></tr><tr><th>图像 / 预测</th>')
        for record, audit in zip(records, audits):
            path = crop_path(study, record["crop_paths"][i], evaluation)
            if path is None:
                image = '<p class="bad">缺失裁图；空预测仍计入分母</p>'
            else:
                url = href(study, path)
                image = f'<a href="{url}" target="_blank" rel="noopener"><img loading="lazy" src="{url}" alt="第 {i + 1} 行 {esc(record["geometry"])}；点击原尺寸"></a>'
            prediction = record["prediction"][i]
            hints = []
            if i in record["missing_line_indices"]:
                hints.append("缺失行")
            if audit is not None:
                info = next((r for r in audit.get("lines", []) if r["line_index"] == i), {})
                hints.append("有对比度支持" if info.get("has_support") else "未检测到行对比度支持")
                crossings = info.get("seam_intersection_components", [])
                if crossings:
                    hints.append(f"跨缝部件提示 {len(crossings)} 个")
            parts.append(f'<td>{image}<p class="prediction"><b>预测：</b>{esc(prediction) if prediction else "（空）"}</p>'
                         f'<small>{esc("；".join(hints))}</small></td>')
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
    parts = ['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">',
             '<title>行隔离与原始像素采样 · 匹配对照</title>', f'<style>{STYLE}</style><main>',
             '<h1>行隔离与原始像素采样：匹配对照</h1>',
             f'<p class="notice">{len(samples)} 张已有照片，{line_count} 个固定物理行；其中 {tilt_count} 张为完整倾斜页。'
             '全部样本已在开发中见过；原 tuning/test 标记仅保留来源，不构成新的盲测或独立验证。每张照片、每种行处理协议都并列比较原始页、V1、V2。</p>',
             '<p>页变换、原图、人工行数与顺序、四点引导框、参照转录和本地 TrOCR 保持固定；不重跑页面检测，不按预测修改文字或像素。'
             '行隔离由图像中的局部行密度与空白缝决定，并审计跨缝连通部件；它依赖人工引导框，不能称为自动整页行检测。没有逐行单应变换或旋转。</p>',
             '<p>1280 网格使用原有准备图和已保存页结果；原始像素分支把原图到页、统一密度与正文平移合成一次双三次采样。'
             '<b>原始像素分支包含采样、分辨率，以及由图像派生的隔离掩码变化，不是纯插值算法对照。</b>同一协议内的原始页 / V1 / V2 才是页 Geometry 的匹配比较。</p>',
             '<p>主指标将文字转为小写、去标点、合并空白；逐物理行累加编辑数，再除以固定参照总字符或总词数。缺失行保留完整参照并给空预测；'
             '<b>CER 可以超过 100%，不截断，也不删除难行。</b>历史行框缓存仅以相同 RGB 尺寸和字节哈希复用，不按参照文本取缓存。'
             f'本次可复核的历史 bbox 预测记录为 {len(replay)} 条，均逐行完全重放。</p>',
             '<p class="muted">文件与协议：'
             f'<a href="manifest.json">固定清单</a> · <a href="{href(study, evaluation / "run.json")}">运行、模型与源文件哈希</a> · '
             f'<a href="{href(study, evaluation / "plan.json")}">裁图计划</a> · <a href="{href(study, evaluation / "results.json")}">完整结果与预测</a>。'
             '<a href="verification.json">冻结与复核记录</a> · <a href="REPRODUCE.txt">复现说明</a>。'
             f'识别器：{esc(run.get("ocr", {}).get("model", "以运行记录为准"))}；'
             f'{esc(run.get("ocr", {}).get("device", ""))}；贪心生成，固定本地权重。</p>',
             '<h2>汇总：全部已有照片</h2><p>粗体为 CER，其后为 WER；字符错误数与固定分母同时显示。可用行只表示裁图/对比度支持，不能证明所有笔画完整保留。</p>',
             summary_table(data["summary"], "all11"),
             '<h2>汇总：五张完整倾斜页</h2>', summary_table(data["summary"], "five_tilts"),
             '<h2>隔离支持与跨缝部件审计</h2>',
             '<p class="warning">部件跨越隔离缝是审计提示。整体转移的小部件仍可能误归属；未整体转移的大部件或多行部件可能继续混行。'
             '“有对比度支持”只表示图像中有响应，不是人工确认的识别正确率或笔画完整率。以下计数分别按每个协议与页变换统计，不代表独立样本数。</p>',
             '<table class="audit"><thead><tr><th>协议 / 页变换</th><th>有对比度支持行 / 固定行</th><th>跨缝部件</th><th>整体转移部件</th><th>未整体转移的跨缝部件</th><th>缺失预测行</th></tr></thead><tbody>']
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
    parts.append('</tbody></table><h2>每张照片：数值与逐行图像</h2><p>每种协议的联系表按同一物理行对齐三种页变换。联系表仅为显示而等比例缩放，较小裁图会放大；不改变 OCR 输入。点击联系表可看完整大图；展开逐行比较后，点击任一裁图可打开原尺寸文件。</p><nav class="nav">')
    parts += [f'<a href="#{esc(sample)}">{esc(sample)}</a>' for sample in samples]
    parts.append('</nav>')
    for sample in samples:
        base = indexed[(sample, PROTOCOLS[0], GEOMETRIES[0])]
        parts.append(f'<details id="{esc(sample)}"><summary>{esc(sample)} · {esc(base["capture_condition"])} · {len(base["reference"])} 个固定行</summary>')
        parts.append('<table class="scores"><thead><tr><th>协议</th>')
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
            parts.append(f'<h3>{esc(LABELS[protocol])}</h3><p><a href="{sheet}" target="_blank" rel="noopener">打开完整三列联系表</a></p>'
                         f'<a href="{sheet}" target="_blank" rel="noopener"><img class="sheet" loading="lazy" src="{sheet}" alt="{esc(sample)} {esc(protocol)} 原始页 V1 V2 按物理行对齐"></a>')
            if protocol.startswith("native"):
                sampling = records[0].get("sampling", {})
                if sampling:
                    parts.append(f'<small>统一密度：{esc(sampling.get("density_used"))}×；采样密度上限截断：{esc(sampling.get("density_capped"))}。此分支包含采样与分辨率变化。</small>')
            if protocol.endswith("isolated"):
                notices = []
                for record, audit in zip(records, group_audits):
                    if audit is None:
                        notices.append(f'{LABELS[record["geometry"]]}：提取失败，诊断缺失')
                    else:
                        notices.append(f'{LABELS[record["geometry"]]}：支持 {audit.get("supported_line_count", 0)}/{len(record["reference"])} 行，跨缝 {len(audit.get("seam_intersection_components", []))} 个，未整体转移 {audit.get("unreassigned_crossing_component_count", 0)} 个')
                parts.append(f'<p class="muted">{esc("；".join(notices))}</p>')
            parts.append('<details class="protocol"><summary>展开逐行：固定参照、原尺寸裁图与完整预测</summary>')
            parts.append(line_comparison(study, records, group_audits, evaluation))
            parts.append('</details>')
        parts.append('</details>')
    initial_results = study / "evaluation" / "results.json"
    if evaluation != study / "evaluation" and initial_results.is_file():
        initial = json.loads(initial_results.read_text())
        parts.append('<h2>保留的初始试验与视觉失败</h2><details><summary>展开初始全部结果、失败原因与原始裁图</summary>'
                     '<p class="warning">初版图像隔离在 g01 短末行处产生不存在的行密度脊，导致相邻行的 “were” / “saved” 实际丢字，原始像素网格会放大此问题。'
                     '<b>低 CER 不能证明笔画或单词完整保留。</b>随后增加固定的图像支持范围保护，并对全部协议与页变换重跑；'
                     '没有按 OCR 参照文字修补像素。该修正仍是已见样本上的开发，不能当作新盲测。</p>'
                     '<p>初始全部数字、冻结源文件和负例裁图均保留；主表只使用所选最终评估目录，不把初版与修正版的单项最好结果拼接。</p>'
                     '<p><a href="evaluation/results.json">初始完整结果</a> · <a href="evaluation/plan.json">初始全部裁图路径</a> · '
                     '<a href="evaluation/run.json">初始冻结源文件哈希与模型记录</a> · '
                     '<a href="evaluation/frozen-source/geometry_correction/line_extraction.py">初始隔离源文件</a></p>'
                     '<h3>初始：全部已有照片</h3>')
        parts.append(summary_table(initial["summary"], "all11"))
        parts.append('<h3>初始：五张完整倾斜页</h3>')
        parts.append(summary_table(initial["summary"], "five_tilts"))
        parts.append('<p>初始三列联系表（含失败裁图）：</p><nav class="nav">')
        for sample in samples:
            for protocol in PROTOCOLS:
                path = study / "contact-sheets-initial" / f"{sample}--{protocol}.png"
                if path.is_file():
                    parts.append(f'<a href="{href(study, path)}">{esc(sample)} · {esc(LABELS[protocol])}</a>')
        parts.append('</nav></details>')
    parts.append('<p class="muted">报告由已完成结果直接生成；所有裁图、联系表和审计记录均以相对路径引用，可离线查看。未重新执行识别或页面检测。</p></main></html>')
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
