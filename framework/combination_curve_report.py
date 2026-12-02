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
        'title': '曲线行与首词修复：六分支对比',
        'previous_label': 'Previous region extraction',
        'current_label': 'Continuous curved extraction',
        'comparison': 'previous region vs curved extraction',
        'figure_name': '01-region-vs-curve-cer.png',
        'baseline_description': '上一轮正文区域修复',
        'policy_description': '曲线行的位置连续性、邻行归属、行首范围与曲线分隔',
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
    parts = ['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
             '<title>'+esc(presentation['title'])+'</title><style>'+STYLE+'</style><main><h1>'+esc(presentation['title'])+'</h1>',
             '<p>G＝冻结 V2 几何；S＝固定去阴影；B＝固定去模糊。六分支为 raw / G / G→S / G→B / G→S→B / G→B→S。</p>',
             '<p class="notice">现有11张实拍与3张半合成变体，只有3张已见物理页面。与'+esc(presentation['baseline_description'])+'直接比较；不补拍、不调恢复模块或OCR。84份恢复浮点数组和PNG逐字节复用，154条阶段诊断内容相同。</p>',
             '<p>本轮统一修订'+esc(presentation['policy_description'])+'。运行时输入仅为处理后的图像和自动检测行框，不接收页名、转录、预期行数、人工框或OCR。'+esc(presentation.get('pixel_description', '裁图保留最终处理图同一位置RGB或白色，不做第二次图像校正。'))+'</p>',
             '<p class="warning">全页CER/WER保留全部参考、额外检测、空预测、回退与失败，CER不截到100%。实拍与半合成分开，倾斜子集重叠。三页均用于开发，没有新页面泛化验证。半合成沿用加退化前的G，不验证混合退化下找纸边；S/B整页迁移局限保留。</p>']
    if presentation.get('development_description'):
        parts.append('<p class="warning">'+esc(presentation['development_description'])+'</p>')
    docs = ('protocol.json','manifest.json','evaluation/run.json','evaluation/plan.json','evaluation/results.json',
            'baseline-results.json','secondary-baseline-results.json','development-ledger.json','image-qa.json','pre-ocr-verification.json','verification.json',
            'ocr-start-freeze.json','ocr-resume-freeze.json','io-mirror-before.json',
            'io-mirror-completion.json','runtime-io-cache-before.json','RUNTIME_IO_RECOVERY.md','RESULTS.md','REPRODUCE.txt','test-results.txt')
    parts.append('<p>'+' · '.join(f'<a href="{p}">{p}</a>' for p in docs if (study/p).is_file())+'</p>')
    if contacts_only:
        parts.append('<p>识别前图像复核：不显示预测或新CER，各列按自身检测顺序排列。</p>')
    else:
        baseline = json.loads((study/'baseline-results.json').read_text())
        old_cases = {(r['sample_id'], r['method']): r for r in baseline['records']}
        deltas = [r['char_errors'] - old_cases[(r['sample_id'], r['method'])]['char_errors'] for r in records]
        improved, tied, worse = sum(d < 0 for d in deltas), sum(d == 0 for d in deltas), sum(d > 0 for d in deltas)
        parts.append(f'<p class="notice">相对直接基线，全部{len(records)}条结果按CER：{improved}改善、{tied}相同、{worse}退化。全部失败和退化均保留计分。</p>')
        if worse:
            parts.append('<p class="warning">本轮存在OCR退化；视觉上更干净不能直接推出识别更准确，暂不能把本轮清理当作默认OCR升级。完整结论和逐项局限见RESULTS.md。</p>')
        summaries = summaries_checked(data, records)
        old = {(r['subset'],r['method']):r for r in baseline['summary']}
        plots(study, data, baseline, presentation)
        for subset in SUBSETS:
            parts += [f'<h2>{SUBSET_LABELS[subset]}</h2>',summary_table(subset,summaries,records),
                      '<table><tr><th>方法</th><th>上一轮CER</th><th>本轮CER</th><th>字符编辑变化</th></tr>']
            for m in METHODS:
                a,b=old[(subset,m)],summaries[(subset,m)]
                parts.append(f'<tr><th>{LABELS[m]}</th><td>{pct(a["cer"])}</td><td>{pct(b["cer"])}</td><td>{b["char_errors"]-a["char_errors"]:+d}</td></tr>')
            parts.append('</table>')
        secondary = study/'secondary-baseline-results.json'
        if secondary.exists():
            prior = json.loads(secondary.read_text())
            prior_summaries = summaries_checked(prior, prior['records'])
            parts.append('<h2>第二基线V4（保留在主实验之前的版本）</h2><table><tr><th>组</th><th>分支</th><th>V4 CER</th><th>本轮CER</th></tr>')
            for subset in SUBSETS:
                for m in METHODS:
                    parts.append(f'<tr><td>{SUBSET_LABELS[subset]}</td><th>{LABELS[m]}</th><td>{pct(prior_summaries[(subset,m)]["cer"])}</td><td>{pct(summaries[(subset,m)]["cer"])}</td></tr>')
            parts.append('</table>')
            prior_cases = {(r['sample_id'], r['method']): r for r in prior['records']}
            parts.append('<h3>相对V4仍保留的逐图退化</h3><table><tr><th>输入</th><th>分支</th><th>V4→本轮字符编辑</th></tr>')
            for r in records:
                before = prior_cases[(r['sample_id'], r['method'])]
                if r['char_errors'] > before['char_errors']:
                    parts.append(f'<tr><td>{esc(r["sample_id"])}</td><td>{LABELS[r["method"]]}</td><td>{before["char_errors"]} → {r["char_errors"]}</td></tr>')
            parts.append('</table>')
        ledger = study/'development-ledger.json'
        if ledger.exists():
            development = json.loads(ledger.read_text())
            parts.append('<h2>开发性OCR诊断（不加入主表分母）</h2><p>'+esc(development['scope'])+'</p><p>'+esc(development.get('target_case_label', ''))+'</p><table><tr><th>阶段</th><th>变体</th><th>目标页字符编辑</th><th>词编辑</th></tr>')
            for arm in development['target_case_arms']:
                parts.append(f'<tr><td>{esc(arm["stage"])}</td><td>{esc(arm["variant"])}</td><td>{arm["char_errors"]}</td><td>{arm["word_errors"]}</td></tr>')
            parts.append('</table>')
        parts.append('<h2>相对直接基线的全部逐图退化（保留计分）</h2><table><tr><th>输入</th><th>分支</th><th>旧→新字符编辑</th><th>旧→新CER</th></tr>')
        for r in records:
            a = old_cases[(r['sample_id'], r['method'])]
            if r['char_errors'] > a['char_errors']:
                parts.append(f'<tr><td>{esc(r["sample_id"])}</td><td>{LABELS[r["method"]]}</td><td>{a["char_errors"]} → {r["char_errors"]}</td><td>{pct(a["cer"])} → {pct(r["cer"])}</td></tr>')
        parts.append('</table><p>实拍：'+'；'.join(
            f'{LABELS[m]} {summaries[("real_all11",m)]["char_errors"]}/{summaries[("real_all11",m)]["char_count"]}={pct(summaries[("real_all11",m)]["cer"])}'
            for m in ('g','gsb','gbs'))+'。不能由这批已见页面默认全开。</p>')
        mixed_a,mixed_b=summaries[('synthetic_mixed3','gsb')],summaries[('synthetic_mixed3','gbs')]
        parts.append(f'<p>半合成GSB {mixed_a["char_errors"]}/{mixed_a["char_count"]}={pct(mixed_a["cer"])}；GBS {mixed_b["char_errors"]}/{mixed_b["char_count"]}={pct(mixed_b["cer"])}；差{abs(mixed_a["char_errors"]-mixed_b["char_errors"])}次字符编辑，没有通用顺序结论。</p>')
        for p in sorted((study/'figures').glob('*.png')):
            parts.append(image(study,str(p.relative_to(study)),p.name))
        resumed = json.loads((study/'ocr-resume-freeze.json').read_text()) if (study/'ocr-resume-freeze.json').exists() else None
        completed = resumed['first_invocation_completed_new_unique'] if resumed else 0
        total = completed + data['unique_new_ocr_crops_this_invocation']
        if resumed:
            assert total == resumed['cumulative_expected_new_unique']
        parts.append(f'<p>{esc(presentation.get("ocr_scope_label", "整轮新增唯一OCR裁图"))}{total}；最后一次调用新增{data["unique_new_ocr_crops_this_invocation"]}，其识别循环{data["ocr_elapsed_seconds_this_invocation"]:.2f}秒。'+
                     (f'前次因临时PNG读取错误中断，已完成的{completed}个预测按原字节缓存继续；剩余输入移入逐文件SHA相同的本机临时副本运行。算法、图像和模型未改。' if resumed else '')+
                     '上述时长不含前次调用、模型加载、缓存准备或切行，不是总耗时或速度收益。G/S/B处理阶段耗时沿用上轮值。</p>')
    if (study/'image-qa.json').exists():
        qa=json.loads((study/'image-qa.json').read_text())
        parts.append('<h2>评分前图像检查及残余失败</h2><p>'+esc(qa.get('decision','见冻结记录'))+'</p><details><summary>完整QA</summary><pre>'+esc(json.dumps(qa,ensure_ascii=False,indent=2))+'</pre></details>')
    for sample in samples:
        parts.append(f'<details id="{esc(sample)}"><summary>{esc(sample)}</summary>')
        if not contacts_only:
            parts.append('<details><summary>完整参考</summary><ol>'+''.join('<li>'+esc(t)+'</li>' for t in indexed[(sample,'raw')]['reference'])+'</ol></details>')
        parts.append(image(study,sheets[sample],'六分支实际裁图（检测编号不是物理行配准）','sheet'))
        for m in METHODS:
            r=indexed[(sample,m)]
            parts.append(f'<details><summary>{LABELS[m]}：{r["detected_line_count"]}检测 / {r["usable_crop_count"]}可用 / {esc(r["status"])}'+(f' · CER {pct(r["cer"])}' if not contacts_only else '')+'</summary>')
            directory=Path(r['proposal_path']).parent if r.get('proposal_path') else None
            parts.append(image(study,r.get('proposal_path'),'自动提议'))
            if directory and (study/directory/'seams.png').exists():
                parts.append(image(study,str(directory/'seams.png'),'曲线行与隔离边界'))
            if directory and (study/directory/'cleanup.png').exists():
                parts.append(image(study,str(directory/'cleanup.png'),presentation.get('overlay_description', '实际清理覆盖图：红色为转为白色的位置，行框与采样保持不变')))
            for name in ('isolation.json','proposals.json','cleanup.json'):
                if directory and (study/directory/name).exists():
                    parts.append(f'<a href="{directory/name}">{name}</a> · ')
            if r.get('error') or r.get('isolation_failure'):
                parts.append('<p class="warning">'+esc(r.get('error') or r.get('isolation_failure'))+'</p>')
            for i,p in enumerate(r['crop_paths']):
                parts.append(image(study,p,f'检测{i+1}'))
                if not contacts_only:
                    parts.append('<p class="text">'+esc(r['prediction'][i] or '（空预测）')+'</p>')
            parts.append('</details>')
        parts.append('</details>')
    parts.append('<p>离线链接与图片完整性检查；未进行浏览器渲染验证。图像来源检查不等于完整墨迹真值。</p></main></html>')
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
