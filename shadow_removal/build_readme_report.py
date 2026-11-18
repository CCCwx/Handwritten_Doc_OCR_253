"""Build portable README figures from archived experiment results, without model inference."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'shadow_removal/results'
DATA = RESULTS / 'data'
FIGURES = RESULTS / 'figures'
STUDIES = {
    'pilot': ('outputs/shadow-study-20261114', 'synthetic/records.json'),
    'extension': ('outputs/shadow-extension-study-20261115', 'synthetic-final/records.json'),
}
CORE = ['none', 'fixed', 'stroke_aware', 'docres']
NAMES = {'none': 'Raw', 'fixed': 'Fixed window', 'stroke_aware': 'Stroke-aware', 'docres': 'DocRes'}
COLORS = {'none': '#798694', 'fixed': '#367bb5', 'stroke_aware': '#159b89', 'docres': '#d68135'}


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def archive():
    DATA.mkdir(parents=True, exist_ok=True)
    sources = {}
    for study, (folder, manifest) in STUDIES.items():
        base = ROOT / folder
        for split in ['tuning', 'test']:
            source = base / f'eval-{split}/metrics.json'
            target = DATA / f'{study}-{split}.json'
            shutil.copy2(source, target)
            sources[str(source.relative_to(ROOT)).replace('\\', '/')] = hashlib.sha256(source.read_bytes()).hexdigest()
        source = base / manifest
        metadata = read(source)
        sources[str(source.relative_to(ROOT)).replace('\\', '/')] = hashlib.sha256(source.read_bytes()).hexdigest()
        keys = ['sample_id', 'page_id', 'kind', 'split', 'writer', 'device_model', 'condition',
                'shadow_spec', 'line_boxes', 'source_sha256', 'preparation']
        rows = [{key: row[key] for key in keys if key in row} for row in metadata['records']]
        (DATA / f'{study}-inputs.json').write_text(json.dumps({'records': rows}, indent=2) + '\n', encoding='utf-8')
        source = base / 'tuning-final/frozen.json'
        shutil.copy2(source, DATA / f'{study}-frozen.json')
        sources[str(source.relative_to(ROOT)).replace('\\', '/')] = hashlib.sha256(source.read_bytes()).hexdigest()
    (DATA / 'source-manifest.json').write_text(json.dumps({'sources_sha256': sources,
        'note': 'Saved metrics copied without recomputing restoration or OCR; full image outputs remain local.'}, indent=2) + '\n', encoding='utf-8')


def aggregate(rows):
    chars = sum(row['char_count'] for row in rows)
    words = sum(row['word_count'] for row in rows)
    result = {'photos': len(rows), 'pages': len({row['page_id'] for row in rows}),
              'char_errors': sum(row['char_errors'] for row in rows), 'char_count': chars,
              'word_errors': sum(row['word_errors'] for row in rows), 'word_count': words}
    result['cer'] = result['char_errors'] / chars
    result['wer'] = result['word_errors'] / words
    for key in ['psnr_db', 'ssim']:
        values = [row[key] for row in rows if row[key] is not None]
        result[key] = float(np.mean(values)) if values else None
    return result


def select(rows, method, kind='real_shadow', **fields):
    return [row for row in rows if row['method'] == method and row['kind'] == kind
            and all(row.get(key) == value for key, value in fields.items())]


def save(figure, filename, note):
    import matplotlib.pyplot as plt
    figure.tight_layout(rect=(0, .05, 1, .94))
    figure.text(.015, .015, note, fontsize=10, color='#4b5b69')
    figure.savefig(FIGURES / filename, dpi=180, facecolor='white')
    plt.close(figure)


def horizontal(ax, summaries, key, title):
    multiplier = 100 if key in ['cer', 'wer'] else 1
    values = [summaries[method][key] * multiplier for method in CORE]
    ax.barh(range(4), values, color=[COLORS[method] for method in CORE], height=.65)
    ax.set_yticks(range(4), [NAMES[method] for method in CORE])
    ax.invert_yaxis()
    ax.set_xlim(0, max(values) * 1.23)
    for i, value in enumerate(values):
        label = f'{value:.4f}' if key == 'ssim' else f'{value:.2f}'
        ax.text(value + max(values) * .025, i, label, va='center', fontsize=11)
    ax.set_title(title, fontsize=12)
    ax.grid(axis='x', alpha=.18)
    ax.set_axisbelow(True)


def build(charts_only=False):
    cache = ROOT / '.tmp/matplotlib'
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault('MPLCONFIGDIR', str(cache))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11,
                         'axes.spines.top': False, 'axes.spines.right': False})
    FIGURES.mkdir(parents=True, exist_ok=True)
    tests = {study: read(DATA / f'{study}-test.json')['rows'] for study in STUDIES}
    inputs = {study: {row['sample_id']: row for row in read(DATA / f'{study}-inputs.json')['records']} for study in STUDIES}
    stats = {'real_test': {}, 'synthetic_test': {}, 'extension_conditions': {}, 'extension_ablations': {}}
    for study, rows in tests.items():
        for kind, target in [('real_shadow', 'real_test'), ('synthetic', 'synthetic_test')]:
            stats[target][study] = {method: aggregate(select(rows, method, kind)) for method in CORE}

    fig, axes = plt.subplots(2, 2, figsize=(11.8, 7.8))
    for i, study in enumerate(STUDIES):
        label = 'Camera pilot: 1 held-out page, 3 photos' if study == 'pilot' else 'Phone extension: 2 held-out pages, 6 photos'
        horizontal(axes[i, 0], stats['real_test'][study], 'cer', label + '\nCER (%) - lower is better')
        horizontal(axes[i, 1], stats['real_test'][study], 'wer', label + '\nWER (%) - lower is better')
    fig.suptitle('Real-shadow recognition: two separately calibrated experiments', fontsize=15)
    save(fig, '01_real_test_groups.png', 'Edit-count aggregation within each group. Axis ranges differ; no pooled score or significance claim.')

    conditions = ['shadow_soft', 'shadow_hard', 'shadow_hard_dark']
    for condition in conditions:
        stats['extension_conditions'][condition] = {method: aggregate(select(tests['extension'], method, condition=condition)) for method in CORE}
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 4.9))
    for ax, key in zip(axes, ['cer', 'wer']):
        for j, method in enumerate(CORE):
            positions = np.arange(3) + (j - 1.5) * .19
            values = [stats['extension_conditions'][condition][method][key] * 100 for condition in conditions]
            ax.bar(positions, values, width=.18, color=COLORS[method], label=NAMES[method])
            for x, y in zip(positions, values):
                ax.text(x, y + max(values) * .025, f'{y:.2f}', ha='center', fontsize=8)
        ax.set_xticks(range(3), ['Soft shadow', 'Hard shadow', 'Hard + dark'])
        ax.set_ylabel(key.upper() + ' (%) - lower is better')
        ax.set_ylim(0, ax.get_ylim()[1] * 1.15)
        ax.grid(axis='y', alpha=.18)
        ax.set_axisbelow(True)
    axes[0].legend(ncol=2, fontsize=9)
    fig.suptitle('Phone extension: restoration benefits depend on capture condition', fontsize=15)
    save(fig, '02_extension_conditions.png', 'Two photos from two pages per condition. Labels are capture categories, not calibrated physical severity.')

    methods = ['stroke_aware', 'no_adaptive_window', 'no_mask', 'no_color', 'gamma_095', 'adaptive_only', 'adaptive_mask']
    labels = ['Full stroke-aware', 'Full: fixed window only', 'Full: no text protection', 'Full: shared RGB gain',
              'Full: gamma = 0.95', 'Adaptive window only', 'Adaptive + text protection']
    stats['extension_ablations'] = {method: aggregate(select(tests['extension'], method)) for method in methods}
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 6.4))
    for ax, key in zip(axes, ['cer', 'wer']):
        values = [stats['extension_ablations'][method][key] * 100 for method in methods]
        ax.barh(range(len(methods)), values, color=[COLORS['stroke_aware']] + ['#658bb3'] * (len(methods) - 1))
        ax.set_yticks(range(len(methods)), labels)
        ax.invert_yaxis()
        ax.set_xlim(0, max(values) * 1.30)
        for i, value in enumerate(values):
            count = stats['extension_ablations'][methods[i]]['char_errors' if key == 'cer' else 'word_errors']
            ax.text(value + .035, i, f'{value:.2f}% ({count})', va='center', fontsize=10)
        baseline = stats['real_test']['extension']['fixed'][key] * 100
        ax.axvline(baseline, color=COLORS['fixed'], linestyle='--', label='Fixed baseline')
        ax.set_xlabel(key.upper() + ' - lower is better')
        ax.grid(axis='x', alpha=.18)
        ax.set_axisbelow(True)
    axes[0].legend(loc='lower right', fontsize=9)
    fig.suptitle('Predeclared held-out ablations: 6 real-shadow photos', fontsize=15)
    save(fig, '03_extension_ablations.png', 'Parentheses: edit errors. CER denominator = 2727 characters; WER denominator = 498 words. No post-test reselection.')

    fig, axes = plt.subplots(2, 3, figsize=(14, 7.8))
    for i, study in enumerate(STUDIES):
        for ax, key, name in zip(axes[i], ['cer', 'psnr_db', 'ssim'], ['CER (%) - lower', 'PSNR (dB) - higher', 'SSIM - higher']):
            horizontal(ax, stats['synthetic_test'][study], key, ('Pilot' if study == 'pilot' else 'Extension') + ': ' + name)
    fig.suptitle('Paired synthetic tests: pixel quality and OCR rank methods differently', fontsize=15)
    save(fig, '04_synthetic_metrics.png', 'Pilot: 7 conditions / 1 held-out page. Extension: 14 variants / 2 pages. Pixel metrics use strictly aligned RGB pairs.')

    for index, study in enumerate(STUDIES, 5):
        fig, axes = plt.subplots(3, 3, figsize=(13.6, 10.5))
        for i, factor in enumerate(['darkness', 'coverage', 'softness']):
            for method in CORE:
                points = {}
                for row in select(tests[study], method, 'synthetic'):
                    record = inputs[study][row['sample_id']]
                    condition = row['sample_id'].split('-synthetic-', 1)[1]
                    if condition == 'center' or condition.startswith(factor + '-'):
                        points.setdefault(record['shadow_spec'][factor], []).append(row)
                xs = sorted(points)
                summaries = [aggregate(points[x]) for x in xs]
                for ax, key in zip(axes[i], ['cer', 'psnr_db', 'ssim']):
                    ys = [row[key] * (100 if key == 'cer' else 1) for row in summaries]
                    ax.plot(xs, ys, '-o', color=COLORS[method], label=NAMES[method], markersize=5)
                    ax.set_xlabel(factor)
                    ax.set_ylabel({'cer': 'CER (%) - lower', 'psnr_db': 'PSNR (dB) - higher', 'ssim': 'SSIM - higher'}[key])
                    ax.grid(alpha=.2)
        axes[0, 0].legend(fontsize=9)
        fig.suptitle(('Camera pilot' if study == 'pilot' else 'Phone extension') + ': held-out one-factor synthetic sweeps', fontsize=15)
        save(fig, f'{index:02d}_{study}_sweeps.png', 'Seven conditions share one center. Lines connect measured settings only; page variants are not independent pages.')

    cases = {}
    for study in STUDIES:
        samples = sorted({row['sample_id'] for row in tests[study] if row['kind'] == 'real_shadow'})
        delta = {sample: next(row['char_errors'] for row in tests[study] if row['sample_id'] == sample and row['method'] == 'none') -
                        next(row['char_errors'] for row in tests[study] if row['sample_id'] == sample and row['method'] == 'fixed') for sample in samples}
        cases[study] = {'largest_fixed_gain': max(samples, key=lambda sample: delta[sample]),
                        'largest_fixed_loss': min(samples, key=lambda sample: delta[sample]), 'raw_minus_fixed_errors': delta}
    stats['case_selection'] = cases
    if not charts_only:
        def case(study, sample, filename, title):
            base = ROOT / STUDIES[study][0]
            record = inputs[study][sample]
            boxes = record['line_boxes']
            crop = (max(0, min(box[0] for box in boxes) - 15), max(0, min(box[1] for box in boxes) - 20),
                    max(box[2] for box in boxes) + 15, max(box[3] for box in boxes) + 20)
            fig, axes = plt.subplots(2, 2, figsize=(12, 8))
            for ax, method in zip(axes.flat, CORE):
                with Image.open(base / 'eval-test/restored' / sample / (method + '.png')) as source:
                    bounded = (crop[0], crop[1], min(crop[2], source.width), min(crop[3], source.height))
                    ax.imshow(source.convert('RGB').crop(bounded))
                row = next(row for row in tests[study] if row['sample_id'] == sample and row['method'] == method)
                ax.set_title(f"{NAMES[method]} | CER {row['cer'] * 100:.2f}% | {row['char_errors']} errors", fontsize=12)
                ax.axis('off')
            fig.suptitle(title + '\n' + sample, fontsize=14)
            save(fig, filename, 'Same source-coordinate text region for every method. Original image colors retained; no per-panel contrast adjustment.')
        case('pilot', cases['pilot']['largest_fixed_gain'], '07_pilot_case.png', 'Pilot example: largest reduction in fixed-baseline character errors')
        positive = cases['extension']['largest_fixed_gain']
        case('extension', positive, '08_extension_gain_case.png', 'Extension example: largest reduction in fixed-baseline character errors')
        case('extension', cases['extension']['largest_fixed_loss'], '09_extension_loss_case.png', 'Extension example: largest increase in fixed-baseline character errors')
        base = ROOT / STUDIES['extension'][0]
        fig, axes = plt.subplots(2, 2, figsize=(11, 8))
        paths = [base / 'eval-test/restored' / positive / 'none.png'] + [base / 'report/diagnostics' / positive / (name + '.png') for name in ['background', 'text_mask', 'gain']]
        titles = ['Raw input', 'Estimated background', 'Estimated text mask', 'Gain preview (normalized per image)']
        for ax, path, title in zip(axes.flat, paths, titles):
            with Image.open(path) as source:
                ax.imshow(source.convert('RGB'))
            ax.set_title(title, fontsize=12)
            ax.axis('off')
        fig.suptitle('Stroke-aware diagnostics: ' + positive, fontsize=14)
        save(fig, '10_background_diagnostics.png', 'Mask/background are algorithm estimates, not pixel ground truth. Gain display is normalized; not an absolute cross-image scale.')
    (DATA / 'report-statistics.json').write_text(json.dumps(stats, indent=2) + '\n', encoding='utf-8')
    print('Saved README figures to', FIGURES)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh-snapshots', action='store_true', help='Copy the original saved results into portable JSON snapshots.')
    parser.add_argument('--charts-only', action='store_true', help='Use archived numerical data only; do not read local restoration images.')
    arguments = parser.parse_args()
    if arguments.refresh_snapshots:
        archive()
    build(arguments.charts_only)
