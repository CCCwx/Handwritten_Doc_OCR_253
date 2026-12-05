"""Offline six-branch report for the versioned body/line-extent repair."""

import argparse
import json
from pathlib import Path
from statistics import median

from .combination_report import (METHODS, LABELS, SUBSETS, SUBSET_LABELS, COLORS,
                                 STYLE, esc, pct, image, contact_sheets,
                                 summaries_checked, summary_table, verify_html, sha)


def plots(study, records, summaries, baseline):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np

    output = study / 'figures'
    output.mkdir(exist_ok=True)
    old = {(r['subset'], r['method']): r for r in baseline['summary']}
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    for ax, subset in zip(axes.flat, SUBSETS):
        x = np.arange(6)
        a = [old[(subset, m)]['cer'] * 100 for m in METHODS]
        b = [summaries[(subset, m)]['cer'] * 100 for m in METHODS]
        ax.bar(x - .18, a, .36, color='#b8bec7', label='Previous extraction')
        bars = ax.bar(x + .18, b, .36, color=COLORS, label='Revised extraction')
        ax.bar_label(bars, fmt='%.2f', fontsize=8)
        ax.set_xticks(x, [m.upper() for m in METHODS])
        ax.set(title=subset, ylabel='Full-page CER (%)', ylim=(0, max(a+b)*1.2+1))
        ax.grid(axis='y', alpha=.2)
    axes[0, 0].legend(fontsize=8)
    fig.suptitle('Same restored pixels and fixed OCR; only automatic extraction changes')
    fig.text(.02, .04, 'G: V2 geometry; S: fixed classical shadow removal; B: fixed classical deblur. Grey: official V1 extraction.', fontsize=8)
    fig.text(.02, .015, '3 seen pages; separate/overlapping groups. Reference chars: 4044 / 1838 / 1103 / 1103. All predictions retained.', fontsize=8)
    fig.tight_layout(rect=(0, .07, 1, .95))
    fig.savefig(output / '01-before-after-cer.png', dpi=160)
    plt.close(fig)

    old_records = {(r['sample_id'], r['method']): r for r in baseline['records']}
    samples = list(dict.fromkeys(r['sample_id'] for r in records))
    indexed = {(r['sample_id'], r['method']): r for r in records}
    fig, axes = plt.subplots(1, 2, figsize=(15, 8), sharey=True)
    for ax, method in zip(axes, ('gsb', 'gbs')):
        for i, sample in enumerate(samples):
            a = old_records[(sample, method)]['cer']*100
            b = indexed[(sample, method)]['cer']*100
            ax.plot([a, b], [i, i], color='#9ca5b2')
            ax.scatter(a, i, color='#a7afb8', marker='x')
            ax.scatter(b, i, color=COLORS[METHODS.index(method)])
        ax.set(title=method.upper()+' | x previous; dot revised', xlabel='Full-page CER (%)')
        ax.grid(axis='x', alpha=.2)
    axes[0].set_yticks(range(len(samples)), [s.replace('charles-', '') for s in samples])
    axes[0].invert_yaxis()
    fig.suptitle('Every existing input retained, including regressions and zero-row cases')
    fig.text(.02, .035, 'G: V2 geometry; S: fixed classical shadow removal; B: fixed classical deblur. Official V1 versus final extraction.', fontsize=8)
    fig.text(.02, .01, 'Added-mixed rows derive from the same 3 seen pages; no fresh holdout or universal order claim.', fontsize=8)
    fig.tight_layout(rect=(0, .06, 1, .95))
    fig.savefig(output / '02-paired-full-orders.png', dpi=160)
    plt.close(fig)
    (output / 'figure-data.json').write_text(json.dumps({
        'current_summary': list(summaries.values()), 'previous_summary': baseline['summary'],
        'current_results_sha256': sha(study/'evaluation/results.json'),
        'official_v1_results_sha256': sha(study/'baseline-results.json'),
        'paired_cases': [{'sample_id': s, 'method': m,
                          'previous': {k: old_records[(s,m)][k] for k in ('char_errors','char_count','cer')},
                          'current': {k: indexed[(s,m)][k] for k in ('char_errors','char_count','cer')}}
                         for s in samples for m in ('gsb','gbs')],
        'scope': 'All fixed groups/branches; no pooled14 metric or posthoc exclusion'}, indent=2)+'\n')


def generate(study, contacts_only=False):
    study = Path(study).resolve()
    data = json.loads((study / 'evaluation' / ('plan.json' if contacts_only else 'results.json')).read_text())
    records = data['records']
    indexed = {(r['sample_id'], r['method']): r for r in records}
    samples = list(dict.fromkeys(r['sample_id'] for r in records))
    if len(indexed) != len(records) or len(records) != len(samples)*6:
        raise ValueError('Every input must have exactly six branches')
    manifest = {r['sample_id']: r for r in json.loads((study/'manifest.json').read_text())['records']}
    for r in records:
        if r['reference'] != manifest[r['sample_id']]['lines'] or r['reference_line_count'] != len(r['reference']):
            raise ValueError('Full reference changed')
        if r['expected_count_used'] or r['manual_guides_used_for_detection']:
            raise ValueError('Detection must be image-only')
        if r['detected_line_count'] != len(r['crop_paths']) or len(r['crop_keys']) != len(r['crop_paths']):
            raise ValueError('Detection slots changed')
        if not contacts_only and len(r['prediction']) != len(r['crop_paths']):
            raise ValueError('Prediction count changed')
    start_path = study/'ocr-start-freeze.json'
    if start_path.is_file():
        if contacts_only:
            raise ValueError('Pre-OCR HTML is frozen; generate the final report instead')
        frozen = json.loads(start_path.read_text())['hashes']
        sheets = {sample: f'contact-sheets/{sample}--six-methods.png' for sample in samples}
        for relative in sheets.values():
            if relative not in frozen or sha(study/relative) != frozen[relative]:
                raise ValueError('Frozen QA contact sheet changed: '+relative)
    else:
        sheets = contact_sheets(study, samples, indexed)
    run = json.loads((study/'evaluation/run.json').read_text())
    baseline = json.loads((study/'baseline-results.json').read_text())
    qa = json.loads((study/'image-qa.json').read_text()) if (study/'image-qa.json').exists() else {}
    parts = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
             '<title>Text regions and line boxes in the six-branch evaluation</title><style>'+STYLE+'</style><main><h1>Text regions and line boxes in the six-branch evaluation</h1>',
             '<p>Raw uses the prepared input. G applies frozen V2 geometry, S removes shadows and B reduces blur. GSB and GBS denote G→S→B and G→B→S.</p>',
             '<p class="notice">All six branches use the same revised line extractor on 11 photographs and three semi-synthetic variants of three development pages. Restoration and OCR settings were fixed. The two cohorts are reported separately.</p>',
             '<p>The 84 final restoration arrays and PNGs and the stage records are reused byte for byte. Paper and text support, non-text rejection, word extents, line isolation and OCR were reevaluated. The detector uses no page ID, reference, manual box, expected line count or OCR. Each output pixel comes from the corresponding final restored RGB position or the white fill.</p>',
             '<p>V2 geometry skips ambiguous boundaries. S and B retain their selected settings. Synthetic inputs reuse the parent photograph transform computed before adding shadow and blur. These are known failure cases. The experiment does not test unseen pages or boundary detection under new mixed degradation.</p>',
             '<p class="warning">Full-page CER and WER include extra and missing lines, empty predictions and failures. CER is uncapped. A correct line count can conceal truncated words. The earlier 2.00% V5 CER used native-resolution sampling and a different protocol.</p>']
    documents = ('protocol.json', 'manifest.json', 'evaluation/run.json', 'evaluation/plan.json',
                 'evaluation/results.json', 'baseline-results.json', 'image-qa.json',
                 'pre-ocr-verification.json', 'verification.json', 'ocr-start-freeze.json',
                 'RESULTS.md', 'REPRODUCE.txt', 'test-results.txt')
    parts.append('<p>'+' · '.join(f'<a href="{p}">{p}</a>' for p in documents if (study/p).is_file())+'</p>')
    if contacts_only:
        parts.append('<p class="notice">Pre-OCR image review. Each branch follows its own detection order. New predictions and scores are hidden.</p>')
    else:
        summaries = summaries_checked(data, records)
        old = {(r['subset'], r['method']): r for r in baseline['summary']}
        plots(study, records, summaries, baseline)
        for subset in SUBSETS:
            parts += [f'<h2>{SUBSET_LABELS[subset]}</h2>', summary_table(subset, summaries, records),
                      '<table><tr><th>Branch</th><th>Previous extraction CER</th><th>Revised extraction CER</th><th>Change in character errors</th><th>Detected lines, previous → current</th></tr>']
            for m in METHODS:
                a, b = old[(subset, m)], summaries[(subset, m)]
                parts.append(f'<tr><th>{LABELS[m]}</th><td>{pct(a["cer"])}</td><td>{pct(b["cer"])}</td><td>{b["char_errors"]-a["char_errors"]:+d}</td><td>{a["detected_lines"]} → {b["detected_lines"]}</td></tr>')
            parts.append('</table>')
        for p in ('01-before-after-cer.png', '02-paired-full-orders.png', '03-known-word-crops.png'):
            if not (study/'figures'/p).is_file():
                continue
            parts.append(image(study, 'figures/'+p, p))
        parts.append(f'<p>OCR decoded {data["unique_new_ocr_crops_this_invocation"]} unique new crops in {data["ocr_elapsed_seconds_this_invocation"]:.2f} seconds, excluding model loading and extraction. Cache hits require identical RGB pixels, model and recognition settings.</p>')
    if qa:
        parts.append('<h2>Image review frozen before OCR</h2><p>'+esc(qa.get('decision','See frozen record'))+
                     '. Paper and mat false positives, curved line starts and missed lines under heavy shadows remain. All 10 small windows and seven of 11 larger windows retained all measured foreground. Differences in the other four windows are documented. These windows provide partial foreground evidence.</p>'+
                     '<details><summary>Frozen image review, failures and source hashes</summary><pre>'+esc(json.dumps(qa, ensure_ascii=False, indent=2))+'</pre></details>')
    if contacts_only and (study/'figures/03-known-word-crops.png').is_file():
        parts.append(image(study,'figures/03-known-word-crops.png','Prespecified first and last words in previous and revised crops, shown at equal scale'))
    parts.append('<p>Restoration timings come from the preceding run. New extraction times cover detection and isolation only. Neither measures end-to-end latency. The same detection index can refer to different physical lines across columns.</p>')
    for group in ('real_existing', 'synthetic_added_mixed'):
        values = [r['extraction_elapsed_ms']/1000 for r in records if r['group']==group and 'extraction_elapsed_ms' in r]
        if values:
            parts.append(f'<p>{group} median detection and isolation time per branch: {median(values):.3f} seconds.</p>')
    for sample in samples:
        parts.append(f'<details id="{esc(sample)}"><summary>{esc(sample)}</summary>')
        if not contacts_only:
            parts.append('<details><summary>Fixed full-page reference</summary><ol>'+''.join('<li class="text">'+esc(t)+'</li>' for t in indexed[(sample,'raw')]['reference'])+'</ol></details>')
        parts.append(image(study, sheets[sample], 'Line crops from all six branches', 'sheet'))
        for m in METHODS:
            r = indexed[(sample,m)]
            parts.append(f'<details><summary>{LABELS[m]}: {r["detected_line_count"]} detected / {r["usable_crop_count"]} usable / {esc(r["status"])}'+
                         (f' · CER {pct(r["cer"])}' if not contacts_only else '')+'</summary>')
            parts.append(image(study, r.get('proposal_path'), 'Final restored page and automatic line boxes'))
            if r.get('error') or r.get('isolation_failure'):
                parts.append('<p class="warning">'+esc(r.get('error', r.get('isolation_failure')))+'</p>')
            parts.append('<details><summary>Image evidence and extent diagnostics</summary><pre>'+esc(json.dumps(r.get('detector_diagnostics',{}), ensure_ascii=False, indent=2))+'</pre></details>')
            predictions = ['OCR pending']*len(r['crop_paths']) if contacts_only else r['prediction']
            for i, (p,t) in enumerate(zip(r['crop_paths'],predictions),1):
                parts.append(image(study,p,f'Detection {i}')+'<p class="text">'+esc(t or '(empty prediction)')+'</p>')
            parts.append('</details>')
        parts.append('</details>')
    parts.append('<p>This offline report reads existing results. Generating it does not run restoration or OCR. Browser rendering was not tested.</p></main></html>')
    target = study/('IMAGE_QA.html' if contacts_only else 'REPORT.html')
    target.write_text(''.join(parts), encoding='utf-8')
    verification = verify_html(study,target,records,sheets)
    verification.update(generator_sha256=sha(__file__),
                        shared_helpers_sha256=sha(Path(__file__).with_name('combination_report.py')))
    (study/('image-qa-html-verification.json' if contacts_only else 'html-verification.json')).write_text(
        json.dumps(verification,ensure_ascii=False,indent=2)+'\n')
    return target, verification


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--contacts-only', action='store_true')
    args = parser.parse_args()
    target, verification = generate(args.study,args.contacts_only)
    print(json.dumps({'report':str(target),'verification':verification},ensure_ascii=False))
