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
LABELS = {'raw': 'Raw', 'g': 'G', 'gs': 'G→S', 'gb': 'G→B',
          'gsb': 'G→S→B', 'gbs': 'G→B→S'}
ASCII_LABELS = {'raw': 'RAW', 'g': 'G', 'gs': 'G > S', 'gb': 'G > B',
                'gsb': 'G > S > B', 'gbs': 'G > B > S'}
SUBSETS = ('real_all11', 'real_five_tilts', 'real_medium3', 'synthetic_mixed3')
SUBSET_LABELS = {'real_all11': 'All 11 photographs',
                 'real_five_tilts': 'Five photographs with perspective tilt',
                 'real_medium3': 'Three photographs with moderate perspective',
                 'synthetic_mixed3': 'Three semi-synthetic mixed-degradation variants'}
COLORS = ('#929aa5', '#305f9e', '#45a090', '#ca9b36', '#7855a1', '#cc655b')
ISSUES = {
    'processing_changes_autoquad_terminal_word_truncation': ('Line box truncates the last word after S', 'In line 6 of g01 under strong perspective, the full page retains “the”. G and G→B capture the word, while the other three restored branches retain only “t”. Matching the expected nine lines does not guarantee a complete word.'),
    'processing_changes_autoquad_leading_word_loss': ('Line box misses the first word after B', 'Line 4 of moderate-perspective g02 starts with “The” on the full page. G and G→S retain it, but branches using B miss it. The earlier omissions of “A” and “Three” in lines 2 and 3 remain.'),
    'enhanced_nontext_texture_false_rows_and_uniform_fallback': ('Enhanced background generates false lines and triggers a box fallback', 'On clear g03, G skips correction, leaving the mat and paper edge visible. G→S detects 12 lines, G→S→B and G→B→S detect 11 and fall back to all boxes, and G and G→B detect eight. Scores include false lines, punch holes and mixed lines.'),
    'enhanced_mat_hole_ruling_false_rows': ('Mat texture, punch holes and ruling detected as text', 'G skips the front view of g03. G→S and G→S→B detect nine lines, G→B→S detects 12 and G and G→B detect eight. Extra upper and lower proposals cover non-text texture.'),
    'dotted_ruling_false_rows_and_inherited_leading_word_loss': ('Dotted ruling and missing leading words', 'On moderate-perspective g03, G and G→S detect eight lines, G→B nine, G→S→B 16 and G→B→S ten. Most extra lines follow lower dotted ruling. Box fallback mixes neighboring lines in some branches. Previously missing first words remain.'),
    'known_curved_row_guide_failure_plus_dotted_ruling_false_rows': ('Cropped words and false lines under strong perspective', 'Straight guides clip curved writing and mix lines on strong-perspective g03. Branches using B also detect ruling and punch-hole fragments. This case uses the frozen page geometry and is separate from the historical folded DocRes field.'),
    'added_mixed_partial_rows_and_one_unsupported_detection': ('Missing lines and an unusable proposal on mixed g01', 'Raw, G and G→B retain shadows and miss lines or add false lines. Branches using S detect nine lines. The twelfth G→B proposal has no assigned strokes and its prediction slot stays empty.'),
    'added_mixed_zero_text_detections_and_residual_quad_loss': ('No detected text and clipped leading words on mixed g02', 'Raw detects a patch of fabric, G and G→B detect zero lines, and branches using S detect eight but miss “A” and “Three” in lines 2 and 3. All branches use the full reference denominator.'),
    'added_mixed_zero_detections_and_inherited_leading_word_loss': ('Zero detections and missing leading words on mixed g03', 'Raw, G and G→B detect no lines. Branches using S detect eight with missing leading words. Visible corrections and ruling do not establish that every ink pixel was preserved.'),
}
FIGURE_CAPTIONS = {'01-group-cer.png': 'Results for the four specified cohorts. Photographs and semi-synthetic variants are scored separately.',
                   '02-paired-order-per-case.png': 'G and both complete orders for each input, including regressions',
                   '03-real-vs-added-mixed.png': 'Moderate-perspective photographs and their derived mixed-degradation inputs',
                   '04-pre-ocr-negative-cases.png': 'Negative cases chosen before OCR. G branches share a proposal window, and raw uses its own. The lower panels enlarge the original crop ends.'}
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
        return f'<p class="bad">{esc(label)} was not generated or this branch failed</p>'
    target = url(study, relative)
    return (f'<a href="{target}" target="_blank" rel="noopener"><img class="{css}" '
            f'loading="lazy" src="{target}" alt="{esc(label)} (open at full size)"></a>'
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
        return 'OCR pending'
    return (f'<b>{pct(record["cer"])}</b> / {pct(record["wer"])}'
            f'<small>Character errors {record["char_errors"]}/{record["char_count"]}, '
            f'Word errors {record["word_errors"]}/{record["word_count"]}</small>')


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
    parts = ['<div class="scroll"><table><tr><th>Method</th><th>Page CER / WER</th><th>Detected / reference lines</th>'
             '<th>Photographs with matching counts</th><th>Sum of absolute line-count errors</th><th>Usable crops</th><th>Execution failures or zero lines / all-box fallbacks</th></tr>']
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
    parts = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
             f'<title>Matched G/S/B order study</title><style>{STYLE}</style><main><h1>Order of classical shadow removal and deblurring</h1>',
             '<p class="notice">G applies frozen V2 geometry and retains the input when page boundaries are unreliable. S and B are the fixed classical shadow-removal and deblurring methods. The six branches are raw, G, G→S, G→B, G→S→B and G→B→S. The study reports 11 photographs of three development pages separately from three semi-synthetic variants of their moderate-perspective views.</p>',
             '<p><b>Pixel protocol. </b>The prepared page has a 1280-pixel long edge. G runs on that grid and passes float RGB arrays to the subsequent stages without intermediate 8-bit quantization. Semi-synthetic variants reuse the homography computed before degradation. This controls G while testing the order and downstream line detection. The final image is quantized once to PNG8 for detection, isolation and OCR. V5 used native-resolution sampling for its 2.00% CER and requires a separate baseline.</p>',
             '<p><b>Frozen restoration settings. </b>S uses stroke_aware from extension-frozen.json, with stroke-width multiplier 6 and smoothing σ=3. B uses adaptive_rl from pilot_selected.json with automatic PSF selection, 384-pixel tiles, 64-pixel overlap, at most 35 iterations and frozen TV and stopping rules. S did not beat its fixed baseline on every earlier case. B was calibrated on grayscale text and applied here to RGB. Changing the order changes the inputs to mask, stroke-width and PSF estimation and to line detection. The measured differences cover the full pipeline.</p>',
             '<p>S and B run on the CPU. OCR uses the same local TrOCR model, processor and decoding settings. Cache reuse requires identical crop shape and RGB bytes, model files, recognition source and settings. The run record lists versions, hashes and parameters.</p>',
             '<p class="warning">Full-page CER and WER concatenate all reference and predicted lines in reading order. Extra lines, missing lines, empty predictions and failed branches contribute to the scores. CER can exceed 100%. Detection receives no transcript, manual boxes or expected line count. The three derived pages add a fixed shadow and Gaussian blur (σ=1.2) to existing views. They provide no independent pages, real joint degradations or clean reference for real-image PSNR.</p>']
    documents = [('manifest.json', 'Input manifest'), ('evaluation/plan.json', 'All planned crops'),
                 ('evaluation/run.json', 'Configuration, provenance and run record'), ('evaluation/results.json', 'Results and predictions'),
                 ('configs/shadow.json', 'Frozen shadow settings'), ('configs/deblur.json', 'Frozen deblur settings'),
                 ('configs/iteration-table.json', 'Frozen deblur iteration table'),
                 ('config-provenance.json', 'Parameter selection'), ('protocol.json', 'Matched protocol'),
                 ('input-review.json', 'Inputs and derived variants'),
                 ('historical-run.json', 'Historical model and cache provenance'),
                 ('config.json', 'Fixed configuration'), ('configs.json', 'Fixed configuration'), ('configuration.json', 'Fixed configuration'),
                 ('pre-ocr-verification.json', 'Pre-OCR verification'), ('verification.json', 'Independent final verification'),
                 ('REPRODUCE.txt', 'Reproduction commands'), ('RESULTS.md', 'Results'), ('summary.json', 'Independent summaries'),
                 ('OPTIONAL_REAL_MIXED_CAPTURE.md', 'Optional capture protocol for real mixed degradation'),
                 ('image-qa.json', 'Pre-OCR image review'), ('IMAGE_QA_NOTES.md', 'Image review notes'),
                 ('image-review/README.md', 'Image evidence'), ('image-review/proof-index.json', 'Review evidence index'),
                 ('image-review/actual-pixel-review.json', 'Pixel provenance'),
                 ('stage-diagnostics-summary.json', 'Stage diagnostics'),
                 ('ocr-start-freeze.json', 'Frozen OCR input record'),
                 ('html-verification.json', 'Offline HTML integrity check')]
    parts.append('<p>' + ' · '.join(f'<a href="{url(study, p)}">{esc(label)}</a>' for p, label in documents if (study / p).is_file()) + '</p>')
    run_path = study / 'evaluation/run.json'
    if run_path.is_file():
        run = json.loads(run_path.read_text())
        metadata = {k: run[k] for k in ('shadow_config', 'deblur_config', 'config_sha256', 'python', 'dependencies', 'ocr', 'model_files_sha256', 'peak_rss', 'peak_rss_units', 'timing_scope', 'cache_policy') if k in run}
        if 'peak_rss' in metadata:
            metadata['peak_rss_scope'] = 'Peak RSS covers the preparation process only. OCR ran separately and its peak memory was not measured.'
        parts.append('<details><summary>Frozen parameters, recognition model and environment</summary><pre>' + esc(json.dumps(metadata, ensure_ascii=False, indent=2)) + '</pre></details>')
    stage_path = study / 'stage-diagnostics-summary.json'
    if stage_path.is_file():
        stages = json.loads(stage_path.read_text())['records']
        parts.append('<h2>Recorded restoration times and adaptive settings</h2><table><tr><th>Cohort / order</th><th>Median recorded stage time</th><th>Gaussian / motion PSF tiles in B</th><th>Window range for S</th></tr>')
        for group, label in (('real_existing', '11 photographs'), ('synthetic_added_mixed', 'Three semi-synthetic variants')):
            for method in ('gsb', 'gbs'):
                rows = [r for r in stages if r['group'] == group and r['method'] == method]
                if not rows:
                    continue
                seconds = median(r['stage_elapsed_ms'] for r in rows) / 1000
                kinds = [r.get('selected_psf_kinds', {}) for r in rows]
                windows = [r['shadow_window'] for r in rows if 'shadow_window' in r]
                parts.append(f'<tr><th>{label} · {LABELS[method]}</th><td>{seconds:.2f} s</td><td>{sum(k.get("gaussian", 0) for k in kinds)} / {sum(k.get("motion", 0) for k in kinds)}</td><td>{min(windows) if windows else "—"}–{max(windows) if windows else "—"} px</td></tr>')
        parts.append('</table><small>Times sum recorded restoration stages on this machine. They exclude line detection, isolation, I/O and OCR. G includes field construction and rendering with a fixed H but excludes boundary detection. Shared stages must be counted only once. The fixed algorithms choose windows and PSFs from their inputs. These choices alone cannot explain the difference in CER.</small>')
    if contacts_only:
        parts.append('<p class="notice">Pre-OCR image review. All branches and automatic detections are shown. OCR predictions and scores are hidden.</p>')
    else:
        for subset in SUBSETS:
            parts += [f'<h2>{SUBSET_LABELS[subset]}</h2>', summary_table(subset, summaries, records)]
        real_a, real_b = (summaries[('real_all11', m)] for m in ('gsb', 'gbs'))
        mixed_a, mixed_b = (summaries[('synthetic_mixed3', m)] for m in ('gsb', 'gbs'))
        real_g, mixed_g, mixed_s = (summaries[(s, m)] for s, m in [('real_all11', 'g'), ('synthetic_mixed3', 'g'), ('synthetic_mixed3', 'gs')])
        parts.append(f'<p class="notice">Across the 11 photographs, CER for G alone was {pct(real_g["cer"])}, G→S→B {pct(real_a["cer"])} ({real_a["char_errors"]}/{real_a["char_count"]}), and G→B→S {pct(real_b["cer"])} ({real_b["char_errors"]}/{real_b["char_count"]}). Across the three mixed variants, G was {pct(mixed_g["cer"])}, G→S {pct(mixed_s["cer"])}, and the two complete orders {pct(mixed_a["cer"])} and {pct(mixed_b["cer"])}. The case table includes improvements, regressions and failures for each fixed branch.</p>')
        if real_a['cer'] > real_g['cer'] and real_b['cer'] > real_g['cer']:
            parts.append('<p class="warning">Both complete orders produced more character errors than G alone across the 11 photographs. Some individual tilted or mixed-degradation inputs benefited from additional stages.</p>')
        if 'ocr_elapsed_seconds_this_invocation' in data:
            parts.append(f'<p>This invocation recognized {data["unique_new_ocr_crops_this_invocation"]} unique new crops. Its recognition loop took {data["ocr_elapsed_seconds_this_invocation"]:.2f} seconds including crop reads, cache writes and page scoring, excluding model initialization and image preparation. Memory figures cover the separate preparation process.</p>')
        parts.append('<h2>Module order by input</h2><div class="scroll"><table><tr><th>Input / cohort</th><th>G CER</th><th>G→S→B CER</th><th>G→B→S CER</th><th>Character error difference (GSB − GBS)</th></tr>')
        for sample in samples:
            base, a, b = (indexed[(sample, m)] for m in ('g', 'gsb', 'gbs'))
            parts.append(f'<tr><th><a href="#{esc(sample)}">{esc(sample)}</a><small>{esc(base["group"])}</small></th><td>{score(base)}</td><td>{score(a)}</td><td>{score(b)}</td><td>{a["char_errors"] - b["char_errors"]:+d}</td></tr>')
        parts.append('</table></div>')
        parts.append('<h2>Figures and source images</h2><p><a href="figures/figure-data.json">Figure data and provenance</a></p>')
    if contacts_only:
        parts.append('<h2>Images before OCR</h2>')
    for name, caption in FIGURE_CAPTIONS.items():
        if (not contacts_only or name.startswith(('03-', '04-'))) and (study / 'figures' / name).is_file():
            parts.append(image(study, f'figures/{name}', caption))
    if qa.get('cases'):
        parts.append('<h2>Failure cases recorded before OCR</h2><p class="warning">Image review recorded these problems before recognition. All cases remain in the scores.</p><ul>')
        for case in qa['cases']:
            sample = case.get('sample_id', '')
            anchor = f'<a href="#{esc(sample)}">{esc(sample)}</a>' if sample in samples else esc(sample)
            title, description = ISSUES.get(case.get('issue'), (case.get('issue', ''), case.get('details', '')))
            methods = case.get('methods', [case.get('method', '')])
            parts.append(f'<li>{anchor} · {esc(" / ".join(LABELS.get(m, m) for m in methods))} · <b>{esc(title)}</b>: {esc(description)}</li>')
        parts.append('</ul>')
    parts.append('<p>Each contact-sheet column follows its own detection order. The same index may represent a different physical line. Select a thumbnail to open its original file. Status reflects execution only. Restoration timings exclude extraction, I/O and OCR. Branches share stages, so summing branch times double-counts work. Only the preparation process has a peak memory measurement.</p>')
    for sample in samples:
        base = indexed[(sample, 'raw')]
        parts.append(f'<details id="{esc(sample)}"><summary>{esc(sample)} · {esc(base["group"])} · {esc(base["capture_condition"])}</summary>')
        geometry = next((s.get('diagnostics', {}).get('frozen_v2_geometry', {}) for s in indexed[(sample, 'g')].get('stages', []) if s['name'] == 'g'), {})
        if geometry.get('status') == 'skipped':
            parts.append(f'<p class="warning">G retained the full input and background for this page. Recorded reason: {esc(geometry.get("reason", ""))}. Enhancement can increase contrast in fabric, paper edges, punch holes and ruling. Extra proposals can reflect that texture and are retained during all-box fallback.</p>')
        if base['group'] == 'synthetic_added_mixed' and base.get('parent_sample_id'):
            parts.append(f'<p>Parent photograph: {esc(base["parent_sample_id"])}. This derived input is scored separately.</p>')
        for case in qa.get('cases', []):
            if case.get('sample_id') == sample:
                title, description = ISSUES.get(case.get('issue'), (case.get('issue', ''), case.get('details', '')))
                parts.append(f'<p class="warning"><b>{esc(title)}</b>: {esc(description)}</p><details><summary>Original image review and measurements</summary><p>{esc(case.get("details", ""))}</p></details>')
                parts.append('<p>' + ' · '.join(f'<a href="{url(study, p)}">{esc(Path(p).name)}</a>' for p in case.get('artifacts', []) if (study / p).is_file()) + '</p>')
        parts.append('<h3>Fixed full reference</h3><ol>' + ''.join(f'<li class="text">{esc(t)}</li>' for t in base['reference']) + '</ol>')
        parts.append('<div class="scroll"><table><tr><th>Branch</th><th>Page CER / WER</th><th>Detected / reference / usable</th><th>Status / extraction policy</th><th>Restoration time (excludes extraction, I/O and OCR)</th></tr>')
        for method in METHODS:
            r = indexed[(sample, method)]
            elapsed = float(r.get('stage_elapsed_ms', sum(float(s.get('elapsed_ms', 0)) for s in r.get('stages', []))))
            parts.append(f'<tr><th>{LABELS[method]}</th><td>{score(r) if not contacts_only else "OCR pending"}</td><td>{r["detected_line_count"]}/{r["reference_line_count"]}/{r["usable_crop_count"]}</td><td>{esc(r["status"])} / {esc(r.get("extraction_mode", ""))}</td><td>{elapsed:.2f} ms</td></tr>')
        parts.append('</table></div>' + image(study, sheets[sample], 'Six-branch contact sheet in detection order', 'sheet'))
        full_sheet = f'image-review/full-frames/{sample}--six-full-frames.png'
        if (study / full_sheet).is_file():
            parts.append(f'<p><a href="{url(study, full_sheet)}">Six full pages used for image review</a></p>')
        parts.append('<div class="images">')
        for method in METHODS:
            parts.append('<div>' + image(study, indexed[(sample, method)].get('final_image_path'), LABELS[method] + ' full page used for detection and OCR cropping') + '</div>')
        parts.append('</div>')
        for method in METHODS:
            r = indexed[(sample, method)]
            parts.append(f'<details><summary>{LABELS[method]} crops, predictions, stage settings and failures</summary>')
            if r.get('error'):
                parts.append(f'<p class="bad">Failure: {esc(r["error"])}. The full reference remains in the denominator. The failed result was not replaced with an identity output.</p>')
            if r.get('isolation_failure'):
                parts.append(f'<p class="warning">Joint isolation failed. All proposals use the box fallback and the extra proposals are retained.{esc(r["isolation_failure"])}</p>')
            parts.append(image(study, r.get('proposal_path'), 'Automatic line proposals on the final restored image'))
            if r.get('final_image_path'):
                seams = str(Path(r['final_image_path']).parent / 'seams.png')
                if (study / seams).is_file():
                    parts.append(image(study, seams, 'Joint isolation seams on the final pixel grid'))
            for key, label in (('body_path', 'Text region on the final grid'), ('seams_path', 'Joint isolation overlay')):
                if r.get(key):
                    parts.append(image(study, r[key], label))
            parts.append('<details><summary>Frozen stage diagnostics, timing and input/output array hashes</summary><pre>' + esc(json.dumps(r.get('stages', []), ensure_ascii=False, indent=2)) + '</pre></details>')
            if r.get('float_image_path'):
                parts.append(f'<p><a href="{url(study, r["float_image_path"])}">Final unquantized float32 array</a><small>Array SHA-256: {esc(r.get("float_array_sha256", ""))}. Final RGB key: {esc(r.get("final_rgb_key", ""))}</small></p>')
            predictions = ['OCR pending'] * len(r['crop_paths']) if contacts_only else r['prediction']
            for slot, (path, prediction) in enumerate(zip(r['crop_paths'], predictions), 1):
                parts.append(f'<p><b>Detection {slot}</b></p>' + image(study, path, f'Detection {slot} full-resolution crop') + f'<p class="text">{esc(prediction) if prediction else "(empty prediction, full denominator retained)"}</p>')
            if not r['crop_paths']:
                parts.append('<p class="bad">Zero crops. The page prediction is empty and the full reference remains in the denominator.</p>')
            parts.append('</details>')
        parts.append('</details>')
    parts.append('<p>This report reads stored images and frozen results. Real captures with joint degradation and independent pages would be needed to test whether the order transfers beyond these inputs.</p></main></html>')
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
