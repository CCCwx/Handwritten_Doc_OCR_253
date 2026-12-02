"""Publish verified V10 development results. Default checks only; --execute writes docs.

No pipeline, image regeneration, scoring-library or model imports. Numerical files
are copied from the completed run. The top-level report directory is a display;
--study must name the complete verified execution, including its frozen payloads.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil

BASE=Path('/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an')
REPO=Path('/Users/charleszhng/Documents/Codex/Handwritten_Doc_OCR_253')
DECLARED_PARENT=BASE/'outputs/geometry-crosspage-v9-20261130/verified-execution'
PARENT_SHA={'evaluation/results.json':'fe6e1369a3afe2dfb290bd72ce3c062b5399f5a0e801a4e8ef6275fe4a2ff0e9','evaluation/run.json':'2106038336af19afdf371545c99052be70d0e5707b3a2d326c4ee4900111979e','freeze.json':'6662bcacb7d4088ec7aa7bc7daac9911185916333e9f611e3547291c1346aac9','evaluation/ocr-cache.json':'8f839730db0ddbdd849373baaaf576474f07460a4ff8ccb9ea48053834330e12'}
SEED_ENTRIES=4308
METHODS=('raw','g','gs','gb','gsb','gbs')
LABELS=dict(zip(METHODS,('Raw','G','G→S','G→B','G→S→B','G→B→S')))
COHORTS=('legacy_real11','extension_real14','mixed3')
TITLES={'legacy_real11':'旧三页：11张真实照片','extension_real14':'扩展四页：14张真实照片','mixed3':'旧三页派生：3张半合成输入'}
FIGURES=('01-legacy_real11-cer.png','02-extension_real14-cer.png','03-mixed3-cer.png','04-p09-soft-paper-edge.png','05-S-full-proposals.png','06-S-all-current-crops.png','07-old-I-deep-guards-p09-holes.png')
METRICS=('cer','wer','char_errors','char_count','word_errors','word_count','raw_cer','raw_wer')
DEST=Path('geometry_correction/results/v10-margin-artifacts')
DATE='2026-12-01'


def read(p):return json.loads(Path(p).read_text())
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def encoded(value):return (json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
def table(headers,rows):
    clean=lambda v:str(v).replace('|','\\|').replace('\n',' ')
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(map(clean,row))+' |' for row in rows])
def link(label,path):return f'[{label}]({path})'



def in_subset(row,subset):
    if subset in COHORTS:return row['cohort']==subset
    if subset=='legacy_five_tilts':return row['cohort']=='legacy_real11' and row['capture_condition'] in ('tilt_medium','tilt_strong')
    if subset=='legacy_medium3':return row['cohort']=='legacy_real11' and row['capture_condition']=='tilt_medium'
    if subset=='extension_clear4':return row['cohort']=='extension_real14' and row['capture_condition']=='clear'
    if subset=='extension_shadow10':return row['cohort']=='extension_real14' and row['capture_condition']!='clear'
    raise ValueError(subset)


def counts(rows):
    values={k:sum(row[k] for row in rows) for k in ('char_errors','char_count','word_errors','word_count')}
    return dict(**values,cer=values['char_errors']/values['char_count'],wer=values['word_errors']/values['word_count'])


def verify_inputs(a):
    study,report,parent=a.study,a.report_dir,a.baseline_store
    assert study==report/'verified-execution', 'Delivery requires the complete durable verified-execution child'
    receipt=read(study/'recognition-attempt-001.json');post=read(a.postflight)
    assert len(list(study.glob('recognition-attempt-*.json')))==1
    assert receipt['status']=='completed' and post['status']=='passed','Recognition and independent POST must be complete'
    results_path=study/'evaluation/results.json';freeze_path=study/'freeze.json'
    results_sha,freeze_sha=sha(results_path),sha(freeze_path)
    assert receipt['results_sha256']==post['results_sha256']==results_sha
    assert receipt['freeze_sha256']==post['freeze_sha256']==freeze_sha
    assert post['records']==168 and post['summary_rows']==42 and post['all_seven_pages_development'] is True
    value=read(results_path);manifest=read(study/'manifest.json');run=read(study/'evaluation/run.json')
    assert len(value['records'])==168 and len(value['summary'])==42 and len(manifest['records'])==28
    assert len({r['page_id'] for r in manifest['records']})==7
    assert {k:v for k,v in run.items() if k not in {'ocr','model_files_sha256','cache_source_sha256','torch_threads'}}==read(freeze_path)['run_before_ocr']
    provenance=read(study/'baseline-provenance.json');assert provenance['parent_study']==str(DECLARED_PARENT)
    assert sha(parent/'evaluation/results.json')==provenance['anchored_files_sha256']['evaluation/results.json']
    assert sha(parent/'evaluation/run.json')==provenance['parent_run_sha256']
    for relative,digest in PARENT_SHA.items():assert sha(parent/relative)==digest,relative
    assert sha(study/'historical-ocr-cache.json')==PARENT_SHA['evaluation/ocr-cache.json']
    seed=read(study/'historical-ocr-cache.json');cache=read(study/'evaluation/ocr-cache.json')
    assert len(seed)==SEED_ENTRIES and all(cache[k]==value for k,value in seed.items())
    assert post['historical_keys_unchanged']==SEED_ENTRIES
    for relative,digest in run['source_sha256'].items():assert sha(a.repo/relative)==digest,relative
    old={(r['sample_id'],r['method']):r for r in read(parent/'evaluation/results.json')['records']}
    assert len(old)==168 and {(r['sample_id'],r['method']) for r in value['records']}==set(old)
    for r in value['records']:
        before=old[r['sample_id'],r['method']]
        assert r['reference']==before['reference'] and r['baseline_study']==str(DECLARED_PARENT)
        assert all(before[k]==v for k,v in r['baseline_metrics'].items())
    tests=read(study/'audit/test-verification.json')
    log=study/'audit/tests.log'
    actual_counts=re.findall(r'(\d+) passed(?:[^\n]*?) in [0-9.]+s',log.read_text())
    assert actual_counts, 'Completed project pytest summary required'
    project_tests=int(actual_counts[-1]);assert project_tests>0
    assert tests['tests_passed']==project_tests and tests['exit_code']==0
    assert tests['source_and_test_set_unchanged_during_suite'] and tests['numerical_sources_match_final_candidate']
    assert all(tests['source_and_test_files_sha256'][name]==digest for name,digest in run['source_sha256'].items())
    assert sha(log)==tests['tests_log_sha256']
    report_tests=read(a.report_test_proof)
    assert report_tests['status']=='passed' and report_tests['unit_tests']==14
    assert report_tests['tools']['report.py']==sha(a.report_source)
    helper_tests=read(a.helper_test_proof)
    assert helper_tests['status']=='passed' and helper_tests['exit_code']==0 and helper_tests['tests_passed']>0
    assert helper_tests['helper_source_sha256']==sha(__file__)
    helper_log=a.helper_test_proof.with_name(helper_tests['test_log_name'])
    assert sha(helper_log)==helper_tests['test_log_sha256']
    counts_in_log=re.findall(r'Ran (\d+) tests? in ',helper_log.read_text())
    assert counts_in_log and int(counts_in_log[-1])==helper_tests['tests_passed'] and re.search(r'^OK$',helper_log.read_text(),re.M)
    interpretation=read(a.interpretation_audit)
    assert interpretation['status']=='passed' and interpretation['results_sha256']==results_sha and interpretation['freeze_sha256']==freeze_sha
    assert interpretation['implementation_summary'] and interpretation['observations'] and interpretation['limitations']
    assert isinstance(interpretation['implementation_summary'],str)
    assert all(isinstance(interpretation[key],list) for key in ('observations','limitations'))
    assert all(isinstance(item,str) and item for key in ('observations','limitations') for item in interpretation[key])
    html=read(report/'html-verification.json')
    assert html['passed'] and html['broken_links']==0 and html['all_linked_png_crc_checked']
    assert html['report_sha256']==sha(report/'REPORT.html') and html['report_source_sha256']==sha(a.report_source)
    assert html['tests_passed']==project_tests and html['test_log_sha256']==tests['tests_log_sha256']
    actual_report_study=Path(html['actual_study_read_path']).resolve()
    for relative in ('manifest.json','freeze.json','evaluation/run.json','evaluation/results.json'):
        assert sha(actual_report_study/relative)==sha(study/relative), 'Report read store differs from durable execution'
    evidence=read(report/'report-evidence-inputs.json');assert len(evidence)==html['saved_evidence_files']
    parent_run=read(parent/'evaluation/run.json')
    for relative,item in evidence.items():
        path=Path(relative);assert not path.is_absolute() and '..' not in path.parts
        if 'parent_study' in item:
            assert item['parent_study']==str(DECLARED_PARENT)
            expected=parent_run['artifact_sha256'][item['parent_relative_path']]
        else:expected=run['artifact_sha256'][item['study_relative_path']]
        assert item['sha256']==expected==sha(report/path)==sha(item['actual_read_path'])
    figures=read(a.figure_review)
    assert figures['status']=='passed' and figures['report_sha256']==html['report_sha256']
    named={Path(item['path']).name:item for item in figures['figures']}
    assert set(named)==set(FIGURES) and len(figures['figures'])==7
    for name,item in named.items():assert sha(report/'figures'/name)==item['sha256']
    assert html['independent_postflight_sha256']==sha(a.postflight)
    paired=read(report/'report-data.json')['summary']
    assert len({(r['subset'],r['method']) for r in paired})==42
    assert len(paired)==42 and {(r['subset'],r['method']) for r in paired}=={(r['subset'],r['method']) for r in value['summary']}
    stored={(r['subset'],r['method']):r for r in value['summary']}
    for r in paired:
        after=stored[r['subset'],r['method']]
        ids={row['sample_id'] for row in manifest['records'] if in_subset(row,r['subset'])}
        group=[row for row in value['records'] if row['sample_id'] in ids and row['method']==r['method']]
        before_group=[old[row['sample_id'],row['method']] for row in group]
        assert r['before']==counts(before_group) and r['after']==counts(group)
        for k,v in r['after'].items():assert after[k]==v
        assert r['reference_rows']==sum(row['reference_line_count'] for row in group)
        assert r['before_rows']==sum(row['detected_line_count'] for row in before_group)
        assert r['after_rows']==sum(row['detected_line_count'] for row in group)
        assert r['before_failures']==sum(row['status'] in ('error','no_lines') for row in before_group)
        assert r['after_failures']==sum(row['status'] in ('error','no_lines') for row in group)
        categories=(sum(n['char_errors']<b['char_errors'] for n,b in zip(group,before_group)),sum(n['char_errors']==b['char_errors'] for n,b in zip(group,before_group)),sum(n['char_errors']>b['char_errors'] for n,b in zip(group,before_group)))
        assert (r['better'],r['same'],r['worse'])==categories==(after['better_than_v9'],after['same_as_v9'],after['worse_than_v9'])
    # Fresh reads bind the complete durable payload, not just a passed metadata receipt.
    for relative,digest in run['artifact_sha256'].items():
        path=Path(relative)
        assert not path.is_absolute() and '..' not in path.parts
        assert sha(study/path)==digest,f'Frozen payload changed: {relative}'
    assert post['frozen_files_fresh_SHA']==len(run['artifact_sha256'])
    return dict(value=value,manifest=manifest,run=run,receipt=receipt,post=post,old=old,paired=paired,html=html,figures=figures,results_sha=results_sha,freeze_sha=freeze_sha,frozen_payloads_fresh_SHA=len(run['artifact_sha256']),actual_report_study=str(actual_report_study),project_tests=project_tests,report_tool_tests=14,helper_tests=helper_tests['tests_passed'],interpretation=interpretation)


def paired_regressions(records,old):
    out=[]
    for r in records:
        before=old[r['sample_id'],r['method']]
        worse=[k for k in ('cer','wer','raw_cer','raw_wer') if r[k]>before[k]+1e-12]
        if worse:out.append(dict(sample_id=r['sample_id'],cohort=r['cohort'],method=r['method'],regression_fields=worse,
            before={k:before[k] for k in METRICS},after={k:r[k] for k in METRICS},
            before_rows=before['detected_line_count'],after_rows=r['detected_line_count'],reference_rows=r['reference_line_count'],
            reference=r['reference'],before_prediction=before['prediction'],after_prediction=r['prediction']))
    return out


def cohort_table(summary,subset):
    index={(r['subset'],r['method']):r for r in summary};rows=[]
    for m in METHODS:
        d=index[subset,m];b,n=d['before'],d['after']
        rows.append([LABELS[m],f"{b['cer']:.2%}→{n['cer']:.2%}",f"{b['wer']:.2%}→{n['wer']:.2%}",
          f"{b['char_errors']}→{n['char_errors']}/{n['char_count']}",f"{b['word_errors']}→{n['word_errors']}/{n['word_count']}",
          f"{d['before_rows']}→{d['after_rows']}/{d['reference_rows']}",f"{d['before_failures']}→{d['after_failures']}",f"{d['better']}/{d['same']}/{d['worse']}"])
    return table(['分支','CER V9→V10','WER V9→V10','字符错误/分母','词错误/分母','行数/参考','失败数','CER改善/相同/退化'],rows)


def results_markdown(a,d,regressions):
    base=a.study;display=a.report_dir;pack='results/v10-margin-artifacts';s=d['paired'];r=d['receipt'];post=d['post'];audit=d['interpretation']
    ext={v['method']:v for v in s if v['subset']=='extension_real14'}
    scores='、'.join(f"{LABELS[m]} {ext[m]['before']['cer']:.2%}→{ext[m]['after']['cer']:.2%}" for m in METHODS)
    text=[f'# p09柔影假行与GBS孔洞背景：V10开发回归\n\n{DATE}完成固定V9恢复像素上的重新切行、识别和独立核对。扩展14张CER：{scores}。七张实体页全部已见，未补拍，不是新盲测。',
      '三组主结果分别计分，不池化总CER；同页多拍相关。完整参考与全部预测按实际顺序连接，额外行、漏行、缺失裁图、零行和失败均保留，不依据文件名、转录、识别文本或预期行数筛选，也不逐图选择最优分支。',
      '## 实现与固定控制\n\n'+audit['implementation_summary'],
      '28份输入、H/output shape、168份G/S/B恢复PNG/float、S/B配置及固定八文件TrOCR控制继承V9；Raw也使用同一套当前切行、隔离和清理。新增/变化数值源以冻结run为准：'+', '.join(dict.fromkeys(d['run']['numeric_changed_sources']+d['run'].get('numeric_added_sources',[])))+'。',
      '## 三组主结果\n\n旧真实11张来自3页，4044字符/726词/92参考行；扩展真实14张来自4页，6449字符/1147词/127参考行；半合成3张仍来自旧3页，1103字符/199词/25参考行，不新增实体页。']
    for cohort in COHORTS:text.extend(['### '+TITLES[cohort],cohort_table(s,cohort)])
    text.append('## 预声明次要子集\n\n以下四组另列，不作为额外独立页面。')
    for subset in ('legacy_five_tilts','legacy_medium3','extension_clear4','extension_shadow10'):text.extend(['### '+subset,cohort_table(s,subset)])
    normal=sum(any(k in item['regression_fields'] for k in ('cer','wer')) for item in regressions)
    text.extend(['## 全部逐拍退化',f'168个分支配对中，{normal}条规范化CER或WER退化，另{len(regressions)-normal}条仅原始文本指标退化。主表改善/相同/退化按CER计数。不同分支不是独立照片；不能把raw-only变化全部解释为格式差异，也不能根据识别文本单独断言某个笔画被裁掉。'])
    rows=[]
    for item in regressions:
        before,after=item['before'],item['after']
        rows.append([item['sample_id'],item['cohort'],LABELS[item['method']],','.join(item['regression_fields']),f"{before['cer']:.2%}→{after['cer']:.2%}",f"{before['wer']:.2%}→{after['wer']:.2%}",f"{before['char_errors']}→{after['char_errors']}",f"{before['word_errors']}→{after['word_errors']}",f"{item['before_rows']}→{item['after_rows']}/{item['reference_rows']}"])
    text.append(table(['输入','组','分支','退化指标','CER','WER','字符错误','词错误','行数/参考'],rows) if rows else '168条配对的这四项指标均未检出退化；完整配对保存在JSON。')
    text.append('完整逐拍参考、旧/新预测和规范化/raw评分见'+link('168条记录',pack+'/records.json')+'；全部退化的完整预测见'+link('退化明细',pack+'/paired-regressions.json')+'。')
    text.append('## 实际图像观察与限制\n\n下列文字来自绑定本次results/freeze的实际结果解释审计，不从正确行数或OCR分数推断全部墨迹保全。')
    text.extend('- '+item for item in audit['observations'])
    text.extend('- '+item for item in audit['limitations'])
    text.append('不能将源采样带入的深影C形孔洞、保守跳过或正文区桌垫残留自动写成已修复。行数、原RGB身份和审计通过均不证明所有孔洞、背景或笔画已处理完好。原始V9历史与来源声明保持不变。')
    text.append(link('本次实际结果解释审计',pack+'/audit/interpretation-audit.json'))
    text.append('## 七幅保存结果图')
    captions=('旧真实11张CER','扩展真实14张CER','半合成3张CER','p09柔影GS/GBS纸边首自动crop与输入顶部上下文','p09柔影GS及p08清晰GBS完整proposal','两个目标的全部当前自动行图','旧I/深影护栏及p09清晰GBS前两个自动crop孔洞')
    for name,caption in zip(FIGURES,captions):text.append(f'![{caption}]({pack}/figures/{name})')
    text.extend(['## 执行、核对与存储',
      f"{d['project_tests']}项项目测试通过；另有{d['report_tool_tests']}项评测工具测试与{d['helper_tests']}项交付helper测试，三者单列。独立实现重算168条规范化/raw整页评分与42组汇总，核对冻结来源、配置、恢复、裁图键、缓存和实际模型路径。冻结数值源{post['numerical_sources_fresh_SHA']}份，裁图RGB键检查{post['crop_RGB_keys_checked']}次；{SEED_ENTRIES}个历史缓存值保持不变，本轮新识别{r['new_unique_ocr_crops']}个键，仅一次最终识别。审计一致不等于算法全部成功。",
      '完整持久冻结执行目录：'+str(base)+'；展示报告目录：'+str(display)+'。数值文件保留实际执行字节，报告图与紧凑交付文件均从核验来源逐字节复制；实际执行路径与后续持久交付路径分别记录，不重写历史receipt。',
      '识别receipt实际模型/库位置：'+str(r['actual_model_path'])+'；'+str(r['actual_torch_path'])+'；'+str(r['actual_transformers_path'])+'。',
      f"计时原值：识别主体perf_counter {r['recognize_body_perf_seconds']:.2f}秒；内部读图/解码/缓存/计分 {r['internal_ocr_loop_and_scoring_seconds']:.2f}秒；UTC跨度 {r['utc_span_seconds']:.2f}秒。范围："+r['body_timer_scope']+'。若UTC与perf不符，原因未确定，不推测。恢复阶段继承时钟不冒充本轮实测，不报告端到端延迟。',
      '七幅实际结果图的SHA与审图记录已核对；离线HTML链接/PNG CRC检查通过。浏览器渲染检查状态：'+str(d['figures'].get('browser_render_checked',False))+'。没有独立角点/墨迹像素真值，没有新未见作者/设备泛化验证。',
      link('完整图文报告',display/'REPORT.html')+' · '+link('完整持久结果',base/'evaluation/results.json')+' · '+link('冻结协议',pack+'/protocol.json')+' · '+link('独立POST',pack+'/audit/postflight-review.json')+' · '+link('全部42汇总',pack+'/report-summary.json')])
    return '\n\n'.join(text)+'\n'


def progress_entry(d,target):
    ext={item['method']:item for item in d['paired'] if item['subset']=='extension_real14'}
    scores='、'.join(f"{LABELS[m]} {ext[m]['before']['cer']:.2%}→{ext[m]['after']['cer']:.2%}" for m in METHODS)
    return f"{DATE} V10纸边假行与孔洞背景开发回归完成：扩展14张CER {scores}。{d['project_tests']}项目测试、单列{d['report_tool_tests']}评测工具测试和{d['helper_tests']}交付helper测试通过；168条结果/42汇总独立复核。三组分开计分，全部逐拍退化公开，残留与保守跳过见实际图像审计；七页全已见，不宣称新盲测。见[本轮完整结果]({target})。下方V9及更早记录原字节保留。"


def prepend_preserving(text,entry):
    if entry in text:return text
    pos=text.find('\n');assert pos>=0 and text.startswith('# ')
    # Insert after the title and its existing blank line; preserve every old byte.
    pos+=1
    if text[pos:pos+1]=='\n':pos+=1
    result=text[:pos]+entry+'\n\n'+text[pos:]
    assert result.replace(entry+'\n\n','',1)==text
    return result


def publish(a,d):
    root=a.repo;folder=root/DEST;regressions=paired_regressions(d['value']['records'],d['old'])
    compact=[]
    for r in d['value']['records']:
        record={k:v for k,v in r.items() if k!='detector_diagnostics'};old=d['old'][r['sample_id'],r['method']]
        record['baseline_v9']={k:old[k] for k in (*METRICS,'status','prediction','detected_line_count','crop_keys')};compact.append(record)
    generated={folder/'records.json':encoded({'role':'All168 full scores, references and ordered predictions; heavy detector diagnostics remain in the complete frozen study','complete_study':str(a.study),'records':compact}),folder/'report-summary.json':encoded({'role':'All42 summaries; three main cohorts never pooled','summary':d['value']['summary']}),folder/'paired-regressions.json':encoded({'role':'Every paired increase in normalized or raw CER/WER','normalized_regressions':sum(any(k in r['regression_fields'] for k in ('cer','wer')) for r in regressions),'raw_only_regressions':sum(not any(k in r['regression_fields'] for k in ('cer','wer')) for r in regressions),'records':regressions})}
    document=results_markdown(a,d,regressions)
    generated[root/'geometry_correction/CROSS_PAGE_V10_RESULTS.md']=document.encode()
    generated[folder/'RESULTS.md']=('See [written results](../../CROSS_PAGE_V10_RESULTS.md). Full verified frozen study: '+str(a.study)+'\n').encode()
    original_progress_bytes={}
    for rel,target in [('README.md','geometry_correction/CROSS_PAGE_V10_RESULTS.md'),('TODO.md','geometry_correction/CROSS_PAGE_V10_RESULTS.md'),('geometry_correction/README.md','CROSS_PAGE_V10_RESULTS.md')]:
        path=root/rel;original_progress_bytes[path]=path.read_bytes()
        generated[path]=prepend_preserving(original_progress_bytes[path].decode(),progress_entry(d,target)).encode()
    copies={folder/'manifest.json':a.study/'manifest.json',folder/'protocol.json':a.study/'protocol.json',folder/'freeze.json':a.study/'freeze.json',folder/'run.json':a.study/'evaluation/run.json',folder/'baseline-provenance.json':a.study/'baseline-provenance.json',folder/'recognition-attempt-001.json':a.study/'recognition-attempt-001.json',folder/'audit/postflight-review.json':a.postflight,folder/'audit/test-verification.json':a.study/'audit/test-verification.json',folder/'audit/tests.log':a.study/'audit/tests.log',folder/'audit/report-figure-review.json':a.figure_review,folder/'audit/evaluation-tool-tests.json':a.report_test_proof,folder/'audit/delivery-helper-tests.json':a.helper_test_proof,folder/'audit/interpretation-audit.json':a.interpretation_audit,folder/'replay/report.py':a.report_source}
    for rel in ('report-data.json','timing-review.json','html-verification.json','report-evidence-inputs.json'):copies[folder/rel]=a.report_dir/rel
    for name in FIGURES:copies[folder/'figures'/name]=a.report_dir/'figures'/name
    for name in ('test_tools.py','tool-tests.log','tool-self-tests.json','report-figure-selftest.json'):
        source=a.report_source.parent/name
        if source.exists():copies[folder/'replay'/name]=source
    for name in ('main-extension-visual-review.json','main-legacy-visual-review.json','paper-domain-development-ledger.json','paper-domain-final-cross-review.json','candidate-source-final.json'):
        source=a.study/'audit'/name
        if source.exists():copies[folder/'audit'/name]=source
    copies[folder/'replay/deliver.py']=Path(__file__)
    for name in ('test_deliver.py','delivery-helper-tests.json','delivery-helper-tests.log'):
        source=Path(__file__).with_name(name)
        if source.exists():copies[folder/'replay'/name]=source
    if a.storage_proof:copies[folder/'audit/storage-proof.json']=a.storage_proof
    for source in getattr(a,'audit_file',[]):
        target=folder/'audit'/source.name
        assert target not in copies or sha(copies[target])==sha(source),'Conflicting audit basename'
        copies[target]=source
    for target,source in copies.items():assert source.is_file(),str(source)
    source_hashes={str(p):sha(p) for p in set(copies.values())}
    for target,source in copies.items():
        if target.exists():assert sha(target)==source_hashes[str(source)],f'Existing different compact artifact: {target}'
    for target,data in generated.items():
        if target.exists() and target not in {root/'README.md',root/'TODO.md',root/'geometry_correction/README.md'}:assert target.read_bytes()==data,f'Existing different generated result: {target}'
    if not a.execute:return {'status':'gates_passed_not_written','generated_files':len(generated),'copied_files':len(copies),'paired_regressions':len(regressions),'complete_verified_study':str(a.study)}
    old_docs=[root/'geometry_correction/CROSS_PAGE_V9_RESULTS.md',root/'geometry_correction/CROSS_PAGE_V9_STUDY.md',root/'geometry_correction/CROSS_PAGE_V8_RESULTS.md',root/'geometry_correction/CROSS_PAGE_V8_STUDY.md']
    old_docs+=list((root/'geometry_correction/results/v9-prefix-paper-domain').rglob('*'))
    history={str(p.relative_to(root)):sha(p) for p in old_docs if p.is_file()}
    original_progress={p:hashlib.sha256(data).hexdigest() for p,data in original_progress_bytes.items()}
    for target,source in copies.items():
        target.parent.mkdir(parents=True,exist_ok=True)
        if not target.exists():shutil.copyfile(source,target)
        assert sha(target)==source_hashes[str(source)]
    for target,data in generated.items():
        if target in original_progress_bytes:assert target.read_bytes()==original_progress_bytes[target],f'Progress file changed during delivery: {target}'
        elif target.exists():assert target.read_bytes()==data,f'Result changed during delivery: {target}'
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
    delivered={str(p.relative_to(root)):sha(p) for p in list(generated)+list(copies)}
    assert all(sha(root/rel)==digest for rel,digest in history.items())
    proof={'status':'passed','date':DATE,'stable_study_id':'geometry-crosspage-v10-20261201','complete_verified_study':str(a.study),'report_display_directory':str(a.report_dir),'results_sha256':d['results_sha'],'freeze_sha256':d['freeze_sha'],'independent_POST_sha256':sha(a.postflight),'records':168,'summary_rows':42,'frozen_payloads_fresh_SHA':d['frozen_payloads_fresh_SHA'],'project_tests':d['project_tests'],'separate_evaluation_tool_tests':d['report_tool_tests'],'separate_delivery_helper_tests':d['helper_tests'],'cohorts_separate':True,'all_paired_regressions_included':len(regressions),'unchanged_V9_and_earlier_history_sha256':history,'prior_progress_file_sha256':{str(p.relative_to(root)):v for p,v in original_progress.items()},'source_files_sha256':source_hashes,'delivered_sha256':delivered,'no_model_or_pipeline_calls':True,'helper_source_sha256':sha(__file__)}
    (folder/'delivery-verification.json').write_bytes(encoded(proof))
    return proof


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--study',type=Path,required=True,help='Complete durable verified execution, not the top-level report display')
    p.add_argument('--baseline-store',type=Path,required=True)
    p.add_argument('--report-dir',type=Path,required=True)
    p.add_argument('--postflight',type=Path,required=True)
    p.add_argument('--figure-review',type=Path,required=True)
    p.add_argument('--repo',type=Path,default=REPO)
    p.add_argument('--report-source',type=Path,default=Path(__file__).parent.parent/'report.py')
    p.add_argument('--report-test-proof',type=Path,default=Path(__file__).parent.parent/'tool-self-tests.json')
    p.add_argument('--helper-test-proof',type=Path,default=Path(__file__).with_name('delivery-helper-tests.json'))
    p.add_argument('--interpretation-audit',type=Path,required=True,help='Actual result/freeze-bound implementation, image observations and remaining limitations')
    p.add_argument('--storage-proof',type=Path)
    p.add_argument('--audit-file',type=Path,action='append',default=[],help='Additional exact audit/correction/error record, repeatable')
    p.add_argument('--execute',action='store_true',help='Write repository delivery only after every proof passes')
    a=p.parse_args()
    for name in ('study','baseline_store','report_dir','postflight','figure_review','repo','report_source','report_test_proof','helper_test_proof','interpretation_audit','storage_proof'):
        value=getattr(a,name)
        if value is not None:setattr(a,name,value.resolve())
    a.audit_file=[path.resolve() for path in a.audit_file]
    d=verify_inputs(a);print(json.dumps(publish(a,d),indent=2,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
