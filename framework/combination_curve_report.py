"""Offline direct comparison of continuous curved-row and previous extraction."""
import argparse
import json
from pathlib import Path

from .combination_report import (METHODS, LABELS, SUBSETS, SUBSET_LABELS, COLORS,
                                STYLE, esc, pct, image, contact_sheets,
                                summaries_checked, summary_table, verify_html, sha)


def plots(study, data, baseline, presentation):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    output = study / 'figures'
    output.mkdir(exist_ok=True)
    old = {(r['subset'], r['method']): r for r in baseline['summary']}
    new = summaries_checked(data, data['records'])
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    for ax, subset in zip(axes.flat, SUBSETS):
        x = np.arange(6)
        a = [old[(subset, m)]['cer'] * 100 for m in METHODS]
        b = [new[(subset, m)]['cer'] * 100 for m in METHODS]
        ax.bar(x - .18, a, .36, color='#b8bec7', label=presentation['previous_label'])
        bars = ax.bar(x + .18, b, .36, color=COLORS, label=presentation['current_label'])
        ax.bar_label(bars, fmt='%.2f', fontsize=8)
        ax.set_xticks(x, [m.upper() for m in METHODS])
        ax.set(title=subset, ylabel='Full-page CER (%)', ylim=(0, max(a+b)*1.2+1))
        ax.grid(axis='y', alpha=.2)
    axes[0, 0].legend(fontsize=8)
    fig.suptitle('Identical restored pixels / fixed OCR; '+presentation['comparison'])
    fig.text(.02, .035, 'G: frozen V2 geometry; S: fixed shadow removal; B: fixed deblur. All predictions, extra/missing rows retained.', fontsize=8)
    fig.text(.02, .012, '3 seen pages; separate/overlapping groups. Reference chars: 4044 / 1838 / 1103 / 1103. No fresh holdout.', fontsize=8)
    fig.tight_layout(rect=(0, .06, 1, .95))
    fig.savefig(output/presentation['figure_name'], dpi=160)
    plt.close(fig)
    (output/'figure-data.json').write_text(json.dumps({
        'previous_summary': baseline['summary'], 'current_summary': data['summary'],
        'previous_results_sha256': sha(study/'baseline-results.json'),
        'current_results_sha256': sha(study/'evaluation/results.json'),
        'scope': presentation['comparison']+'; all24 fixed group/branch rows'}, indent=2)+'\n')


def generate(study, contacts_only=False, presentation=None):
    presentation = presentation or {
        'title': 'Six-branch comparison of curved lines and leading words',
        'previous_label': 'Previous region extraction',
        'current_label': 'Continuous curved extraction',
        'comparison': 'previous region vs curved extraction',
        'figure_name': '01-region-vs-curve-cer.png',
        'baseline_description': 'the previous text-region and line-box detector',
        'policy_description': 'the line continuity test, assignment of strokes to neighboring lines, leading-word coverage and curved separators',
    }
    study = Path(study).resolve()
    data = json.loads((study/'evaluation'/('plan.json' if contacts_only else 'results.json')).read_text())
    records = data['records']
    indexed = {(r['sample_id'], r['method']): r for r in records}
    samples = list(dict.fromkeys(r['sample_id'] for r in records))
    assert len(indexed) == len(records) == len(samples)*6
    manifest = {r['sample_id']: r for r in json.loads((study/'manifest.json').read_text())['records']}
    for r in records:
        assert r['reference'] == manifest[r['sample_id']]['lines']
        assert not r['expected_count_used'] and not r['manual_guides_used_for_detection']
        assert len(r['crop_paths']) == len(r['crop_keys']) == r['detected_line_count']
        if not contacts_only:
            assert len(r['prediction']) == len(r['crop_paths'])
    start = study/'ocr-start-freeze.json'
    if start.exists():
        assert not contacts_only, 'Pre-OCR report is frozen'
        frozen = json.loads(start.read_text())['hashes']
        sheets = {s: f'contact-sheets/{s}--six-methods.png' for s in samples}
        for p in sheets.values():
            assert frozen[p] == sha(study/p), 'Frozen contact changed'
    else:
        sheets = contact_sheets(study, samples, indexed)
    parts = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
             '<title>'+esc(presentation['title'])+'</title><style>'+STYLE+'</style><main><h1>'+esc(presentation['title'])+'</h1>',
             '<p>G applies frozen V2 geometry, S removes shadows and B reduces blur. The six branches are raw, G, G→S, G→B, G→S→B and G→B→S.</p>',
             '<p class="notice">The 11 photographs and three semi-synthetic variants depict three pages used in development. The comparison uses '+esc(presentation['baseline_description'])+' as its baseline. Restoration and OCR settings were fixed. All 84 restored float arrays and PNGs are byte-identical to the baseline and all 154 stage records carry the same diagnostics.</p>',
             '<p>This version revises '+esc(presentation['policy_description'])+'. At runtime the method uses only the processed image and automatic line boxes. It receives no page ID, transcript, reference line count, manual box or OCR output. '+esc(presentation.get('pixel_description', 'Each crop uses RGB values from the same coordinates in the final image or white padding. It requires no second geometric correction.'))+'</p>',
             '<p class="warning">Full-page CER and WER include all references, extra detections, empty predictions, fallbacks and failures. CER can exceed 100%. Photographs and semi-synthetic variants are scored separately. The tilt subsets overlap. All three pages were used in development. Synthetic variants reuse geometry from before degradation. These tests do not establish performance on unseen pages, boundary detection under mixed degradation or transfer of S and B to new full pages.</p>']
    if presentation.get('development_description'):
        parts.append('<p class="warning">'+esc(presentation['development_description'])+'</p>')
    docs = ('protocol.json','manifest.json','evaluation/run.json','evaluation/plan.json','evaluation/results.json',
            'baseline-results.json','secondary-baseline-results.json','development-ledger.json','image-qa.json','pre-ocr-verification.json','verification.json',
            'ocr-start-freeze.json','ocr-resume-freeze.json','io-mirror-before.json',
            'io-mirror-completion.json','runtime-io-cache-before.json','RUNTIME_IO_RECOVERY.md','RESULTS.md','REPRODUCE.txt','test-results.txt')
    parts.append('<p>'+' · '.join(f'<a href="{p}">{p}</a>' for p in docs if (study/p).is_file())+'</p>')
    if contacts_only:
        parts.append('<p>Pre-OCR review. Each column follows its own detection order. Predictions and new scores are hidden.</p>')
    else:
        baseline = json.loads((study/'baseline-results.json').read_text())
        old_cases = {(r['sample_id'], r['method']): r for r in baseline['records']}
        deltas = [r['char_errors'] - old_cases[(r['sample_id'], r['method'])]['char_errors'] for r in records]
        improved, tied, worse = sum(d < 0 for d in deltas), sum(d == 0 for d in deltas), sum(d > 0 for d in deltas)
        parts.append(f'<p class="notice">Across {len(records)} records, CER relative to the immediate baseline improved on {improved}, tied on {tied} and worsened on {worse}. All failures and regressions are included.</p>')
        if worse:
            parts.append('<p class="warning">Some crops produced more OCR errors after cleanup. The full results and case-level limitations are in RESULTS.md.</p>')
        summaries = summaries_checked(data, records)
        old = {(r['subset'],r['method']):r for r in baseline['summary']}
        plots(study, data, baseline, presentation)
        for subset in SUBSETS:
            parts += [f'<h2>{SUBSET_LABELS[subset]}</h2>',summary_table(subset,summaries,records),
                      '<table><tr><th>Method</th><th>Previous CER</th><th>Current CER</th><th>Change in character edits</th></tr>']
            for m in METHODS:
                a,b=old[(subset,m)],summaries[(subset,m)]
                parts.append(f'<tr><th>{LABELS[m]}</th><td>{pct(a["cer"])}</td><td>{pct(b["cer"])}</td><td>{b["char_errors"]-a["char_errors"]:+d}</td></tr>')
            parts.append('</table>')
        secondary = study/'secondary-baseline-results.json'
        if secondary.exists():
            prior = json.loads(secondary.read_text())
            prior_summaries = summaries_checked(prior, prior['records'])
            parts.append('<h2>Secondary baseline (V4)</h2><table><tr><th>Group</th><th>Branch</th><th>V4 CER</th><th>Current CER</th></tr>')
            for subset in SUBSETS:
                for m in METHODS:
                    parts.append(f'<tr><td>{SUBSET_LABELS[subset]}</td><th>{LABELS[m]}</th><td>{pct(prior_summaries[(subset,m)]["cer"])}</td><td>{pct(summaries[(subset,m)]["cer"])}</td></tr>')
            parts.append('</table>')
            prior_cases = {(r['sample_id'], r['method']): r for r in prior['records']}
            parts.append('<h3>Remaining per-image regressions against V4</h3><table><tr><th>Input</th><th>Branch</th><th>Character edits, V4 → current</th></tr>')
            for r in records:
                before = prior_cases[(r['sample_id'], r['method'])]
                if r['char_errors'] > before['char_errors']:
                    parts.append(f'<tr><td>{esc(r["sample_id"])}</td><td>{LABELS[r["method"]]}</td><td>{before["char_errors"]} → {r["char_errors"]}</td></tr>')
            parts.append('</table>')
        ledger = study/'development-ledger.json'
        if ledger.exists():
            development = json.loads(ledger.read_text())
            parts.append('<h2>Development OCR diagnostics (scored separately)</h2><p>'+esc(development['scope'])+'</p><p>'+esc(development.get('target_case_label', ''))+'</p><table><tr><th>Stage</th><th>Variant</th><th>Character edits on target page</th><th>Word edits</th></tr>')
            for arm in development['target_case_arms']:
                parts.append(f'<tr><td>{esc(arm["stage"])}</td><td>{esc(arm["variant"])}</td><td>{arm["char_errors"]}</td><td>{arm["word_errors"]}</td></tr>')
            parts.append('</table>')
        parts.append('<h2>Per-image regressions against the immediate baseline</h2><table><tr><th>Input</th><th>Branch</th><th>Character edits, previous → current</th><th>CER, previous → current</th></tr>')
        for r in records:
            a = old_cases[(r['sample_id'], r['method'])]
            if r['char_errors'] > a['char_errors']:
                parts.append(f'<tr><td>{esc(r["sample_id"])}</td><td>{LABELS[r["method"]]}</td><td>{a["char_errors"]} → {r["char_errors"]}</td><td>{pct(a["cer"])} → {pct(r["cer"])}</td></tr>')
        parts.append('</table><p>Photographs: '+', '.join(
            f'{LABELS[m]} {summaries[("real_all11",m)]["char_errors"]}/{summaries[("real_all11",m)]["char_count"]}={pct(summaries[("real_all11",m)]["cer"])}'
            for m in ('g','gsb','gbs'))+'. These development pages do not establish that every stage should be enabled by default.</p>')
        mixed_a,mixed_b=summaries[('synthetic_mixed3','gsb')],summaries[('synthetic_mixed3','gbs')]
        parts.append(f'<p>Semi-synthetic G→S→B: {mixed_a["char_errors"]}/{mixed_a["char_count"]}={pct(mixed_a["cer"])}, GBS {mixed_b["char_errors"]}/{mixed_b["char_count"]}={pct(mixed_b["cer"])}. The orders differ by {abs(mixed_a["char_errors"]-mixed_b["char_errors"])} character edits on this set.</p>')
        for p in sorted((study/'figures').glob('*.png')):
            parts.append(image(study,str(p.relative_to(study)),p.name))
        resumed = json.loads((study/'ocr-resume-freeze.json').read_text()) if (study/'ocr-resume-freeze.json').exists() else None
        completed = resumed['first_invocation_completed_new_unique'] if resumed else 0
        total = completed + data['unique_new_ocr_crops_this_invocation']
        if resumed:
            assert total == resumed['cumulative_expected_new_unique']
        parts.append(f'<p>{esc(presentation.get("ocr_scope_label", "Unique new OCR crops in this round: "))}{total}. The final invocation added {data["unique_new_ocr_crops_this_invocation"]} and its recognition loop took {data["ocr_elapsed_seconds_this_invocation"]:.2f} seconds. '+
                     (f'A temporary PNG read error interrupted the previous invocation. The cache retained {completed} completed predictions. The remaining inputs were read from a local mirror with matching file hashes, using the same algorithm, pixels and model. ' if resumed else '')+
                     'This timing excludes previous attempts, model loading, cache preparation and line extraction. The restoration times are from the previous run.</p>')
    if (study/'image-qa.json').exists():
        qa=json.loads((study/'image-qa.json').read_text())
        parts.append('<h2>Image review before scoring and remaining failures</h2><p>'+esc(qa.get('decision','See frozen record'))+'</p><details><summary>Full image review</summary><pre>'+esc(json.dumps(qa,ensure_ascii=False,indent=2))+'</pre></details>')
    for sample in samples:
        parts.append(f'<details id="{esc(sample)}"><summary>{esc(sample)}</summary>')
        if not contacts_only:
            parts.append('<details><summary>Full reference</summary><ol>'+''.join('<li>'+esc(t)+'</li>' for t in indexed[(sample,'raw')]['reference'])+'</ol></details>')
        parts.append(image(study,sheets[sample],'Six-branch crops in detection order. Indices need not identify the same physical line.','sheet'))
        for m in METHODS:
            r=indexed[(sample,m)]
            parts.append(f'<details><summary>{LABELS[m]}: {r["detected_line_count"]} detected / {r["usable_crop_count"]} usable / {esc(r["status"])}'+(f' · CER {pct(r["cer"])}' if not contacts_only else '')+'</summary>')
            directory=Path(r['proposal_path']).parent if r.get('proposal_path') else None
            parts.append(image(study,r.get('proposal_path'),'Automatic line proposals'))
            if directory and (study/directory/'seams.png').exists():
                parts.append(image(study,str(directory/'seams.png'),'Curved lines and isolation boundaries'))
            if directory and (study/directory/'cleanup.png').exists():
                parts.append(image(study,str(directory/'cleanup.png'),presentation.get('overlay_description', 'Red marks pixels set to white. Line boxes and sampling are unchanged.')))
            for name in ('isolation.json','proposals.json','cleanup.json'):
                if directory and (study/directory/name).exists():
                    parts.append(f'<a href="{directory/name}">{name}</a> · ')
            if r.get('error') or r.get('isolation_failure'):
                parts.append('<p class="warning">'+esc(r.get('error') or r.get('isolation_failure'))+'</p>')
            for i,p in enumerate(r['crop_paths']):
                parts.append(image(study,p,f'Detection {i+1}'))
                if not contacts_only:
                    parts.append('<p class="text">'+esc(r['prediction'][i] or '(empty prediction)')+'</p>')
            parts.append('</details>')
        parts.append('</details>')
    parts.append('<p>Links and images were checked offline. Browser rendering was not tested. Pixel provenance checks cover only the inspected ink regions.</p></main></html>')
    target=study/('IMAGE_QA.html' if contacts_only else 'REPORT.html')
    target.write_text(''.join(parts),encoding='utf-8')
    check=verify_html(study,target,records,sheets)
    check.update(generator_sha256=sha(__file__),shared_helpers_sha256=sha(Path(__file__).with_name('combination_report.py')),presentation=presentation)
    (study/('image-qa-html-verification.json' if contacts_only else 'html-verification.json')).write_text(json.dumps(check,ensure_ascii=False,indent=2)+'\n')
    return target,check


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study',type=Path,required=True)
    parser.add_argument('--contacts-only',action='store_true')
    args=parser.parse_args()
    target,check=generate(args.study,args.contacts_only)
    print(json.dumps({'report':str(target),'verification':check},ensure_ascii=False))
