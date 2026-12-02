"""Present frozen cross-page results without changing numerical inputs or scores."""
import hashlib
import html
import json
from pathlib import Path
import sys

BASE = Path('/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an')
ROOT = Path('/Users/charleszhng/Documents/Codex/Handwritten_Doc_OCR_253')
S = BASE / 'outputs/geometry-crosspage-v7-20261129'
METHODS = ('raw', 'g', 'gs', 'gb', 'gsb', 'gbs')
LABELS = ('Raw', 'G', 'G→S', 'G→B', 'G→S→B', 'G→B→S')
sys.path.insert(0, str(ROOT))
from framework.ocr import normalize_text


def edit(a, b):
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[-1] + 1, previous[j-1] + (x != y)))
        previous = current
    return previous[-1]


def aggregate(records):
    out = []
    for method, label in zip(METHODS, LABELS):
        rows = [r for r in records if r['method'] == method]
        counts = {k: sum(r[k] for r in rows) for k in ('char_errors', 'char_count', 'word_errors', 'word_count')}
        out.append({'method': method, 'label': label, 'captures': len(rows), **counts,
            'cer': counts['char_errors'] / counts['char_count'],
            'wer': counts['word_errors'] / counts['word_count'],
            'reference_rows': sum(r['reference_line_count'] for r in rows),
            'detected_rows': sum(r['detected_line_count'] for r in rows),
            'usable_rows': sum(r['usable_crop_count'] for r in rows),
            'exact_count_captures': sum(r['reference_line_count'] == r['detected_line_count'] for r in rows),
            'no_rows_or_errors': sum(r['status'] in ('error', 'no_lines') for r in rows)})
    return out


def table(rows, columns):
    return '<table><thead><tr>' + ''.join('<th>' + html.escape(label) + '</th>' for _, label in columns) + '</tr></thead><tbody>' + ''.join(
        '<tr>' + ''.join('<td>' + html.escape(str(row[key])) + '</td>' for key, _ in columns) + '</tr>' for row in rows) + '</tbody></table>'


def score_table(rows):
    return table([{'branch': r['label'], 'cer': f"{r['cer']:.2%} ({r['char_errors']}/{r['char_count']})",
                   'wer': f"{r['wer']:.2%} ({r['word_errors']}/{r['word_count']})",
                   'rows': f"{r['detected_rows']}/{r['reference_rows']}",
                   'exact': f"{r['exact_count_captures']}/{r['captures']}",
                   'fail': r['no_rows_or_errors']} for r in rows],
                 [('branch', '分支'), ('cer', 'CER'), ('wer', 'WER'), ('rows', '检测行/参考行'),
                  ('exact', '行数相同照片'), ('fail', '零行/执行失败')])


def pic(path, caption):
    return f'<figure><img loading="lazy" src="{html.escape(str(path), quote=True)}"><figcaption>{html.escape(caption)}</figcaption></figure>'


def main():
    results = json.loads((S / 'evaluation/results.json').read_text())
    records = results['records']
    manifest = json.loads((S / 'manifest.json').read_text())['records']
    assert len(records) == 84 and len(manifest) == 14
    for r in records:
        ref = normalize_text(' '.join(r['reference']))
        pred = normalize_text(' '.join(r['prediction']))
        assert edit(ref, pred) == r['char_errors'] and len(ref) == r['char_count']
        assert edit(ref.split(), pred.split()) == r['word_errors'] and len(ref.split()) == r['word_count']
    groups = {'all14': records,
              'clear4': [r for r in records if r['capture_condition'] == 'clear'],
              'shadow10': [r for r in records if r['capture_condition'] != 'clear']}
    for page in sorted({r['page_id'] for r in manifest}):
        groups[page] = [r for r in records if r['page_id'] == page]
    for condition in sorted({r['capture_condition'] for r in records if r['capture_condition'] != 'clear'}):
        groups['condition_' + condition] = [r for r in records if r['capture_condition'] == condition]
    for split in ('tuning', 'test'):
        ids = {r['sample_id'] for r in manifest if r['historical_shadow_split'] == split}
        groups['historical_S_' + split] = [r for r in records if r['sample_id'] in ids]
    summaries = {name: aggregate(rows) for name, rows in groups.items()}
    (S / 'report-summary.json').write_text(json.dumps(summaries, indent=2) + '\n')
    figure_dir = S / 'figures'
    figure_dir.mkdir(exist_ok=True)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    pages = sorted({r['page_id'] for r in manifest})
    x = np.arange(len(pages)); width = .125
    fig, ax = plt.subplots(figsize=(11, 5.2), layout='constrained')
    for j, label in enumerate(LABELS):
        ax.bar(x + (j-2.5)*width, [summaries[p][j]['cer']*100 for p in pages], width, label=label)
    ax.set(xticks=x, xticklabels=[p.replace('writer1-', '') for p in pages],
           ylabel='Whole-page CER (%)', xlabel='Physical page (repeated real captures within each page)',
           title='Frozen V7 on four pages unseen by Geometry development')
    ax.legend(ncol=6, loc='upper left'); ax.grid(axis='y', alpha=.2); ax.set_axisbelow(True)
    fig.savefig(figure_dir / '01-crosspage-cer.png', dpi=170); plt.close(fig)
    from PIL import Image, ImageDraw, ImageFont
    sid = 'writer1-p07-shadow-hard'
    index = {(r['sample_id'], r['method']): r for r in records}
    tiles = [(f'inputs/{sid}.png', 'Original complete handwriting'),
             (f'geometry/{sid}/detection-overlay.png', 'Incorrect page boundary: shadow region'),
             (index[sid, 'g']['final_image_path'], 'G output: original text lost'),
             (index[sid, 'g']['proposal_path'], 'Frozen V7 automatic rows on G output')]
    canvas = Image.new('RGB', (1600, 730), '#edf0f4'); draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', 17)
    for j, (path, caption) in enumerate(tiles):
        draw.text((j*400+10, 10), caption, font=font, fill='#203047')
        with Image.open(S / path) as im:
            im = im.convert('RGB'); im.thumbnail((380, 670))
            canvas.paste(im, (j*400+10, 45))
    canvas.save(figure_dir / '02-shadow-false-boundary.png')
    sid = 'writer1-p08-clear'
    raw, gs = index[sid, 'raw'], index[sid, 'gs']
    prefix = Image.new('RGB', (1600, 480), '#edf0f4'); draw = ImageDraw.Draw(prefix)
    for j, label in enumerate(('Original same-row full-width context', 'Raw: automatic OCR crop', 'G→S: automatic OCR crop')):
        draw.text((j*530+10, 10), label, font=font, fill='#203047')
    with Image.open(S / f'inputs/{sid}.png') as source:
        for i in range(3):
            quad = raw['guides_page_xy'][i] + gs['guides_page_xy'][i]
            y0 = max(0, int(min(p[1] for p in quad))-3)
            y1 = min(source.height, int(max(p[1] for p in quad))+4)
            values = [source.crop((0,y0,source.width,y1))]
            for row in (raw, gs):
                with Image.open(S / row['crop_paths'][i]) as im:
                    values.append(im.copy())
            for j, im in enumerate(values):
                im = im.convert('RGB'); im.thumbnail((510, 110))
                prefix.paste(im, (j*530+10, 65+i*135))
    prefix.save(figure_dir / '03-row-prefix-loss.png')
    sections = [
        '<h1>冻结 V7：现有数据跨页面验证</h1>',
        '<p>4 张 Geometry 未见实体页，14 张真实照片，84 个固定分支结果。原图同样经过 V7 自动切行与裁图清理；Raw 表示不做整页 G/S/B 恢复。</p>',
        '<p class="warn">这些页面曾用于去阴影选参或评估，因此不是整个流水线的全盲测试。四页包含两组作者/手机；不证明新作者泛化。所有失败均保留，结果后没有调参或替换分支。</p>',
        '<h2>全部 14 张真实照片</h2>', score_table(summaries['all14']),
        '<p>检测总行数与参考行数相同不能证明逐行找对。没有像素级墨迹真值，不报告保字率或人工框检测精度。</p>',
        pic('figures/01-crosspage-cer.png', '按物理页面汇总的完整 CER；同页重复拍摄相互相关。'),
        '<h2>清晰 4 张与阴影 10 张分别报告</h2>', '<h3>清晰</h3>', score_table(summaries['clear4']),
        '<h3>阴影</h3>', score_table(summaries['shadow10']),
        '<h2>找纸：13 次跳过，1 次错误接受</h2>',
        '<p>跳过时保留输入，不能算成功校正。13 次跳过中，11 张纸边出画；p08-clear 和 p09-clear 两张完整可见纸页也被拒绝。唯一接受的 p07-shadow-hard 将阴影楔形误作纸边，第一行与右侧正文落在框外。此负例在 OCR 前目视确认，继续按原冻结规则计分。本轮不把不同输入适用条件混称为检测失败率。</p>',
        pic('figures/02-shadow-false-boundary.png', '同一个错误校正过程，未用人工角点或原图回退修复。'),
        '<h2>行数正确仍可能裁词</h2><p>p08-clear 的 Raw/G 各检测 8 行，但多行左侧前缀被自动行框排除；G→S 前八行更完整，同时新增右下纸角/桌面纹理假行，G→S→B 也保留该假行。p07-hard 原图分支另漏掉末行 and 32 white labels.，前十行也有左前缀丢失。这些问题按完整参考计入 CER/WER，没有靠人工补框重跑。</p>',
        pic('figures/03-row-prefix-loss.png', 'p08-clear 前三行：原图同高度全宽上下文与两个实际 OCR 裁图。仅显示时缩放以适应版面，推理输入未改变。'),
        '<p>独立重构 594 张实际行图全部逐像素吻合原隔离/清理/切片规则；本轮白化与额外裁边均未触发。这个检查证明执行一致，不能证明文字完整。上述丢字发生在整页变换或自动行框阶段，现有保守清理无法补回框外内容。</p>',
        '<h2>深阴影的组件过滤失效</h2><p>p08 深阴影图在所有六分支中均为零行。只读重放原过滤器后确认：Raw 中 355 个、G→S 中 1021 个通过尺寸/形状条件的组件，全部被“局部背景中位亮度小于 0.48”规则删除。组件数不等于文字数，但这个固定亮度门限使两条链在构造文字行前就没有候选组件。G→S 实际图中正文仍肉眼可见。</p>',
        '<p><a href="component-filter-diagnosis.json">原过滤规则重放计数</a>；未尝试替代门限，未增加 OCR 分支，也未回调参数。</p>',
        '<h2>纸边假行与跨行归属</h2><p>p09-clear 的两个三模块顺序均多检纸边/桌面假行；G→B→S 还把末句的 We 分到前一行，而 G→S→B 的 We 仍在末行。这是逐行视觉诊断，整页连接评分可能掩盖词跨行移动，不能仅凭相同 CER 推断行隔离正确。</p>',
        '<h2>分阴影拍摄条件</h2><p>拍摄条件沿用原标注；曝光、清晰度与构图也可能变化，不是单一物理变量的严格控制。</p>']
    for condition in sorted(k for k in summaries if k.startswith('condition_')):
        sections += ['<h3>' + html.escape(condition.removeprefix('condition_')) + '</h3>', score_table(summaries[condition])]
    sections += ['<h2>页面与既有 S 数据角色</h2>']
    for page in pages:
        sections += ['<h3>' + html.escape(page) + '</h3>', score_table(summaries[page])]
    for split in ('tuning', 'test'):
        sections += ['<h3>历史 S ' + split + ' 页面（均不是本轮选参页）</h3>', score_table(summaries['historical_S_' + split])]
    sections += ['<h2>所有输入与自动预测</h2>', '<p>每条分支完整展示，未挑最佳分支。预测包含额外行；主评分使用全部行按顺序连接后的文本。</p>']
    for row in manifest:
        sid = row['sample_id']
        sections += ['<section><h3>' + html.escape(sid) + '</h3>', '<p>参考：' + html.escape(' '.join(row['lines'])) + '</p>', '<div class="grid">']
        for method, label in zip(METHODS, LABELS):
            r = index[sid, method]
            sections += ['<article><h4>' + label + f" · CER {r['cer']:.2%} · {r['detected_line_count']}/{r['reference_line_count']} 行</h4>"]
            if r.get('proposal_path'):
                sections += [pic(r['proposal_path'], r.get('extraction_mode', '') + ' / ' + r['status'])]
            sections += ['<details><summary>全部预测与行裁图</summary>']
            for i, prediction in enumerate(r['prediction']):
                sections += [f'<p>L{i+1}: ' + html.escape(prediction or '(empty)') + '</p>']
                path = r['crop_paths'][i]
                if path:
                    sections += [pic(path, f'L{i+1}')]
            if not r['prediction']:
                sections += ['<p>无检测行；全部参考文字仍计分。</p>']
            sections += ['</details></article>']
        sections += ['</div></section>']
    sections += ['<h2>复现与限制</h2><ul>',
        '<li><a href="protocol.json">预声明协议</a> · <a href="manifest.json">完整清单/参考/自动 H</a> · <a href="source-acquisition.json">固定版本来源与哈希</a></li>',
        '<li><a href="evaluation/results.json">全部数值与预测</a> · <a href="evaluation/run.json">实际执行配置和耗时范围</a></li>',
        '<li>54 份数值源码与 V7 相同；六分支顺序与配置固定。新 H 独立估计，未使用人工框、预期行数或转录引导处理。</li>',
        '<li>当前验证覆盖新文字、纸张、背景和真实阴影变化，不等于独立的中强透视验证；物理纸张比例未知，未设 A4。</li>',
        '<li>各阶段计时范围不同。G 变换估计含其丢弃的预览 warp；实际 dense render 另记。OCR 内部计时还含缓存写入及计分，不是纯解码或系统延迟。</li>',
        '</ul>']
    css = 'body{font:16px/1.6 system-ui;max-width:1400px;margin:35px auto;padding:0 20px;color:#182b3d}h1,h2{line-height:1.3}h2{margin-top:45px}table{border-collapse:collapse;width:100%;margin:15px 0}td,th{border:1px solid #ccd6df;padding:8px;text-align:left}th{background:#edf2f6}figure{margin:10px 0}img{max-width:100%;height:auto}figcaption{font-size:13px;color:#526575}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}article{border:1px solid #d1d9e0;padding:12px;overflow-wrap:anywhere}.warn{background:#fff2d9;padding:15px}section{border-top:2px solid #d1d9e0;margin-top:35px}@media(max-width:850px){.grid{grid-template-columns:1fr}}'
    target = S / 'REPORT.html'
    target.write_text('<!doctype html><html lang="zh"><meta charset="utf-8"><title>V7 跨页面验证</title><style>' + css + '</style><body>' + '\n'.join(sections) + '</body></html>')
    import re
    links = re.findall(r'(?:src|href)="([^"]+)"', target.read_text())
    assert all((S / html.unescape(link)).is_file() for link in links)
    for link in links:
        if Path(link).suffix.lower() == '.png':
            with Image.open(S / html.unescape(link)) as im:
                im.verify()
    proof = {'passed': True, 'all_84_metrics_independently_recomputed': True,
             'links': len(links), 'broken_links': 0, 'all_linked_png_crc_checked': True,
             'browser_render_checked': False,
             'report_sha256': hashlib.sha256(target.read_bytes()).hexdigest()}
    (S / 'html-verification.json').write_text(json.dumps(proof, indent=2) + '\n')
    print(json.dumps({'report': str(target), 'all14': summaries['all14'], 'verification': proof}), flush=True)


if __name__ == '__main__':
    main()
