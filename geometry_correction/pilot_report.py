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
LABELS = {"none": "原图 / 不处理", "contour": "轮廓基础版", "confidence_guided": "置信度改进版", "no_fallback": "关闭回退消融"}
V2_LABELS = {**LABELS, "confidence_guided": "置信度法（v2 含区域候选）",
             "no_fallback": "仅关闭 Hough 回退（区域候选保留）"}
STATUS = {"identity": "原样保留", "rectified": "执行变换", "skipped": "可靠性不足，跳过", "error": "处理失败"}
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\Z")


def _read_json(path):
    def invalid_constant(value):
        raise ValueError(f"Non-finite JSON number {value} in {path}")
    return json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=invalid_constant)


def _escape(value):
    return html.escape(str(value), quote=True)


def _number(value, digits=2, percent=False):
    if value is None:
        return "不可用"
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"Expected a finite metric, received {value!r}")
    return f"{value * 100 if percent else value:.{digits}f}" + ("%" if percent else "")


def _fraction(numerator, denominator):
    if numerator is None or denominator is None:
        return "不可用"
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
        populations.append(("全部完整页主输入", old, new))
        main = {**manifests["tuning"], **manifests["test"]}
        tilted = {sid for sid, row in main.items() if row.get("capture_condition") in {"tilt_medium", "tilt_strong"}}
        populations.append((f"中/强透视主子集（{len(tilted)} 张）",
                            [row for row in old if row["sample_id"] in tilted],
                            [row for row in new if row["sample_id"] in tilted]))
    labels = {"tuning": "原 g01/g02 组", "test": "原 g03 组",
              "challenges-tuning": "原 g01/g02 困难挑战（单列）", "challenges-test": "原 g03 困难挑战（单列）"}
    populations.extend((labels[name], *pair) for name, pair in pairs.items())
    body = ['<section class="group"><h2>v1 → v2 配对开发比较</h2><p>以下数字由两版已保存的逐图记录重新汇总；箭头表示 v1 → v2。主结果与困难挑战分别计算，CER/WER 按编辑错误总数和固定参考总数加权。执行变换增加本身不代表 OCR 改善。</p>']
    if not populations:
        return "".join(body) + '<p class="muted">配对结果尚未完整保存，不推断前后收益。</p></section>'
    body.append('<div class="scroll"><table><thead><tr><th>范围</th><th>方法</th><th>输入数</th><th>执行变换/输入</th><th>跳过</th><th>失败</th><th>CER</th><th>WER</th><th>字符错误/总数</th><th>词错误/总数</th><th>可用行框/总数</th></tr></thead><tbody>')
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
        return '<p class="muted">图像不可用</p>'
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
            rows.append(f'<tr><th>{labels[method]}</th><td colspan="11">未保存该方法结果</td></tr>')
            continue
        timings = [row["elapsed_ms"] for row in group["records"] if row["method"] == method and row.get("elapsed_ms") is not None]
        average = statistics.mean(timings) if timings else None
        corner = _number(item.get("mean_corner_error_successes_only"), percent=True)
        if item.get("corner_error_sample_count"):
            corner += f"（{item['corner_error_sample_count']}张）"
        available = _fraction(item.get("retained_line_count"), item.get("annotated_line_count"))
        if item.get("line_crop_availability") is not None:
            available += " · " + _number(item["line_crop_availability"], percent=True)
        cells = [labels[method], item.get("inputs", "不可用"), _number(item.get("cer"), percent=True),
                 _number(item.get("wer"), percent=True), _fraction(item.get("char_errors"), item.get("char_count")),
                 _fraction(item.get("word_errors"), item.get("word_count")), item.get("rectified", "不可用"),
                 item.get("skipped", "不可用"), item.get("errors", "不可用"), corner, available, _number(average)]
        rows.append("<tr>" + "".join(f"<td>{_escape(cell)}</td>" for cell in cells) + "</tr>")
    headings = ["方法", "输入数", "CER", "WER", "字符错误/总数", "词错误/总数", "执行变换", "跳过", "失败", "角点误差/对角线", "行框裁剪可用", "平均模块耗时 ms"]
    return '<div class="scroll"><table><thead><tr>' + "".join(f"<th>{x}</th>" for x in headings) + "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"


def _ocr_table(directory, row):
    path = directory / "ocr.json"
    if not path.exists():
        return '<p class="muted">未保存逐行 OCR；本项不可用。</p>'
    value = _read_json(path)
    if not isinstance(value, dict):
        raise ValueError(f"OCR record must be an object: {path}")
    refs, preds = value.get("reference"), value.get("prediction")
    if not isinstance(refs, list) or not isinstance(preds, list) or len(refs) != len(preds) or not all(isinstance(x, str) for x in refs + preds):
        raise ValueError(f"Invalid line OCR schema: {path}")
    missing = set(row.get("missing_line_indices", []))
    result = ['<details><summary>逐行原始真值与预测（保留大小写、标点）</summary><div class="scroll"><table><tr><th>行</th><th>真值</th><th>预测</th></tr>']
    for index, (ref, pred) in enumerate(zip(refs, preds)):
        prediction = _escape(pred) if pred else '<span class="bad">空预测</span>'
        note = " · 行框不可用" if index in missing else ""
        result.append(f"<tr><td>{index + 1}{note}</td><td>{_escape(ref)}</td><td>{prediction}</td></tr>")
    result.append("</table></div></details>")
    return "".join(result)


def _sample(group, sample_id):
    labels = group.get("labels", LABELS)
    lookup = {row["method"]: row for row in group["records"] if row["sample_id"] == sample_id}
    annotation = group["manifest"].get(sample_id, {})
    condition = annotation.get("capture_condition") or annotation.get("planned_condition") or "未标注条件"
    body = [f'<article><h3>{_escape(sample_id)}</h3><p class="muted">{_escape(condition)}</p>']
    if annotation.get("qc_note"):
        body.append(f'<p>{_escape(annotation["qc_note"])}</p>')
    refs = annotation.get("lines")
    if isinstance(refs, list) and all(isinstance(x, str) for x in refs):
        body.append('<details><summary>已审核的实际逐行转录</summary><ol class="transcript">' + "".join(f"<li>{_escape(line)}</li>" for line in refs) + "</ol></details>")
    body.append('<div class="methods">')
    for method in METHODS:
        row = lookup.get(method)
        body.append(f'<section class="method"><h4>{labels[method]}</h4>')
        if row is None:
            body.append('<p class="muted">未保存该方法结果</p></section>')
            continue
        directory = group["directory"] / sample_id / method
        status = STATUS[row["status"]]
        available = _fraction(row.get("retained_line_count"), row.get("annotated_line_count"))
        body.append(f'<p><strong>{status}</strong> · CER {_number(row.get("cer"), percent=True)} · WER {_number(row.get("wer"), percent=True)}<br>行框可用 {available} · 模块 {_number(row.get("elapsed_ms"))} ms</p>')
        if row.get("error"):
            body.append(f'<p class="bad">{_escape(row["error"])}</p>')
        body.append(_picture(directory / "restored.png", sample_id + " " + labels[method] + " 输出"))
        if method != "none":
            body.append('<details><summary>候选边界叠加与置信度诊断</summary>')
            body.append(_picture(directory / "overlay.png", sample_id + " " + labels[method] + " 边界"))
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
    population = (f'{len(pages)} 个图案来源/控制标识（不等于独立手写页面）' if group["directory"].parent.name == "numerical"
                  else f'{len(pages)} 张独立页面')
    result = [f'<section class="group"><h2>{_escape(group["title"])}</h2><p>{population}，{len(samples)} 张输入照片/图案，{len(group["records"])} 条方法结果。页面：{_escape(", ".join(pages))}。</p>', _summary(group)]
    result.append('<details><summary>本组运行配置与模型记录</summary><pre>' + _escape(json.dumps(group["run"], ensure_ascii=False, indent=2)) + '</pre></details>')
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
    specifications = [("tuning", "开发集：冻结前检查与调参依据", tuning), ("test", "留出测试：g03 四种拍摄变体", test),
                      ("challenges-tuning", "开发页困难挑战（单列，不混入主结果）", challenges),
                      ("challenges-test", "测试页困难挑战（单列，不混入主结果）", challenges),
                      ("numerical/evaluation", "人工图案数值检查（非真实手写效果）", {})]
    if exploratory:
        specifications = [("tuning", "原 g01/g02 组：已见数据开发结果", tuning),
                          ("test", "原 g03 组：已见数据开发结果", test),
                          ("challenges-tuning", "原 g01/g02 困难挑战（单列）", challenges),
                          ("challenges-test", "原 g03 困难挑战（单列）", challenges),
                          ("numerical/evaluation", "人工图案开发检查（非独立手写验证）", {})]
    if not (root / "tuning/results.json").exists():
        specifications.insert(0, ("tuning-geometry", "开发集几何试跑：尚非正式 OCR 结果", tuning))
    for directory, title, manifest in specifications:
        value = _group(root / directory, title, manifest)
        if value is not None:
            if exploratory:
                value.update(labels=V2_LABELS, exploratory=True)
            groups.append(value)
    if not groups:
        raise FileNotFoundError("No supported saved results.json found under the study directory")
    heldout = next((group for group in groups if group["directory"].name == "test"), None) if not exploratory else None
    lead = "留出测试尚未保存，本报告只展示当前已有记录。"
    if heldout:
        values = {row["method"]: row for row in heldout["summary"]}
        raw, improved = values.get("none", {}), values.get("confidence_guided", {})
        if raw.get("cer") is not None and improved.get("cer") is not None:
            lead = f'本次留出原图 CER 为 {_number(raw["cer"], percent=True)}，置信度改进版为 {_number(improved["cer"], percent=True)}。差异仅描述本次单页、固定人工行框协议，不能推广为稳定收益。'
            lead += f' 改进版执行变换 {improved.get("rectified", 0)}/{improved.get("inputs", 0)} 张；强透视仍未解决。'
        else:
            lead = "已保存留出几何结果，但未保存可用 OCR 指标；本报告不宣称识别收益。"
    title = "Geometry 三页先导实验"
    introduction = "报告由保存的逐图结果生成，不重新推理或根据测试结果选参。图片为内嵌 JPEG 缩略预览，可离线阅读；定量指标来自原始保存记录。"
    population_note = "g01/g02为开发页，g03为留出页；留出主结果只有1张独立页面、1位作者的4种拍摄变体，不能当成4张独立测试页。作者、设备、纸张与环境同时变化。"
    method_note = "原图、轮廓基础版、置信度改进版与关闭回退消融在同一输入和标注上比较。原图/跳过结果是原样保留。模块耗时来自单次算法计时，不含OCR或读写；并非严格硬件速度基准。"
    if exploratory:
        title = "Geometry v2：已有三页数据的探索性开发"
        lead = "本轮使用此前已检查的页面与结果继续开发；全部输入均为已见数据，不构成新的留出测试，也不支持独立泛化结论。"
        main_rows = [row for group in groups if group["directory"].name in {"tuning", "test"} for row in group["records"]]
        raw, improved = _aggregate(main_rows, "none"), _aggregate(main_rows, "confidence_guided")
        if raw is not None and improved is not None:
            lead += (f' 当前已保存主输入原图 CER {_number(raw["cer"], percent=True)}，'
                     f'v2 置信度法 CER {_number(improved["cer"], percent=True)}；'
                     f'执行变换 {improved["rectified"]}/{improved["inputs"]} 张。具体前后变化与个别退化见配对表及逐图记录。')
            if raw.get("cer") is not None and improved.get("cer") is not None and improved["cer"] > raw["cer"]:
                lead += " 本轮OCR退化：v2应作为几何检测实验，不能当作识别改进或默认启用的OCR预处理。"
        introduction = "报告直接读取当前与 previous/ 下保存的逐图结果，不重新推理。图片为内嵌 JPEG 缩略预览，可离线阅读；未保存的指标标为不可用，不从探索性标签推断收益。"
        population_note = "g01、g02、g03全部是已检查过的开发页面；原 tuning/test 标签只保留为配对来源分组。共3张来源页面，多次拍摄与物理行不是独立页面；作者、设备、纸张与环境同时变化。"
        method_note = "四种方法使用相同输入和固定行标注。v1 的 no_fallback 关闭原 Hough 回退；v2 的 no_fallback 仅关闭 Hough 回退，区域候选仍与置信度核心一起启用，因此该消融不等于关闭区域候选。轮廓基础版保持原基线。候选角度、边界分数与置信度未作概率或真实相机角度标定。原图/跳过结果原样保留；单次模块耗时不含 OCR 和读写，不是严格速度基准。"
    parts = [f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>',
             '<style>body{font:16px/1.65 system-ui,-apple-system,sans-serif;color:#182838;max-width:1250px;margin:30px auto;padding:0 20px}h1{font-size:30px}h2{margin-top:36px}h3{font-size:21px}h4{margin:0 0 8px}.note{padding:16px;background:#fff1d7;border-radius:8px}.muted{color:#526373}.bad{color:#a32922}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:14px}th,td{padding:9px;border:1px solid #d0d8df;vertical-align:top;text-align:left}thead{background:#edf2f6}pre{font:12px/1.5 ui-monospace,monospace;white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f5f8;padding:12px}.group{border-top:2px solid #bac8d4;margin-top:30px}article{padding:22px 0;border-top:1px solid #ccd7df}.methods{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}.method{background:#f7f9fb;border:1px solid #d4dfe7;padding:12px;border-radius:8px}.method img{width:100%;height:auto;max-height:430px;object-fit:contain}details{margin:12px 0}summary{cursor:pointer;font-weight:600;min-height:30px}.transcript{font-size:14px}.method td{overflow-wrap:anywhere}.method table{table-layout:fixed}.method td:first-child,.method th:first-child{width:35px}@media(max-width:1000px){.methods{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:600px){body{padding:0 12px}.methods{grid-template-columns:1fr}h1{font-size:25px}}@media print{details{display:block}.methods{grid-template-columns:repeat(2,minmax(0,1fr))}article{break-inside:avoid}}</style></head><body>',
             '<h1>' + title + '</h1><p>' + lead + '</p><p>' + introduction + '</p>',
             '<div class="note"><strong>执行变换次数不是检测准确率。</strong> 请同时检查错误边界、跳过、失败、角点误差与逐行 OCR。角点误差仅统计已执行变换且有人工角点的输入，跳过和失败不在均值内；这里的“successes_only”是程序字段名，不等于人工确认成功。</div>',
             '<h2>数据与评测口径</h2><ul><li>' + population_note + '</li>',
             '<li>所有照片按EXIF方向读取，整幅统一缩到最长边1280，不预先裁纸或拉正。纸张实际尺寸与物理比例未知；输出比例采用投影边长近似，没有默认A4。平面Homography不恢复纸张卷曲。</li>',
             '<li>主CER/WER转为小写、去标点、归一空白，按逐行字符/词编辑错误数加权；逐行表保留原始大小写与标点。不可用或失败行保留参考文本并计空预测，不能从分母删除。</li>',
             '<li>行框为人工四边形，随几何映射后取轴对齐包围框；斜行、曲行会混入邻行文字。这是固定人工标注诊断，不能当成自动切行或完美单行识别。</li>',
             '<li><strong>line_crop_availability</strong> 是完整映射行框的轴对齐包围框落在输出内的比例，包含尺寸/取整约束；它不是直接测量笔画保留率。角点为人工可见纸角近似，约有8–12像素标注不确定性。</li>',
             '<li>g01保留实际错拼 <code>angel</code>，g02保留漏写 <code>was</code> 及实际标点；g03第5、6行采用最终可读文本，忽略已取消的不可读墨迹，不猜原词，原墨迹仍保留在图像与行框内。</li>',
             '<li>' + method_note + '</li>',
             '<li>真实照片未建立严格像素配准，真实PSNR/SSIM不计算；人工图案仅验证数值和安全行为，不能替代真实手写/OCR证据。</li></ul>']
    if exploratory:
        parts.append(_paired_comparison(root, groups, {"tuning": tuning, "test": test, "challenges": challenges}))
    figures = ([("comparison-figure.png", "已见数据上的 v1/v2 开发比较；CER因插入错误可以超过100%，本报告保留失败结果，不截断分数。"),
                ("line-crop-problem.jpg", "同一人工行四边形映射后，轴对齐包围框可能混入相邻行。此图展示原图单行较纯、校正后混行的开发案例；行框仍可裁取不代表单行已隔离。")]
               if exploratory else [("heldout-cer.png", "留出页逐条件OCR：强透视贡献了主要错误，而算法保留了该输入。"),
                                    ("safety-before-after.jpg", "开发页安全修正：旧版把内部文字行当成上边界；冻结版明确跳过，保留原图。安全性修正伴随较低的校正覆盖率。")])
    for filename, caption in figures:
        path = root / filename
        if path.is_file():
            mime = "image/png" if path.suffix == ".png" else "image/jpeg"
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            parts.append(f'<figure style="margin:24px 0"><img style="max-width:100%;height:auto" alt="{_escape(caption)}" src="data:{mime};base64,{encoded}"><figcaption>{_escape(caption)}</figcaption></figure>')
    parts.extend(_render_group(group) for group in groups)
    if exploratory and (root / "diagnostics/polygon-isolation/results.json").is_file():
        diagnostic = _read_json(root / "diagnostics/polygon-isolation/results.json")
        parts.append('<details><summary>单张强透视图的行多边形遮罩诊断（不混入主结果）</summary><p>额外遮除每个行多边形外像素，没有逐行透视拉正；这改变了裁剪协议，仅用于排查。该单张诊断仍未解决OCR退化，不作为主实验收益。</p><pre>' + _escape(json.dumps(diagnostic, ensure_ascii=False, indent=2)) + '</pre></details>')
    parts.append('<h2>范围与尚未完成的对照</h2><p>g02强透视两个下角触边或出框，用户决定不再补拍；该图只列入困难挑战，不纳入四角完整的强透视主对比。完整强透视主对比只覆盖g01和g03。困难图保留原页面split并分别展示，不与主照片混算。</p><p>DocRes dewarp尚未完成本轮对照：额外MBD checkpoint缺失，CPU适配与稠密坐标映射整合未完成。去模糊/去阴影权重不等于已具备几何推理。当前报告不包含DocRes几何收益，也不宣称完成三模块组合或自动路由。</p>')
    metadata = [("frozen.json", "配置与代码冻结记录"), ("verification.json", "结果核验记录（保存的原始值）")]
    if exploratory:
        metadata += [("previous-frozen.json", "v1 原始冻结记录（历史协议，不代表 v2 留出）"),
                     ("previous-result-hashes.json", "v1 配对结果文件校验记录")]
    for filename, title in metadata:
        path = root / filename
        parts.append(f'<details><summary>{title}</summary>')
        parts.append('<pre>' + _escape(json.dumps(_read_json(path), ensure_ascii=False, indent=2)) + '</pre>' if path.exists() else '<p class="muted">记录尚未保存。</p>')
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
