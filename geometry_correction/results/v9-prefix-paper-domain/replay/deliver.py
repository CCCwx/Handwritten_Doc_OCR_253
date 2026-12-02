"""Publish verified V9 development results. Default checks only; --execute writes docs.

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
DECLARED_PARENT=BASE/'outputs/geometry-crosspage-v8-20261130'
METHODS=('raw','g','gs','gb','gsb','gbs')
LABELS=dict(zip(METHODS,('Raw','G','G→S','G→B','G→S→B','G→B→S')))
COHORTS=('legacy_real11','extension_real14','mixed3')
TITLES={'legacy_real11':'旧三页：11张真实照片','extension_real14':'扩展四页：14张真实照片','mixed3':'旧三页派生：3张半合成输入'}
FIGURES=('01-legacy_real11-cer.png','02-extension_real14-cer.png','03-mixed3-cer.png','04-p09-prefix.png','05-S-full-proposals.png','06-S-all-current-crops.png','07-old-I-deep-guards.png')
METRICS=('cer','wer','char_errors','char_count','word_errors','word_count','raw_cer','raw_wer')
DEST=Path('geometry_correction/results/v9-prefix-paper-domain')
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
    old={(r['sample_id'],r['method']):r for r in read(parent/'evaluation/results.json')['records']}
    assert len(old)==168 and {(r['sample_id'],r['method']) for r in value['records']}==set(old)
    for r in value['records']:
        before=old[r['sample_id'],r['method']]
        assert r['reference']==before['reference'] and r['baseline_study']==str(DECLARED_PARENT)
        assert all(before[k]==v for k,v in r['baseline_metrics'].items())
    tests=read(study/'audit/test-verification.json');assert tests['tests_passed']==409 and tests['exit_code']==0
    assert tests['source_and_test_set_unchanged_during_suite'] and tests['numerical_sources_match_final_candidate']
    assert all(tests['source_and_test_files_sha256'][name]==digest for name,digest in run['source_sha256'].items())
    assert sha(study/'audit/tests.log')==tests['tests_log_sha256']
    report_tests=read(a.report_test_proof)
    assert report_tests['tests_passed']==11 and report_tests['exit_code']==0
    assert report_tests['report_sha256']==sha(a.report_source)
    html=read(report/'html-verification.json')
    assert html['passed'] and html['broken_links']==0 and html['all_linked_png_crc_checked']
    assert html['report_sha256']==sha(report/'REPORT.html') and html['report_source_sha256']==sha(a.report_source)
    assert html['tests_passed']==409 and html['test_log_sha256']==tests['tests_log_sha256']
    assert Path(html['actual_study_read_path']).resolve()==study
    figures=read(a.figure_review)
    assert figures['status']=='passed' and figures['report_sha256']==html['report_sha256']
    named={Path(item['path']).name:item for item in figures['figures']}
    assert set(named)==set(FIGURES) and len(figures['figures'])==7
    for name,item in named.items():assert sha(report/'figures'/name)==item['sha256']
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
        assert (r['better'],r['same'],r['worse'])==categories==(after['better_than_v8'],after['same_as_v8'],after['worse_than_v8'])
    # Fresh reads bind the complete durable payload, not just a passed metadata receipt.
    for relative,digest in run['artifact_sha256'].items():
        path=Path(relative)
        assert not path.is_absolute() and '..' not in path.parts
        assert sha(study/path)==digest,f'Frozen payload changed: {relative}'
    assert post['frozen_files_fresh_SHA']==len(run['artifact_sha256'])
    return dict(value=value,manifest=manifest,run=run,receipt=receipt,post=post,old=old,paired=paired,html=html,figures=figures,results_sha=results_sha,freeze_sha=freeze_sha,frozen_payloads_fresh_SHA=len(run['artifact_sha256']))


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
    return table(['分支','CER V8→V9','WER V8→V9','字符错误/分母','词错误/分母','行数/参考','失败数','CER改善/相同/退化'],rows)


def results_markdown(a,d,regressions):
    base=a.study;display=a.report_dir;pack='results/v9-prefix-paper-domain';s=d['paired'];r=d['receipt'];post=d['post']
    ext={(v['method']):v for v in s if v['subset']=='extension_real14'}
    sentences='、'.join(f"{LABELS[m]} {ext[m]['before']['cer']:.2%}→{ext[m]['after']['cer']:.2%}" for m in METHODS)
    text=[f'# p09行首与S分支纸张背景修复：V9开发回归\n\n{DATE}完成固定V8恢复像素上的重新切行、识别和独立核对。扩展14张的CER为{sentences}。七张实体页全部已见，未补拍，本轮不是新盲测。',
      '三组主结果分别计分，不池化总CER；同页多拍相关。完整参考与全部预测按实际顺序连接，额外行、漏行、缺失裁图、零行和失败均保留，不根据文件名、转录、OCR文本或预期行数筛选，也不逐图挑选最优分支。',
      '## 实现与固定控制\n\n共享行首延展改为逐组件保留有效前缀；新增仅供切行的显式raster/polygon纸张区域，用跨尺度可见边界和独立强弱字覆盖判定，证据不足则跳过。保护一直传到proposal、白化和gutter裁切。新增受限的纸边/纹理假行检查，并移除曲线归属中的第三处绝对亮度否决，保留距离、形状、行序与归属约束。',
      '28份输入、H/output shape、168份G/S/B恢复PNG/float、S/B配置及固定八文件TrOCR控制继承V8；Raw也使用同一套当前切行、隔离与清理。新增/变化源以冻结run为准：'+', '.join(dict.fromkeys(d['run']['numeric_changed_sources']+d['run'].get('numeric_added_sources',[])))+'。',
      '## 三组主结果\n\n旧真实11张来自3页，4044字符/726词/92参考行；扩展真实14张来自4页，6449字符/1147词/127参考行；半合成3张仍来自旧3页，1103字符/199词/25参考行，不新增实体页。']
    for c in COHORTS:text.extend(['### '+TITLES[c],cohort_table(s,c)])
    legacy=[v for v in s if v['subset']=='legacy_real11']
    if all(v['before']['cer']==v['after']['cer'] and v['before']['wer']==v['after']['wer'] for v in legacy):
        text.append('旧11张真实照片六分支的规范化CER/WER汇总均不变；这不代表每条预测、raw指标或裁图均不变，逐拍变化仍完整保留。')
    text.append('## 预声明次要子集\n\n以下四个子集另列，不作为额外独立页面。')
    for c in ('legacy_five_tilts','legacy_medium3','extension_clear4','extension_shadow10'):text.extend(['### '+c,cohort_table(s,c)])
    text.append('## 全部逐拍退化\n\n此处列出CER、WER、raw CER或raw WER任一变差的配对；主表改善/相同/退化按CER计数。未归一化指标保留全部原始文本差异；规范化评分可能掩盖大小写/标点，也可能因不同识别错误相抵而保持同一错误数，不能把raw-only变化全部解释为格式差异。')
    normal=sum(any(k in v['regression_fields'] for k in ('cer','wer')) for v in regressions)
    text.append(f'168个分支配对中，{normal}条规范化CER或WER退化，另{len(regressions)-normal}条仅未归一化指标退化（部分是标点，部分是不同错误相抵）。完整前后预测保存在退化明细JSON；不同分支是不同配对，不冒充独立实体页。')
    rows=[]
    for v in regressions:
        b,n=v['before'],v['after']
        rows.append([v['sample_id'],v['cohort'],LABELS[v['method']],','.join(v['regression_fields']),f"{b['cer']:.2%}→{n['cer']:.2%}",f"{b['wer']:.2%}→{n['wer']:.2%}",f"{b['char_errors']}→{n['char_errors']}",f"{b['word_errors']}→{n['word_errors']}",f"{v['before_rows']}→{v['after_rows']}/{v['reference_rows']}"])
    text.append(table(['输入','组','分支','退化指标','CER','WER','字符错误','词错误','行数/参考'],rows) if rows else '全部168条的四项指标均无逐拍退化；完整配对保存在JSON。')
    index={(row['sample_id'],row['method']):row for row in d['value']['records']}
    cases=(('writer1-p09-shadow-soft','gs'),('writer1-p08-clear','gbs'),('writer1-p08-shadow-hard-dark','raw'),('writer1-p08-shadow-hard-dark','g'))
    if all(key in index for key in cases):
        delta=lambda key:(index[key]['char_errors']-d['old'][key]['char_errors'],index[key]['word_errors']-d['old'][key]['word_errors'])
        gs,clear,deep=delta(cases[0]),delta(cases[1]),delta(cases[2])
        text.append('实际退化解释：p09柔影GS的无正文纸顶假行仍在，其预测从THE COOPERATIONAL REPORT变为THE BITS…（BITS共7次），整页净增'+f'{gs[0]:+d}字符/{gs[1]:+d}词'+'；Several正文字形仍在，不能当作新裁掉Several。p08-clear GBS的After正文可见，但大空白、第9纸/孔洞假行和正文错识均保留，整页净增'+f'{clear[0]:+d}字符/{clear[1]:+d}词'+'，不能把全部退化只归给额外假行。p08最深阴影Raw/G两版均看得见Fresh rain正文，新预测出现不同错误前缀，各增'+f'{deep[0]:+d}字符/{deep[1]:+d}词'+'；两分支使用同一图像/控制，不是两个独立照片失败，具体原因未由消融分离。另4条规范化退化配对来自重模糊半合成输入：恢复图控制固定、行数不变，但裁图尺寸/空白改变；没有消融，不能宣称精确原因或证明无微小笔画损失。')
        audits=[path.name for path in getattr(a,'audit_file',[]) if path.name in ('paired-analysis.json','regression-interpretation.json')]
        if audits:text.append('完整解释与图像来源：'+' · '.join(link(name,pack+'/audit/'+name) for name in audits)+'。')
    text.extend(['完整逐拍参考、旧/新预测和规范化/raw评分见'+link('168条记录',pack+'/records.json')+'；全部退化的完整预测见'+link('退化明细',pack+'/paired-regressions.json')+'。未从识别文本推断缺字发生在哪一处理层。',
      '## 实图成功证据与剩余失败\n\np09柔影Raw的The、p09最深阴影GS的Several首S、p09清晰GBS末行We在最终actual crop中可见；局部图像保留与整页OCR评分是两项证据，不能据此宣称普遍墨迹完整。',
      '- p08-clear GBS仍保留巨大空白尾部和额外纸张/孔洞假行。\n- p08/p09柔影GS与GBS仍有纸顶假行、桌垫和孔洞；不可靠纸张域保守跳过。\n- p08最深阴影GBS仍有顶边假行，以及V8已存在的stands首s进入下一Fresh行的归属问题。\n- p09最深阴影GBS仍有顶边假行与背景碎片；纸张域通过不等于假行全部清除。\n- 旧Raw强透视残缺、跨行碎片和半合成重模糊识别失败仍需结合完整预测与actual crops解释。规范化CER/WER相同不代表预测或raw指标全部相同；大小写、标点与格式变化可能仅反映在raw指标中。正确行数、原RGB身份和审计通过均不证明所有字完好。',
      '## 七幅保存结果图'] )
    captions=('旧真实11张CER','扩展真实14张CER','半合成3张CER','p09柔影Raw行首前后','S目标完整proposal','S目标全部当前行图','旧I及深阴影保护例')
    for name,caption in zip(FIGURES,captions):text.append(f'![{caption}]({pack}/figures/{name})')
    text.extend(['## 执行、核对与存储\n\n409项项目测试通过；另有11项报告存储辅助测试，两者单列。独立实现重算168条规范化/raw整页评分与42组汇总，核对冻结来源、配置、恢复、裁图键、缓存和实际模型路径。冻结数值源'+str(post['numerical_sources_fresh_SHA'])+'份，实际裁图RGB键检查'+str(post['crop_RGB_keys_checked'])+'次。4096历史缓存值保持不变，本轮新识别'+str(r['new_unique_ocr_crops'])+'个键，仅一次最终识别运行。审计一致不等于算法全部成功。',
      '完整持久冻结执行目录是 '+str(base)+'；顶部目录 '+str(display)+' 仅存展示报告及原prepared历史，不称其原PNG编码全部属于新执行。报告图片从已核验执行目录逐字节复制。若存储恢复使用相同decoded shape/RGB但不同PNG编码的别名，只主张经记录的像素身份，不主张原文件编码身份。原V8历史目录和来源声明保持不变。',
      '识别receipt记录的真实模型/库位置：'+str(r['actual_model_path'])+'；'+str(r['actual_torch_path'])+'；'+str(r['actual_transformers_path'])+'。这些实际运行路径与后续持久交付位置分别记录，未重写历史receipt。',
      f"计时原值：识别主体perf_counter {r['recognize_body_perf_seconds']:.2f}秒，内部读取/解码/缓存/计分 {r['internal_ocr_loop_and_scoring_seconds']:.2f}秒，UTC跨度 {r['utc_span_seconds']:.2f}秒。范围："+r['body_timer_scope']+'。若UTC与perf不符，原因未确定，不推测；恢复阶段继承时钟不冒充本轮实测，也不报告端到端延迟。',
      '七幅图的SHA与人工检查记录已核对；离线HTML链接/PNG CRC检查通过。浏览器渲染检查状态：'+str(d['figures'].get('browser_render_checked',False))+'。没有独立角点/墨迹像素真值，也没有未见作者/设备泛化验证。',
      link('完整图文报告',display/'REPORT.html')+' · '+link('完整持久结果',base/'evaluation/results.json')+' · '+link('冻结协议','CROSS_PAGE_V9_STUDY.md')+' · '+link('独立POST',pack+'/audit/postflight-review.json')+' · '+link('全部42汇总',pack+'/report-summary.json')])
    return '\n\n'.join(text)+'\n'


def progress_entry(d,target):
    ext={r['method']:r for r in d['paired'] if r['subset']=='extension_real14'}
    scores='、'.join(f"{LABELS[m]} {ext[m]['before']['cer']:.2%}→{ext[m]['after']['cer']:.2%}" for m in METHODS)
    return f'{DATE} V9行首与纸张背景修复回归完成：扩展14张CER {scores}。409项目测试及单列11报告辅助测试通过，168条结果/42汇总独立复核；三组分开计分，全部逐拍退化公开。柔影假行、桌垫/孔洞和部分跨行归属仍保留；七页全已见，不宣称新盲测。见[本轮完整结果]({target})。下方V8及更早记录保留。'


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
        record['baseline_v8']={k:old[k] for k in (*METRICS,'status','prediction','detected_line_count','crop_keys')};compact.append(record)
    generated={folder/'records.json':encoded({'role':'All168 full scores, references and ordered predictions; heavy detector diagnostics remain in the complete frozen study','complete_study':str(a.study),'records':compact}),folder/'report-summary.json':encoded({'role':'All42 summaries; three main cohorts never pooled','summary':d['value']['summary']}),folder/'paired-regressions.json':encoded({'role':'Every paired increase in normalized or raw CER/WER','normalized_regressions':sum(any(k in r['regression_fields'] for k in ('cer','wer')) for r in regressions),'raw_only_regressions':sum(not any(k in r['regression_fields'] for k in ('cer','wer')) for r in regressions),'records':regressions})}
    document=results_markdown(a,d,regressions)
    generated[root/'geometry_correction/CROSS_PAGE_V9_RESULTS.md']=document.encode()
    generated[folder/'RESULTS.md']=('See [written results](../../CROSS_PAGE_V9_RESULTS.md). Full verified frozen study: '+str(a.study)+'\n').encode()
    original_progress_bytes={}
    for rel,target in [('README.md','geometry_correction/CROSS_PAGE_V9_RESULTS.md'),('TODO.md','geometry_correction/CROSS_PAGE_V9_RESULTS.md'),('geometry_correction/README.md','CROSS_PAGE_V9_RESULTS.md')]:
        path=root/rel;original_progress_bytes[path]=path.read_bytes()
        generated[path]=prepend_preserving(original_progress_bytes[path].decode(),progress_entry(d,target)).encode()
    copies={folder/'manifest.json':a.study/'manifest.json',folder/'protocol.json':a.study/'protocol.json',folder/'freeze.json':a.study/'freeze.json',folder/'run.json':a.study/'evaluation/run.json',folder/'baseline-provenance.json':a.study/'baseline-provenance.json',folder/'recognition-attempt-001.json':a.study/'recognition-attempt-001.json',folder/'audit/postflight-review.json':a.postflight,folder/'audit/test-verification.json':a.study/'audit/test-verification.json',folder/'audit/tests.log':a.study/'audit/tests.log',folder/'audit/report-figure-review.json':a.figure_review,folder/'audit/report-storage-tests.json':a.report_test_proof,folder/'replay/report.py':a.report_source}
    for rel in ('report-data.json','timing-review.json','html-verification.json','report-evidence-inputs.json'):copies[folder/rel]=a.report_dir/rel
    for name in FIGURES:copies[folder/'figures'/name]=a.report_dir/'figures'/name
    for name in ('report-before-storage.py','test_report_storage.py','report-storage-tests.log','report-storage-plan.md','test_deliver.py','delivery-helper-tests.json','delivery-helper-tests.log'):
        source=a.report_source.parent/name
        if source.exists():copies[folder/'replay'/name]=source
    for name in ('main-extension-visual-review.json','main-legacy-visual-review.json','paper-domain-development-ledger.json','paper-domain-final-cross-review.json','candidate-source-final.json'):
        source=a.study/'audit'/name
        if source.exists():copies[folder/'audit'/name]=source
    copies[folder/'replay/deliver.py']=Path(__file__)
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
    old_docs=[root/'geometry_correction/CROSS_PAGE_V8_RESULTS.md',root/'geometry_correction/CROSS_PAGE_V8_STUDY.md',root/'geometry_correction/results/v8-shadow-safety/RESULTS.md']
    history={str(p.relative_to(root)):sha(p) for p in old_docs if p.exists()}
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
    proof={'status':'passed','date':DATE,'stable_study_id':'geometry-crosspage-v9-20261130','complete_verified_study':str(a.study),'report_display_directory':str(a.report_dir),'results_sha256':d['results_sha'],'freeze_sha256':d['freeze_sha'],'independent_POST_sha256':sha(a.postflight),'records':168,'summary_rows':42,'frozen_payloads_fresh_SHA':d['frozen_payloads_fresh_SHA'],'project_tests':409,'separate_report_storage_tests':11,'cohorts_separate':True,'all_paired_regressions_included':len(regressions),'unchanged_V8_history_document_sha256':history,'prior_progress_file_sha256':{str(p.relative_to(root)):v for p,v in original_progress.items()},'source_files_sha256':source_hashes,'delivered_sha256':delivered,'no_model_or_pipeline_calls':True,'helper_source_sha256':sha(__file__)}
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
    p.add_argument('--report-source',type=Path,default=Path(__file__).with_name('report.py'))
    p.add_argument('--report-test-proof',type=Path,default=Path(__file__).with_name('report-storage-tests.json'))
    p.add_argument('--storage-proof',type=Path)
    p.add_argument('--audit-file',type=Path,action='append',default=[],help='Additional exact audit/correction/error record, repeatable')
    p.add_argument('--execute',action='store_true',help='Write repository delivery only after every proof passes')
    a=p.parse_args()
    for name in ('study','baseline_store','report_dir','postflight','figure_review','repo','report_source','report_test_proof','storage_proof'):
        value=getattr(a,name)
        if value is not None:setattr(a,name,value.resolve())
    a.audit_file=[path.resolve() for path in a.audit_file]
    d=verify_inputs(a);print(json.dumps(publish(a,d),indent=2,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
