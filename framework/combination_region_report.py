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
    parts = ['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
             '<title>正文区域与行框修复：六分支复测</title><style>'+STYLE+'</style><main><h1>正文区域与行框修复：六分支复测</h1>',
             '<p>G＝冻结的 V2 几何；S＝已选传统去阴影；B＝已选传统去模糊。raw＝原始准备图，GSB/GBS 分别表示 G→S→B、G→B→S。</p>',
             '<p class="notice">同一批 11 张实拍和 3 张半合成混合变体，只有 3 张已见物理页面。六个分支统一使用修订的图像自动切行；不补拍、不调 G/S/B 或 OCR。实拍与半合成分别报告。</p>',
             '<p>本轮逐字节复用上轮全部 84 份最终处理浮点数组与 PNG、阶段记录；重新运行正文/纸张支持、非文字行判断、首尾笔画范围、隔离和 OCR。旧版检测器保留。判断不接收页名、转录、人工框、预期行数或 OCR。隔离裁图仍只取最终处理图像的原位置 RGB 或白色，未回到未增强原图取像素。</p>',
             '<p>G 是冻结的 V2 页变换，部分边界歧义页保守跳过。S/B 参数沿用原选定配置；半合成变体沿用添加阴影/模糊前的父图 H。当前实验针对已见失败做开发，不能称为独立泛化验证，也不验证新增混合退化下的找纸边能力。</p>',
             '<p class="warning">全部额外行、缺失行、空预测、失败和退化均计入完整页 CER/WER，CER 不截到 100%。行数正确不等于没有裁词。原生高分辨率采样的 V5 2.00% CER 属于历史协议，不能拼入本表。</p>']
    documents = ('protocol.json', 'manifest.json', 'evaluation/run.json', 'evaluation/plan.json',
                 'evaluation/results.json', 'baseline-results.json', 'image-qa.json',
                 'pre-ocr-verification.json', 'verification.json', 'ocr-start-freeze.json',
                 'RESULTS.md', 'REPRODUCE.txt', 'test-results.txt')
    parts.append('<p>'+' · '.join(f'<a href="{p}">{p}</a>' for p in documents if (study/p).is_file())+'</p>')
    if contacts_only:
        parts.append('<p class="notice">识别前检查：所有新 OCR 预测和数值隐藏；各分支按自身检测顺序排版。</p>')
    else:
        summaries = summaries_checked(data, records)
        old = {(r['subset'], r['method']): r for r in baseline['summary']}
        plots(study, records, summaries, baseline)
        for subset in SUBSETS:
            parts += [f'<h2>{SUBSET_LABELS[subset]}</h2>', summary_table(subset, summaries, records),
                      '<table><tr><th>分支</th><th>旧切行 CER</th><th>新切行 CER</th><th>字符错误变化</th><th>旧→新检测行数</th></tr>']
            for m in METHODS:
                a, b = old[(subset, m)], summaries[(subset, m)]
                parts.append(f'<tr><th>{LABELS[m]}</th><td>{pct(a["cer"])}</td><td>{pct(b["cer"])}</td><td>{b["char_errors"]-a["char_errors"]:+d}</td><td>{a["detected_lines"]} → {b["detected_lines"]}</td></tr>')
            parts.append('</table>')
        for p in ('01-before-after-cer.png', '02-paired-full-orders.png', '03-known-word-crops.png'):
            if not (study/'figures'/p).is_file():
                continue
            parts.append(image(study, 'figures/'+p, p))
        parts.append(f'<p>新增 OCR：{data["unique_new_ocr_crops_this_invocation"]} 个唯一裁图，记录识别循环 {data["ocr_elapsed_seconds_this_invocation"]:.2f} 秒；不含模型加载和切行。兼容缓存只按完全相同 RGB、模型及识别设置命中。</p>')
    if qa:
        parts.append('<h2>新 OCR 之前冻结的图像检查</h2><p>'+esc(qa.get('decision','见冻结记录'))+
                     '。允许完整计分不等于输出完美：仍保留纸边/垫子假行、弯曲行首干扰和重阴影漏行。10 个小窗口保留全部被测前景；11 个较宽窗口中 7 个全部保留，其余原图区域存在明确记录的差异；这些区域前景不是全部墨迹真值。</p>'+
                     '<details><summary>完整冻结图像复核、残余失败及来源哈希</summary><pre>'+esc(json.dumps(qa, ensure_ascii=False, indent=2))+'</pre></details>')
    if contacts_only and (study/'figures/03-known-word-crops.png').is_file():
        parts.append(image(study,'figures/03-known-word-crops.png','预先选定的已知首尾词：实际旧/新裁图，显示缩放一致'))
    parts.append('<p>图像修复阶段时间均继承上轮，并非本次运行。新提取时间只含检测与隔离，均不代表完整系统延迟。各列检测编号不保证物理行对齐。</p>')
    for group in ('real_existing', 'synthetic_added_mixed'):
        values = [r['extraction_elapsed_ms']/1000 for r in records if r['group']==group and 'extraction_elapsed_ms' in r]
        if values:
            parts.append(f'<p>{group}：每分支检测与隔离时间中位数 {median(values):.3f} 秒。</p>')
    for sample in samples:
        parts.append(f'<details id="{esc(sample)}"><summary>{esc(sample)}</summary>')
        if not contacts_only:
            parts.append('<details><summary>固定参考全文</summary><ol>'+''.join('<li class="text">'+esc(t)+'</li>' for t in indexed[(sample,'raw')]['reference'])+'</ol></details>')
        parts.append(image(study, sheets[sample], '六分支实际裁图联系表', 'sheet'))
        for m in METHODS:
            r = indexed[(sample,m)]
            parts.append(f'<details><summary>{LABELS[m]}：{r["detected_line_count"]} 检测 / {r["usable_crop_count"]} 可用 / {esc(r["status"])}'+
                         (f' · CER {pct(r["cer"])}' if not contacts_only else '')+'</summary>')
            parts.append(image(study, r.get('proposal_path'), '最终处理页与自动行框'))
            if r.get('error') or r.get('isolation_failure'):
                parts.append('<p class="warning">'+esc(r.get('error', r.get('isolation_failure')))+'</p>')
            parts.append('<details><summary>图像判断与范围诊断</summary><pre>'+esc(json.dumps(r.get('detector_diagnostics',{}), ensure_ascii=False, indent=2))+'</pre></details>')
            predictions = ['识别尚未进行']*len(r['crop_paths']) if contacts_only else r['prediction']
            for i, (p,t) in enumerate(zip(r['crop_paths'],predictions),1):
                parts.append(image(study,p,f'检测 {i}')+'<p class="text">'+esc(t or '（空预测）')+'</p>')
            parts.append('</details>')
        parts.append('</details>')
    parts.append('<p>报告离线读取结果，不运行数值算法或 OCR；没有浏览器渲染验证。</p></main></html>')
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
