"""Offline image sheets and report for the frozen G/S/B order study."""
import argparse
import hashlib
import html
import json
from statistics import median
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from PIL import Image, ImageDraw, ImageFont

METHODS = ('raw', 'g', 'gs', 'gb', 'gsb', 'gbs')
LABELS = {'raw': '原始准备页', 'g': 'G', 'gs': 'G→S', 'gb': 'G→B',
          'gsb': 'G→S→B', 'gbs': 'G→B→S'}
ASCII_LABELS = {'raw': 'RAW', 'g': 'G', 'gs': 'G > S', 'gb': 'G > B',
                'gsb': 'G > S > B', 'gbs': 'G > B > S'}
SUBSETS = ('real_all11', 'real_five_tilts', 'real_medium3', 'synthetic_mixed3')
SUBSET_LABELS = {'real_all11': '真实照片：全部 11 张',
                 'real_five_tilts': '真实照片：五张倾斜页',
                 'real_medium3': '真实照片：三张中等透视页',
                 'synthetic_mixed3': '半合成：三张额外混合退化页'}
COLORS = ('#929aa5', '#305f9e', '#45a090', '#ca9b36', '#7855a1', '#cc655b')
ISSUES = {
    'processing_changes_autoquad_terminal_word_truncation': ('S 后行框截掉词尾', 'g01 强透视第 6 行的完整页仍保留 the；G/GB 裁图保留全词，GS/GSB/GBS 的行框提前结束，裁图仅剩 t。九行计数一致仍会漏字。'),
    'processing_changes_autoquad_leading_word_loss': ('B 后行框遗漏行首单词', 'g02 中等透视第 4 行的完整页保留 The，B 分支裁图遗漏它；G/GS 保留。第 2/3 行原有 A/Three 遗漏也未修补。'),
    'enhanced_nontext_texture_false_rows_and_uniform_fallback': ('背景增强产生假行并触发整组回退', 'g03 清晰页的 G 已跳过并保留背景。S 增强垫子、纸边等纹理：GS 检测 12 行，GSB/GBS 检测 11 行且整组回退行框；G/GB 为 8 行。假行、打孔与混行全部保留。'),
    'enhanced_mat_hole_ruling_false_rows': ('垫子、打孔和横线被误当文字行', 'g03 正面页 G 跳过后保留背景；GS/GSB 检测 9 行，GBS 检测 12 行，多出的上/下方提议对应非文字纹理。G/GB 为 8 行。'),
    'dotted_ruling_false_rows_and_inherited_leading_word_loss': ('点状横线误检与既有行首遗漏', 'g03 中等透视的 G/GS 为 8 行，GB 为 9、GSB 为 16、GBS 为 10；额外提议主要来自下方点状横线。部分分支回退行框并混入邻行；原有行首遗漏保留。'),
    'known_curved_row_guide_failure_plus_dotted_ruling_false_rows': ('强透视既有裁词与新增非文字行', 'g03 强透视保留原有直行框对弯曲文字的裁词/混行失败；B 分支还提议点线和打孔碎片。此处沿用同一冻结几何，不是历史 DocRes 折叠场案例。'),
    'added_mixed_partial_rows_and_one_unsupported_detection': ('半合成漏行与一个不可用裁图', 'g01 混合退化页 raw/G/GB 仍有阴影并漏检或多检；S 分支检测 9 行。GB 第 12 个提议没有隔离分配笔画支持，裁图不可用，空预测槽仍保留。'),
    'added_mixed_zero_text_detections_and_residual_quad_loss': ('半合成零行与残留裁词', 'g02 混合退化页 raw 只检测一段布料，G/GB 为零行；S 分支检测 8 行，但第 2/3 行仍遗漏 A/Three。零行分支的完整参照分母保留。'),
    'added_mixed_zero_detections_and_inherited_leading_word_loss': ('半合成零行与既有行首丢字', 'g03 混合退化页 raw/G/GB 为零行；S 分支检测 8 行，仍有行首遗漏。划改笔迹与点线可见不等于逐像素证明保字完整。'),
}
FIGURE_CAPTIONS = {'01-group-cer.png': '四个预定子集分别比较；真实页与半合成页不合并',
                   '02-paired-order-per-case.png': '每个输入的 G 控制与两种顺序，完整保留退化案例',
                   '03-real-vs-added-mixed.png': '现有中等透视照片与额外混合退化；后者不是新拍照片',
                   '04-pre-ocr-negative-cases.png': '识别前选定的负例：G 各分支使用同一坐标提议窗口，raw 使用自身行框；下方为实际裁图末端显示放大，输出未修补'}
STYLE = "body{margin:0;background:#f2f5f8;color:#203047;font:16px/1.6 -apple-system,sans-serif}main{max-width:1600px;margin:auto;padding:28px}a{color:#15549c}table{border-collapse:collapse;background:white;width:100%;margin:14px 0}td,th{border:1px solid #cbd5df;padding:9px;text-align:left;vertical-align:top}th{background:#eaf0f6}small{display:block;color:#596579}details{background:white;border:1px solid #cbd5df;margin:14px 0;padding:14px}summary{font-weight:650;cursor:pointer}.notice{background:#e3edfb;padding:16px}.warning{background:#fff0cf;padding:14px}.bad{color:#9d2828}.images{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.images img{width:100%;height:350px;object-fit:contain;background:#e9edf2}.crop,.sheet{max-width:100%;height:auto}.text{white-space:pre-wrap;overflow-wrap:anywhere}.scroll{overflow-x:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px}@media(max-width:750px){main{padding:12px}.images{grid-template-columns:1fr}td,th{padding:5px}table{font-size:12px}}"


def esc(value):
    return html.escape(str(value), quote=True)


def pct(value):
    return f'{float(value) * 100:.2f}%'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def url(study, relative):
    path = (study / relative).resolve()
    if not path.is_relative_to(study):
        raise ValueError(f'Artifact path escapes study: {relative}')
    return quote(path.relative_to(study).as_posix(), safe='/')


def image(study, relative, label, css='crop'):
    if relative is None or not (study / relative).is_file():
        return f'<p class="bad">{esc(label)}：未生成或本分支失败</p>'
    target = url(study, relative)
    return (f'<a href="{target}" target="_blank" rel="noopener"><img class="{css}" '
            f'loading="lazy" src="{target}" alt="{esc(label)}；点击原尺寸"></a>'
            f'<small>{esc(label)}</small>')


def font(size=18):
    path = Path('/System/Library/Fonts/Supplemental/Arial.ttf')
    return ImageFont.truetype(str(path), size) if path.is_file() else ImageFont.load_default(size=size)


def thumbnail(study, relative, width, height):
    if relative is None:
        return None
    url(study, relative)
    with Image.open(study / relative) as source:
        result = source.convert('RGB')
    result.thumbnail((width, height), Image.Resampling.LANCZOS)
    return result


def contact_sheets(study, samples, indexed):
    output = study / 'contact-sheets'
    output.mkdir(exist_ok=True)
    paths = {}
    for sample in samples:
        group = [indexed[(sample, method)] for method in METHODS]
        rows, heights = [], []
        for slot in range(max(len(r['crop_paths']) for r in group)):
            row = [thumbnail(study, r['crop_paths'][slot], 568, 260)
                   if slot < len(r['crop_paths']) else None for r in group]
            rows.append(row)
            heights.append(max(96, max((im.height for im in row if im is not None), default=0) + 43))
        canvas = Image.new('RGB', (3600, max(150, 100 + sum(heights))), '#edf0f4')
        draw = ImageDraw.Draw(canvas)
        draw.text((16, 10), sample + ' | own detection order; NOT physical-row alignment', font=font(), fill='#203047')
        for col, record in enumerate(group):
            draw.text((col * 600 + 16, 48), ASCII_LABELS[record['method']] +
                      f" | {record['detected_line_count']} detected", font=font(), fill='#203047')
        top = 100
        for slot, (row, height) in enumerate(zip(rows, heights)):
            for col, thumb in enumerate(row):
                left = col * 600
                draw.rectangle((left, top, left + 599, top + height - 1), fill='white', outline='#cbd5df')
                draw.text((left + 16, top + 5), f'Detection {slot + 1:02d}', font=font(16), fill='#596579')
                if thumb is None:
                    draw.text((left + 16, top + 38), 'NO CROP / NO SLOT', font=font(16), fill='#9d2828')
                else:
                    canvas.paste(thumb, (left + 16, top + 33))
            top += height
        target = output / f'{sample}--six-methods.png'
        canvas.save(target)
        paths[sample] = target.relative_to(study).as_posix()
    return paths


def in_subset(record, subset):
    real = record['group'] == 'real_existing'
    return {'real_all11': real,
            'real_five_tilts': real and record['capture_condition'] in {'tilt_medium', 'tilt_strong'},
            'real_medium3': real and record['capture_condition'] == 'tilt_medium',
            'synthetic_mixed3': record['group'] == 'synthetic_added_mixed'}[subset]


def score(record):
    if 'cer' not in record:
        return 'OCR 尚未完成'
    return (f'<b>{pct(record["cer"])}</b> / {pct(record["wer"])}'
            f'<small>字符错误 {record["char_errors"]}/{record["char_count"]}；'
            f'词错误 {record["word_errors"]}/{record["word_count"]}</small>')


def summaries_checked(data, records):
    rows = {(r['subset'], r['method']): r for r in data['summary']}
    if len(rows) != len(SUBSETS) * len(METHODS) or len(rows) != len(data['summary']):
        raise ValueError('Require the four separate subsets × six methods; no pooled fourteen-image score')
    for subset in SUBSETS:
        for method in METHODS:
            selected = [r for r in records if r['method'] == method and in_subset(r, subset)]
            row = rows[(subset, method)]
            for key in ('char_errors', 'char_count', 'word_errors', 'word_count'):
                if row[key] != sum(r[key] for r in selected):
                    raise ValueError(f'Summary/record denominator mismatch: {subset}/{method}/{key}')
            for metric, errors, count in (('cer', 'char_errors', 'char_count'), ('wer', 'word_errors', 'word_count')):
                if abs(row[metric] - row[errors] / row[count]) > 1e-12:
                    raise ValueError(f'{metric.upper()} does not preserve the full denominator')
    return rows


def summary_table(subset, summaries, records):
    parts = ['<div class="scroll"><table><tr><th>方法</th><th>页 CER / WER</th><th>检测 / 参照行</th>'
             '<th>计数一致照片</th><th>绝对计数误差和</th><th>可用裁图</th><th>执行失败或无行 / 整组行框回退</th></tr>']
    for method in METHODS:
        row = summaries[(subset, method)]
        group = [r for r in records if r['method'] == method and in_subset(r, subset)]
        detected = sum(r['detected_line_count'] for r in group)
        expected = sum(r['reference_line_count'] for r in group)
        exact = sum(r['detected_line_count'] == r['reference_line_count'] for r in group)
        absolute = sum(abs(r['detected_line_count'] - r['reference_line_count']) for r in group)
        usable = sum(r['usable_crop_count'] for r in group)
        failure = sum(r['status'] != 'ok' for r in group)
        fallback = sum(r.get('extraction_mode') == 'isolation_failed_bbox_all_rows' for r in group)
        parts.append(f'<tr><th>{LABELS[method]}</th><td>{score(row)}</td><td>{detected}/{expected}</td>'
                     f'<td>{exact}/{len(group)}</td><td>{absolute}</td><td>{usable}</td><td>{failure} / {fallback}</td></tr>')
    return ''.join(parts) + '</table></div>'


def page_montage(study, rows, target, title):
    columns = max(len(cells) for _, cells in rows)
    canvas = Image.new('RGB', (columns * 660, 60 + len(rows) * 570), '#edf0f4')
    draw = ImageDraw.Draw(canvas)
    draw.text((16, 12), title, font=font(21), fill='#203047')
    for row, (sample, cells) in enumerate(rows):
        top = 60 + row * 570
        for col, (label, path) in enumerate(cells):
            left = col * 660
            draw.rectangle((left, top, left + 659, top + 569), fill='white', outline='#cbd5df')
            draw.text((left + 14, top + 9), sample, font=font(15), fill='#596579')
            draw.text((left + 14, top + 34), label, font=font(18), fill='#203047')
            thumb = thumbnail(study, path, 630, 490) if path is not None else None
            if thumb is not None:
                canvas.paste(thumb, (left + (660 - thumb.width) // 2, top + 70))
    canvas.save(target)


def proposal_crop_negative(study, indexed, target):
    """Display the line-6 failure selected in image QA before recognition."""
    sample, slot = 'charles-g01-tilt-strong', 5
    canvas = Image.new('RGB', (3600, 780), '#edf0f4')
    draw = ImageDraw.Draw(canvas)
    draw.text((16, 8), sample + ' | detection 6 | pre-OCR image finding; no pixel repair', font=font(22), fill='#203047')
    for col, method in enumerate(METHODS):
        r = indexed[(sample, method)]
        left = col * 600
        draw.rectangle((left, 50, left + 599, 779), fill='white', outline='#cbd5df')
        draw.text((left + 16, 58), ASCII_LABELS[method], font=font(23), fill='#203047')
        guides = indexed[(sample, 'raw' if method == 'raw' else 'g')]['guides_page_xy']
        if len(guides) <= slot or not r.get('proposal_path'):
            draw.text((left + 16, 120), 'NO PROPOSAL / NO DETECTION 6', font=font(), fill='#9d2828')
            continue
        guide = guides[slot]
        right = max(point[0] for point in guide)
        bounds = (int(right - 240), int(min(p[1] for p in guide) - 25),
                  int(right + 80), int(max(p[1] for p in guide) + 32))
        draw.text((left + 16, 98), 'RAW: own guide window' if method == 'raw' else 'G branches: common-coordinate proposal window', font=font(16), fill='#596579')
        with Image.open(study / r['proposal_path']) as im:
            patch = im.convert('RGB').crop((max(0, bounds[0]), max(0, bounds[1]),
                                           min(im.width, bounds[2]), min(im.height, bounds[3])))
        factor = min(568 / patch.width, 260 / patch.height)
        patch = patch.resize((round(patch.width * factor), round(patch.height * factor)), Image.Resampling.LANCZOS)
        canvas.paste(patch, (left + 16, 127))
        path = r['crop_paths'][slot] if slot < len(r['crop_paths']) else None
        draw.text((left + 16, 405), 'Actual detection-6 crop (own proposal)', font=font(16), fill='#596579')
        if path is None:
            draw.text((left + 16, 445), 'NO CROP: slot retained', font=font(), fill='#9d2828')
            continue
        thumb = thumbnail(study, path, 568, 84)
        canvas.paste(thumb, (left + 16, 435))
        draw.text((left + 16, 535), 'Actual crop tail: last 220 px, display enlarged', font=font(16), fill='#596579')
        with Image.open(study / path) as im:
            tail = im.convert('RGB').crop((max(0, im.width - 220), 0, im.width, im.height))
        factor = min(568 / tail.width, 190 / tail.height)
        tail = tail.resize((round(tail.width * factor), round(tail.height * factor)), Image.Resampling.LANCZOS)
        canvas.paste(tail, (left + 16, 565))
    canvas.save(target)


def image_figures(study, records, indexed, qa):
    output = study / 'figures'
    output.mkdir(exist_ok=True)
    rows = []
    for record in records:
        if record['method'] == 'raw' and record['group'] == 'synthetic_added_mixed':
            parent = indexed.get((record['parent_sample_id'], 'raw'))
            rows.append((record['parent_sample_id'], [('Existing medium parent', parent.get('final_image_path') if parent else None),
                                              ('Added shadow + Gaussian blur', record.get('final_image_path'))]))
    if rows:
        page_montage(study, rows, output / '03-real-vs-added-mixed.png', 'Existing photos versus added mixed degradation | NOT new real captures')
    negative_rows, selected_cases = [], set()
    for case in qa.get('cases', []):
        sample = case.get('sample_id')
        if (sample, 'g') in indexed and sample not in selected_cases:
            selected_cases.add(sample)
            group = 'added mixed' if indexed[(sample, 'g')]['group'] == 'synthetic_added_mixed' else 'existing real'
            negative_rows.append((sample, [(ASCII_LABELS[m] + ' | ' + group, indexed[(sample, m)].get('final_image_path')) for m in METHODS]))
        if len(negative_rows) == 3:
            break
    focused = (any(c.get('sample_id') == 'charles-g01-tilt-strong' for c in qa.get('cases', []))
               and ('charles-g01-tilt-strong', 'g') in indexed)
    if focused:
        proposal_crop_negative(study, indexed, output / '04-pre-ocr-negative-cases.png')
    elif negative_rows:
        page_montage(study, negative_rows, output / '04-pre-ocr-negative-cases.png',
                     'Cases selected by pre-OCR image review | no repair or per-image winner selection')
    return focused


def figures(study, records, indexed, summaries, qa):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    output = study / 'figures'
    output.mkdir(exist_ok=True)
    denominators = {s: summaries[(s, 'g')]['char_count'] for s in SUBSETS}
    titles = ('Real: all 11', 'Real: five tilts', 'Real: three medium', 'Added mixed: three (semi-synthetic)')
    fig, axes = plt.subplots(2, 2, figsize=(13, 8), layout='constrained')
    for ax, subset, title in zip(axes.flat, SUBSETS, titles):
        values = [summaries[(subset, method)]['cer'] * 100 for method in METHODS]
        bars = ax.bar(range(6), values, color=COLORS)
        ax.set_xticks(range(6), [ASCII_LABELS[m] for m in METHODS], rotation=15)
        ax.set(title=title, ylabel='Page CER (%)', ylim=(0, max(values) * 1.23 + .5))
        ax.grid(axis='y', alpha=.2)
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, value, f'{value:.2f}', ha='center', va='bottom', fontsize=9)
    fig.suptitle('Fixed prepared-grid protocol | full-page denominators | no pooled 14-image score')
    fig.supxlabel('3 previously seen physical pages; real capture groups overlap; no pooled 14-image score.\n'
                  f'Character denominators: all11={denominators["real_all11"]}; five tilts={denominators["real_five_tilts"]}; '
                  f'medium3={denominators["real_medium3"]}; added mixed3={denominators["synthetic_mixed3"]}.', fontsize=10)
    fig.savefig(output / '01-group-cer.png', dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(15, 8), gridspec_kw={'width_ratios': [1.5, 1]}, layout='constrained')
    for ax, subset, title in zip(axes, ('real_all11', 'synthetic_mixed3'), ('Existing real photos', 'Added mixed controls')):
        group = [r for r in records if r['method'] == 'g' and in_subset(r, subset)]
        for i, base in enumerate(group):
            values = [indexed[(base['sample_id'], m)]['cer'] * 100 for m in ('g', 'gsb', 'gbs')]
            ax.plot([min(values), max(values)], [i, i], color='#c3cad3', lw=1)
            for value, method, color, marker in zip(values, ('g', 'gsb', 'gbs'), (COLORS[1], COLORS[4], COLORS[5]), ('o', 's', '^')):
                ax.scatter(value, i, color=color, marker=marker, s=48, label=ASCII_LABELS[method] if i == 0 else None)
        ax.set_yticks(range(len(group)), [r['sample_id'].replace('charles-', '') for r in group], fontsize=9)
        ax.invert_yaxis()
        ax.set(title=title, xlabel='Page CER (%) — lower is better')
        ax.grid(axis='x', alpha=.2)
        ax.legend(loc='best')
    fig.suptitle('Every case retained: G control and both stage orders (same final prepared grid)')
    fig.supxlabel('3 previously seen physical pages; added-mixed inputs derive from existing medium photos, not new captures.\n'
                  f'Group reference characters: real11={denominators["real_all11"]}; added mixed3={denominators["synthetic_mixed3"]}; '
                  'each point uses its own page denominator; CER is uncapped.', fontsize=10)
    fig.savefig(output / '02-paired-order-per-case.png', dpi=150)
    plt.close(fig)

    focused = image_figures(study, records, indexed, qa)
    figure_data = {'results_sha256': sha(study / 'evaluation/results.json'),
                   'generator_sha256': sha(__file__),
                   'scope': {'previously_seen_physical_pages': 3, 'fresh_heldout': False,
                             'overlap': 'five_tilts and medium3 overlap real_all11; added_mixed3 derives from the existing medium3 photos',
                             'character_denominators': denominators, 'pooled14_score_reported': False,
                             'G_fixed_before_added_shadow_blur': True},
                   'summary': [summaries[(s, m)] for s in SUBSETS for m in METHODS],
                   'order_per_case': [{k: r[k] for k in ('sample_id', 'group', 'method', 'cer', 'char_errors', 'char_count')}
                                      for r in records if r['method'] in {'g', 'gsb', 'gbs'}],
                   'negative_case_selection': qa.get('cases', []),
                   'image_qa_sha256': sha(study / 'image-qa.json') if (study / 'image-qa.json').is_file() else None,
                   'focused_negative_figure': {'sample_id': 'charles-g01-tilt-strong', 'detection_index': 6,
                                               'selection': 'pre-OCR image finding, not score selection'} if focused else None}
    (output / 'figure-data.json').write_text(json.dumps(figure_data, ensure_ascii=False, indent=2), encoding='utf-8')


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.images, self.ids = [], [], []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs:
            self.ids.append(attrs['id'])
        if tag == 'a' and 'href' in attrs:
            self.links.append(attrs['href'])
        if tag == 'img' and 'src' in attrs:
            self.images.append(attrs['src'])


def verify_html(study, target, records, sheets):
    parsed = Links()
    parsed.feed(target.read_text(encoding='utf-8'))
    if len(parsed.ids) != len(set(parsed.ids)):
        raise ValueError('Duplicate HTML anchors')
    for link in parsed.links + parsed.images:
        split = urlsplit(link)
        if split.scheme or split.netloc:
            raise ValueError('Offline report must not depend on remote URLs')
        if split.path:
            path = (study / unquote(split.path)).resolve()
            if not path.is_relative_to(study) or not path.is_file():
                raise ValueError(f'Missing local artifact: {link}')
        if split.fragment and not split.path and unquote(split.fragment) not in parsed.ids:
            raise ValueError(f'Missing HTML anchor: {link}')
    for path in set(parsed.images):
        with Image.open(study / unquote(urlsplit(path).path)) as im:
            im.verify()
    result = {'status': 'PASS', 'report': target.name, 'report_sha256': sha(target),
              'generator_sha256': sha(__file__), 'record_count': len(records),
              'data_sha256': sha(study / 'evaluation' / ('plan.json' if target.name == 'IMAGE_QA.html' else 'results.json')),
              'pre_ocr_image_qa_sha256': sha(study / 'image-qa.json') if (study / 'image-qa.json').is_file() else None,
              'crop_slots': sum(len(r['crop_paths']) for r in records),
              'contact_sheets': len(sheets), 'local_links': len(parsed.links),
              'image_references': len(parsed.images), 'unique_images_verified': len(set(parsed.images)),
              'unique_figures_embedded': len({p for p in parsed.images if p.startswith('figures/')}),
              'broken_targets': [], 'actual_browser_render_checked': False}
    (study / ('image-qa-html-verification.json' if target.name == 'IMAGE_QA.html' else 'html-verification.json')).write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result


def generate(study, contacts_only=False):
    study = Path(study).resolve()
    data = json.loads((study / 'evaluation' / ('plan.json' if contacts_only else 'results.json')).read_text())
    records = data['records']
    indexed = {(r['sample_id'], r['method']): r for r in records}
    samples = list(dict.fromkeys(r['sample_id'] for r in records))
    if len(indexed) != len(records) or len(records) != len(samples) * len(METHODS):
        raise ValueError('Require exactly one record per sample and all six methods, including failures')
    manifest_path = study / 'manifest.json'
    manifest = {r['sample_id']: r for r in json.loads(manifest_path.read_text())['records']} if manifest_path.is_file() else None
    for sample in samples:
        reference = indexed[(sample, 'raw')]['reference']
        if manifest is not None and reference != manifest[sample]['lines']:
            raise ValueError('Reference differs from the frozen manifest')
        for method in METHODS:
            r = indexed[(sample, method)]
            if r['reference'] != reference or r['reference_line_count'] != len(reference):
                raise ValueError('Fixed references or reference line denominator changed')
            if r.get('expected_count_used') or r.get('manual_guides_used_for_detection'):
                raise ValueError('Image-only detection contract changed')
            if r['detected_line_count'] != len(r['crop_paths']) or r['usable_crop_count'] != sum(p is not None for p in r['crop_paths']):
                raise ValueError('Detection slots or missing-crop denominator changed')
            for left, right in zip(r.get('stages', []), r.get('stages', [])[1:]):
                if left['output_array_sha256'] != right['input_array_sha256']:
                    raise ValueError('Restoration chain has a different intermediate array')
            if not contacts_only and len(r['prediction']) != len(r['crop_paths']):
                raise ValueError('Prediction/crop slot mismatch')
    sheets = contact_sheets(study, samples, indexed)
    qa = json.loads((study / 'image-qa.json').read_text()) if (study / 'image-qa.json').is_file() else {}
    summaries = summaries_checked(data, records) if not contacts_only else None
    if not contacts_only:
        figures(study, records, indexed, summaries, qa)
    else:
        image_figures(study, records, indexed, qa)
    parts = ['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
             f'<title>G/S/B 顺序：匹配实验</title><style>{STYLE}</style><main><h1>传统阴影去除与去模糊：顺序实验</h1>',
             '<p class="notice">G 为冻结的 V2 几何模块，包含不可靠边界时保留输入的跳过策略；G 标签不代表每页都成功矫正。S 为已冻结的改进传统阴影去除，B 为已冻结的改进传统去模糊。六个固定分支为原始准备页、G、G→S、G→B、G→S→B、G→B→S。全部真实输入仍为已见的三页 11 张现有照片；另加三张由中等透视照片生成的半合成混合退化输入，单独汇总，不将 14 张混合为主指标。</p>',
             '<p><b>本轮像素协议：</b>准备页的长边为 1280；在该网格执行冻结 V2 G，随后把实际浮点 RGB 输出依次送入 S/B；阶段之间不写回 8 位图。半合成变体复用添加阴影/模糊之前已算好的父照片 V2 H，不重跑纸张边界检测：固定 G 只比较 S/B 与最终自动行提议，不验证新增混合退化下 V2 找纸边的鲁棒性。最终图统一量化保存为 PNG8，再在同一处理后图像上执行自动行提议与隔离、直接取裁图。OCR 确实看到增强后的像素，未从原始高分辨率图重新采样。新的 G 控制必须与本轮比较，不能把 V5 原图一次采样的历史 2.00% CER 拼入本表。</p>',
             '<p><b>冻结参数，不按本轮 OCR 调参：</b>S 使用 extension-frozen.json 中的 stroke_aware，笔宽乘数 6、平滑 σ=3；B 使用 pilot_selected.json 的 adaptive_rl、自动 PSF、384 像素分块/64 重叠、最多 35 轮和冻结 TV/早停表。S 的旧研究中固定基线并非被全面击败；这里选用改进方法是测试已定方案。B 原先按灰度正文校准，本轮用于 RGB 是明确的校准迁移。两者都依据当前输入估计掩码、笔宽或 PSF，因此交换顺序也会改变这些图像派生量，不是两个固定线性滤波器的交换实验。增强后的图像还会改变自动行提议与隔离；本轮测量完整流水线顺序效果，不能将全部 OCR 差异归因于笔画恢复。</p>',
             '<p>S/B 是现有传统 CPU 实现，不调用学习型恢复模型。OCR 使用同一冻结的本地 TrOCR 权重、处理器与解码设置；仅在裁图 RGB 的形状和字节、模型文件和识别器源码/设置均一致时复用缓存。完整来源哈希、版本与参数见下方运行记录。</p>',
             '<p class="warning">页 CER/WER 按阅读顺序连接全部参照行与全部预测行计算；额外行、缺失行、空预测和失败分支均保留，CER 可大于 100%。自动提议不使用参照文字、人工行框或预期行数；计数一致不能证明保字。三张半合成样本是在已有中等透视页上加固定阴影与 Gaussian σ=1.2 模糊，不能代替真实联合退化或新盲测。没有真实干净配对图，不报告“干净 GT”PSNR，也不由本轮推出通用顺序优势。</p>']
    documents = [('manifest.json', '输入清单'), ('evaluation/plan.json', '全部裁图计划'),
                 ('evaluation/run.json', '配置、来源与运行记录'), ('evaluation/results.json', '完整结果与全部预测'),
                 ('configs/shadow.json', '冻结 S 参数'), ('configs/deblur.json', '冻结 B 参数'),
                 ('configs/iteration-table.json', '冻结 B 迭代表'),
                 ('config-provenance.json', '参数选择来源'), ('protocol.json', '本轮匹配协议'),
                 ('input-review.json', '输入及派生样本复核'),
                 ('historical-run.json', '历史模型与缓存来源；非本轮数值控制'),
                 ('config.json', '固定配置'), ('configs.json', '固定配置'), ('configuration.json', '固定配置'),
                 ('pre-ocr-verification.json', '识别前冻结复核'), ('verification.json', '最终独立复核'),
                 ('REPRODUCE.txt', '复现命令'), ('RESULTS.md', '结果说明'), ('summary.json', '独立汇总'),
                 ('OPTIONAL_REAL_MIXED_CAPTURE.md', '可选真实混合退化补拍；本轮不依赖补拍'),
                 ('image-qa.json', '识别前图像复核'), ('IMAGE_QA_NOTES.md', '图像复核说明'),
                 ('image-review/README.md', '图像复核证据说明'), ('image-review/proof-index.json', '复核证据索引'),
                 ('image-review/actual-pixel-review.json', '实际像素来源复核'),
                 ('stage-diagnostics-summary.json', '实际阶段诊断汇总'),
                 ('ocr-start-freeze.json', 'OCR 开始时的冻结记录'),
                 ('html-verification.json', '离线 HTML 完整性检查')]
    parts.append('<p>' + ' · '.join(f'<a href="{url(study, p)}">{esc(label)}</a>' for p, label in documents if (study / p).is_file()) + '</p>')
    run_path = study / 'evaluation/run.json'
    if run_path.is_file():
        run = json.loads(run_path.read_text())
        metadata = {k: run[k] for k in ('shadow_config', 'deblur_config', 'config_sha256', 'python', 'dependencies', 'ocr', 'model_files_sha256', 'peak_rss', 'peak_rss_units', 'timing_scope', 'cache_policy') if k in run}
        if 'peak_rss' in metadata:
            metadata['peak_rss_scope'] = '仅准备进程峰值；OCR 使用独立进程，其峰值内存未测量。'
        parts.append('<details><summary>冻结参数、识别模型与执行环境</summary><pre>' + esc(json.dumps(metadata, ensure_ascii=False, indent=2)) + '</pre></details>')
    stage_path = study / 'stage-diagnostics-summary.json'
    if stage_path.is_file():
        stages = json.loads(stage_path.read_text())['records']
        parts.append('<h2>本机实际阶段时间与自适应选择</h2><table><tr><th>组别 / 顺序</th><th>引用阶段时间中位数</th><th>B 分块 Gaussian / motion 数</th><th>S 实际自适应窗口范围</th></tr>')
        for group, label in (('real_existing', '真实 11 张'), ('synthetic_added_mixed', '半合成 3 张')):
            for method in ('gsb', 'gbs'):
                rows = [r for r in stages if r['group'] == group and r['method'] == method]
                if not rows:
                    continue
                seconds = median(r['stage_elapsed_ms'] for r in rows) / 1000
                kinds = [r.get('selected_psf_kinds', {}) for r in rows]
                windows = [r['shadow_window'] for r in rows if 'shadow_window' in r]
                parts.append(f'<tr><th>{label} · {LABELS[method]}</th><td>{seconds:.2f} s</td><td>{sum(k.get("gaussian", 0) for k in kinds)} / {sum(k.get("motion", 0) for k in kinds)}</td><td>{min(windows) if windows else "—"}–{max(windows) if windows else "—"} px</td></tr>')
        parts.append('</table><small>时间仅为本机已记录的恢复阶段和，不含自动行检测/隔离、IO 和 OCR；G 仅含冻结 H 的场构造/渲染，不含边界重检，不能称为完整流水线耗时。DAG 复用阶段不能再次相加。窗口与 PSF 的差别是固定算法对不同输入的自适应结果，不是重新调参；这些差别本身不能单独解释全部 CER 变化。</small>')
    if contacts_only:
        parts.append('<p class="notice">识别前图像 QA：当前不显示 OCR 预测或数字。全部分支和自动检测序号完整保留。</p>')
    else:
        for subset in SUBSETS:
            parts += [f'<h2>{SUBSET_LABELS[subset]}</h2>', summary_table(subset, summaries, records)]
        real_a, real_b = (summaries[('real_all11', m)] for m in ('gsb', 'gbs'))
        mixed_a, mixed_b = (summaries[('synthetic_mixed3', m)] for m in ('gsb', 'gbs'))
        real_g, mixed_g, mixed_s = (summaries[(s, m)] for s, m in [('real_all11', 'g'), ('synthetic_mixed3', 'g'), ('synthetic_mixed3', 'gs')])
        parts.append(f'<p class="notice">现有真实 11 张：同协议 G 控制为 {pct(real_g["cer"])}；G→S→B 为 {pct(real_a["cer"])}（{real_a["char_errors"]}/{real_a["char_count"]}），G→B→S 为 {pct(real_b["cer"])}（{real_b["char_errors"]}/{real_b["char_count"]}）。三张额外混合退化页：G 为 {pct(mixed_g["cer"])}，G→S 为 {pct(mixed_s["cer"])}，两种完整顺序分别为 {pct(mixed_a["cer"])} 与 {pct(mixed_b["cer"])}。聚合排序不代表各页一致；以下逐图保留改善、退化与失败，不按每张最佳结果拼接方法。</p>')
        if real_a['cer'] > real_g['cer'] and real_b['cer'] > real_g['cer']:
            parts.append('<p class="warning">本轮两种完整增强顺序在真实 11 张上均劣于 G 控制，不能作为默认串联策略。个别倾斜或额外混合退化页上的收益与完整真实集合上的退化须同时保留。</p>')
        if 'ocr_elapsed_seconds_this_invocation' in data:
            parts.append(f'<p>本次新增识别 {data["unique_new_ocr_crops_this_invocation"]} 张唯一裁图；识别循环（含裁图读取、缓存写入和页计分）记录为 {data["ocr_elapsed_seconds_this_invocation"]:.2f} s，不含模型初始化与图像准备。准备进程峰值内存与此独立 OCR 进程的内存不可混为一项。</p>')
        parts.append('<h2>顺序比较：全部逐图结果</h2><div class="scroll"><table><tr><th>输入 / 组别</th><th>G CER</th><th>G→S→B CER</th><th>G→B→S CER</th><th>两顺序字符错误差（GSB−GBS）</th></tr>')
        for sample in samples:
            base, a, b = (indexed[(sample, m)] for m in ('g', 'gsb', 'gbs'))
            parts.append(f'<tr><th><a href="#{esc(sample)}">{esc(sample)}</a><small>{esc(base["group"])}</small></th><td>{score(base)}</td><td>{score(a)}</td><td>{score(b)}</td><td>{a["char_errors"] - b["char_errors"]:+d}</td></tr>')
        parts.append('</table></div>')
        parts.append('<h2>图表与实际图像</h2><p><a href="figures/figure-data.json">图表数值与来源</a></p>')
    if contacts_only:
        parts.append('<h2>识别前图像对照</h2>')
    for name, caption in FIGURE_CAPTIONS.items():
        if (not contacts_only or name.startswith(('03-', '04-'))) and (study / 'figures' / name).is_file():
            parts.append(image(study, f'figures/{name}', caption))
    if qa.get('cases'):
        parts.append('<h2>识别前图像复核的负例</h2><p class="warning">下列问题在本轮 OCR 前记录；允许继续计分并不表示输出保字合格，所有失败仍保留。</p><ul>')
        for case in qa['cases']:
            sample = case.get('sample_id', '')
            anchor = f'<a href="#{esc(sample)}">{esc(sample)}</a>' if sample in samples else esc(sample)
            title, description = ISSUES.get(case.get('issue'), (case.get('issue', ''), case.get('details', '')))
            methods = case.get('methods', [case.get('method', '')])
            parts.append(f'<li>{anchor} · {esc(" / ".join(LABELS.get(m, m) for m in methods))} · <b>{esc(title)}</b>：{esc(description)}</li>')
        parts.append('</ul>')
    parts.append('<p>六列联系表按各自检测顺序排版，同一序号不代表同一物理行。所有图像等比例显示；点击缩略图可打开完整原文件。状态只表示程序执行状态。恢复阶段耗时不含自动行检测/隔离、IO 或 OCR；DAG 复用阶段会重复出现，不能将全部分支耗时相加当作实测总墙钟时间。运行记录的峰值内存只测了准备进程，独立 OCR 进程的峰值未测量。</p>')
    for sample in samples:
        base = indexed[(sample, 'raw')]
        parts.append(f'<details id="{esc(sample)}"><summary>{esc(sample)} · {esc(base["group"])} · {esc(base["capture_condition"])}</summary>')
        geometry = next((s.get('diagnostics', {}).get('frozen_v2_geometry', {}) for s in indexed[(sample, 'g')].get('stages', []) if s['name'] == 'g'), {})
        if geometry.get('status') == 'skipped':
            parts.append(f'<p class="warning">本页冻结 G 已跳过矫正并保留完整输入与背景，原因：{esc(geometry.get("reason", ""))}。增强可能同时提高布料、纸边、打孔和横线等非文字的对比度；额外自动提议不表示新增或恢复了文字。后续整组行框回退也会完整保留这些误检。</p>')
        if base['group'] == 'synthetic_added_mixed' and base.get('parent_sample_id'):
            parts.append(f'<p>已有照片父输入：{esc(base["parent_sample_id"])}；派生样本另组计分。</p>')
        for case in qa.get('cases', []):
            if case.get('sample_id') == sample:
                title, description = ISSUES.get(case.get('issue'), (case.get('issue', ''), case.get('details', '')))
                parts.append(f'<p class="warning"><b>{esc(title)}</b>：{esc(description)}</p><details><summary>原始图像复核记录与具体数值</summary><p>{esc(case.get("details", ""))}</p></details>')
                parts.append('<p>' + ' · '.join(f'<a href="{url(study, p)}">{esc(Path(p).name)}</a>' for p in case.get('artifacts', []) if (study / p).is_file()) + '</p>')
        parts.append('<h3>固定参照全文</h3><ol>' + ''.join(f'<li class="text">{esc(t)}</li>' for t in base['reference']) + '</ol>')
        parts.append('<div class="scroll"><table><tr><th>分支</th><th>页 CER / WER</th><th>检测 / 参照 / 可用裁图</th><th>状态 / 提取政策</th><th>恢复阶段和（不含检测/隔离、IO、OCR）</th></tr>')
        for method in METHODS:
            r = indexed[(sample, method)]
            elapsed = float(r.get('stage_elapsed_ms', sum(float(s.get('elapsed_ms', 0)) for s in r.get('stages', []))))
            parts.append(f'<tr><th>{LABELS[method]}</th><td>{score(r) if not contacts_only else "OCR 尚未完成"}</td><td>{r["detected_line_count"]}/{r["reference_line_count"]}/{r["usable_crop_count"]}</td><td>{esc(r["status"])} / {esc(r.get("extraction_mode", ""))}</td><td>{elapsed:.2f} ms</td></tr>')
        parts.append('</table></div>' + image(study, sheets[sample], '六分支检测序号联系表', 'sheet'))
        full_sheet = f'image-review/full-frames/{sample}--six-full-frames.png'
        if (study / full_sheet).is_file():
            parts.append(f'<p><a href="{url(study, full_sheet)}">图像复核所用六分支完整页联系表</a></p>')
        parts.append('<div class="images">')
        for method in METHODS:
            parts.append('<div>' + image(study, indexed[(sample, method)].get('final_image_path'), LABELS[method] + '：实际进入检测与 OCR 裁图的完整页') + '</div>')
        parts.append('</div>')
        for method in METHODS:
            r = indexed[(sample, method)]
            parts.append(f'<details><summary>{LABELS[method]}：全部裁图、预测、阶段参数与失败</summary>')
            if r.get('error'):
                parts.append(f'<p class="bad">失败：{esc(r["error"])}；完整参照分母仍保留，未用恒等结果替换。</p>')
            if r.get('isolation_failure'):
                parts.append(f'<p class="warning">联合隔离失败，所有提议统一回退为行框，额外提议仍保留。{esc(r["isolation_failure"])}</p>')
            parts.append(image(study, r.get('proposal_path'), '最终处理图像上的自动行提议'))
            if r.get('final_image_path'):
                seams = str(Path(r['final_image_path']).parent / 'seams.png')
                if (study / seams).is_file():
                    parts.append(image(study, seams, '同一最终像素网格上的联合隔离缝'))
            for key, label in (('body_path', '最终网格正文'), ('seams_path', '联合隔离缝叠图')):
                if r.get(key):
                    parts.append(image(study, r[key], label))
            parts.append('<details><summary>全部冻结阶段诊断、时间与输入/输出数组哈希</summary><pre>' + esc(json.dumps(r.get('stages', []), ensure_ascii=False, indent=2)) + '</pre></details>')
            if r.get('float_image_path'):
                parts.append(f'<p><a href="{url(study, r["float_image_path"])}">最终未量化 float32 数组</a><small>数组 SHA-256：{esc(r.get("float_array_sha256", ""))}；最终 RGB 键：{esc(r.get("final_rgb_key", ""))}</small></p>')
            predictions = ['OCR 尚未完成'] * len(r['crop_paths']) if contacts_only else r['prediction']
            for slot, (path, prediction) in enumerate(zip(r['crop_paths'], predictions), 1):
                parts.append(f'<p><b>检测 {slot}</b></p>' + image(study, path, f'检测 {slot} 原尺寸裁图') + f'<p class="text">{esc(prediction) if prediction else "（空预测，分母保留）"}</p>')
            if not r['crop_paths']:
                parts.append('<p class="bad">零裁图：空页预测，完整参照分母保留。</p>')
            parts.append('</details>')
        parts.append('</details>')
    parts.append('<p>报告只读取既有图像与冻结结果，不运行恢复模型、行检测或 OCR。本轮可验证现有数据上的顺序与集成行为；是否需要补拍取决于下一步是否要检验真实联合退化和独立新页面，不能用额外合成图代替该证据。</p></main></html>')
    target = study / ('IMAGE_QA.html' if contacts_only else 'REPORT.html')
    target.write_text(''.join(parts), encoding='utf-8')
    verification = verify_html(study, target, records, sheets)
    return target, verification


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--contacts-only', action='store_true')
    args = parser.parse_args()
    target, verification = generate(args.study, args.contacts_only)
    print(json.dumps({'report': str(target), 'verification': verification}, ensure_ascii=False))


if __name__ == '__main__':
    main()
