"""Display the saved seven-page development regression; no pipeline/model calls."""
import argparse
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import re
import shutil

BASE = Path('/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an')
OUT = BASE / 'outputs/geometry-crosspage-v9-20261130'
DECLARED_STUDY = OUT
METHODS = ('raw', 'g', 'gs', 'gb', 'gsb', 'gbs')
LABELS = dict(zip(METHODS, ('Raw', 'G', 'G→S', 'G→B', 'G→S→B', 'G→B→S')))
COHORTS = ('legacy_real11', 'extension_real14', 'mixed3')
TITLES = {'legacy_real11': '旧三页：11 张真实照片',
          'extension_real14': '扩展四页：14 张真实照片',
          'mixed3': '旧三页派生：3 张半合成混合输入'}
BASELINE = BASE / 'outputs/geometry-crosspage-v8-20261130'



def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def table(rows, columns):
    return '<div class="scroll"><table><thead><tr>' + ''.join('<th>'+html.escape(title)+'</th>' for _,title in columns) + '</tr></thead><tbody>' + ''.join(
        '<tr>'+''.join('<td>'+html.escape(str(row[key]))+'</td>' for key,_ in columns)+'</tr>' for row in rows) + '</tbody></table></div>'


def aggregate(records, before=False):
    values = [r['baseline_metrics'] if before else r for r in records]
    counts = {k: sum(r[k] for r in values) for k in ('char_errors','char_count','word_errors','word_count')}
    return dict(**counts, cer=counts['char_errors']/counts['char_count'],
                wer=counts['word_errors']/counts['word_count'])


def pic(path, caption):
    return '<figure><img loading="lazy" src="'+html.escape(str(path), quote=True)+'"><figcaption>'+html.escape(caption)+'</figcaption></figure>'


def copy_exact(source, target, expected=None):
    source, target = Path(source), Path(target)
    digest = sha(source)
    if expected is not None:assert digest == expected
    if target.exists():assert sha(target) == digest, str(target)
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        assert sha(target) == digest
    return digest


def publish_metadata(study, output):
    for relative in ('manifest.json', 'evaluation/results.json', 'evaluation/run.json', 'baseline-provenance.json'):
        copy_exact(Path(study)/relative, Path(output)/relative)


class SavedEvidence:
    """Display V8 saved PNGs only after binding them to its artifact hashes."""
    def __init__(self, provenance, study=OUT, output=OUT, baseline_store=BASELINE):
        self.study, self.output, self.baseline_store = Path(study), Path(output), Path(baseline_store)
        assert provenance['parent_study']==str(BASELINE)
        assert sha(self.baseline_store/'evaluation/run.json')==provenance['parent_run_sha256']
        assert sha(self.baseline_store/'evaluation/results.json')==provenance['anchored_files_sha256']['evaluation/results.json']
        self.run=read(self.baseline_store/'evaluation/run.json')
        self.records={(r['sample_id'],r['method']):r for r in read(self.baseline_store/'evaluation/results.json')['records']}
        self.current_run=read(self.study/'evaluation/run.json')
        frozen=read(self.study/'freeze.json')['run_before_ocr']
        assert {k:v for k,v in self.current_run.items() if k not in {'ocr','model_files_sha256','cache_source_sha256','torch_threads'}} == frozen
        self.consumed={}

    def record(self,row):
        assert row['baseline_study']==str(BASELINE)
        return self.records[row['sample_id'],row['method']]

    def image(self,row,relative):
        if not relative:return None
        assert row['baseline_study']==str(BASELINE)
        digest=self.run['artifact_sha256'][relative];source=self.baseline_store/relative
        assert sha(source)==digest
        target=self.output/'report-assets/baseline'/(digest+source.suffix)
        copy_exact(source,target,digest)
        self.consumed[str(target.relative_to(self.output))]=dict(parent_study=str(BASELINE),
            parent_relative_path=relative,actual_read_path=str(source),sha256=digest)
        return target

    def current(self, relative):
        if not relative:return None
        path=Path(relative)
        assert not path.is_absolute() and '..' not in path.parts
        source=self.study/path;digest=self.current_run['artifact_sha256'][relative]
        target=self.output/'report-assets/current'/(digest+source.suffix)
        copy_exact(source,target,digest)
        self.consumed[str(target.relative_to(self.output))]=dict(declared_study=str(DECLARED_STUDY),
            study_relative_path=relative,actual_read_path=str(source),sha256=digest)
        return target


def make_figures(records,summaries,by_id,evidence):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from PIL import Image,ImageDraw,ImageFont
    folder=OUT/'figures';folder.mkdir(exist_ok=True);names=[]
    english=('Legacy real: 11 captures / 3 seen pages','Extension real: 14 captures / 4 seen pages',
             'Semi-mixed: 3 derived inputs / same legacy pages')
    for number,(cohort,title) in enumerate(zip(COHORTS,english),1):
        data=[summaries[cohort,m] for m in METHODS];xs=list(range(6));width=.36
        fig,ax=plt.subplots(figsize=(10.5,4.6),layout='constrained')
        ax.bar([x-width/2 for x in xs],[r['before']['cer']*100 for r in data],width,label='V8 baseline',color='#7b8da4')
        ax.bar([x+width/2 for x in xs],[r['after']['cer']*100 for r in data],width,label='V9 repair',color='#167e89')
        ax.set(xticks=xs,xticklabels=[LABELS[m] for m in METHODS],ylabel='Whole-page CER (%)',
            title=title+'\nDevelopment regression; no pooled score or unseen-test claim')
        ax.legend();ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
        path=folder/f'{number:02d}-{cohort}-cer.png';fig.savefig(path,dpi=170);plt.close(fig);names.append(path)
    font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',18)
    index={(r['sample_id'],r['method']):r for r in records}
    def open_image(path):
        with Image.open(path) as im:return im.convert('RGB').copy()
    def paste(canvas,path,x,y,width,height):
        if path is None:return
        im=open_image(path);im.thumbnail((width,height));canvas.paste(im,(x,y))
    def crop_path(record,i,old=False):
        if i>=len(record['crop_paths']) or record['crop_paths'][i] is None:return None
        return evidence.image(index[record['sample_id'],record['method']],record['crop_paths'][i]) if old else evidence.current(record['crop_paths'][i])
    sid='writer1-p09-shadow-soft';row=index[sid,'raw'];old=evidence.record(row)
    canvas=Image.new('RGB',(1600,420),'#edf0f4');draw=ImageDraw.Draw(canvas)
    for j,title in enumerate(('Full-width input row context','V8 first automatic Raw crop','V9 first automatic Raw crop')):
        draw.text((j*530+10,12),title,font=font,fill='#203047')
    points=[p for r in (row,old) if r['guides_page_xy'] for p in r['guides_page_xy'][0]]
    if points:
        source=open_image(evidence.current(by_id[sid]['input']))
        y0=max(0,int(min(p[1] for p in points))-3);y1=min(source.height,int(max(p[1] for p in points))+4)
        context=source.crop((0,y0,source.width,y1));context.thumbnail((510,180));canvas.paste(context,(10,75))
    paste(canvas,crop_path(old,0,True),540,75,510,180);paste(canvas,crop_path(row,0),1070,75,510,180)
    draw.text((10,330),'Automatic index only; display context does not drive detection or inference.',font=font,fill='#203047')
    path=folder/'04-p09-prefix.png';canvas.save(path);names.append(path)
    targets=[('writer1-p08-clear','gs'),('writer1-p09-clear','gbs')]
    canvas=Image.new('RGB',(1600,1900),'#edf0f4');draw=ImageDraw.Draw(canvas)
    for i,(sid,method) in enumerate(targets):
        row=index[sid,method];old=evidence.record(row);y=i*940+10
        draw.text((10,y),sid+' / '+LABELS[method]+' / FULL proposal frames',font=font,fill='#203047')
        draw.text((10,y+32),f"V8: {old['detected_line_count']} automatic rows",font=font,fill='#203047')
        draw.text((810,y+32),f"V9: {row['detected_line_count']} automatic rows",font=font,fill='#203047')
        paste(canvas,evidence.image(row,old.get('proposal_path')),10,y+70,780,850)
        paste(canvas,evidence.current(row.get('proposal_path')),810,y+70,780,850)
    path=folder/'05-S-full-proposals.png';canvas.save(path);names.append(path)
    height=80+max(len(index[t]['crop_paths']) for t in targets)*195
    canvas=Image.new('RGB',(1600,height),'#edf0f4');draw=ImageDraw.Draw(canvas)
    for j,(sid,method) in enumerate(targets):
        row=index[sid,method];x=j*800+10
        draw.text((x,10),sid+' / '+LABELS[method],font=font,fill='#203047')
        draw.text((x,36),'ALL current automatic crops, including any extras',font=font,fill='#203047')
        for i,path in enumerate(row['crop_paths']):
            y=80+i*195;draw.text((x,y),f'L{i+1}',font=font,fill='#203047')
            paste(canvas,evidence.current(path),x,y+28,780,160)
    path=folder/'06-S-all-current-crops.png';canvas.save(path);names.append(path)
    guards=[('charles-g02-front','raw',4),('writer1-p08-shadow-hard-dark','raw',0),
        ('writer1-p08-shadow-hard-dark','raw',-1),('writer1-p09-shadow-hard-dark','raw',0),
        ('writer1-p09-shadow-hard-dark','raw',-1)]
    canvas=Image.new('RGB',(1600,1050),'#edf0f4');draw=ImageDraw.Draw(canvas)
    draw.text((10,8),'Guard examples: V8 left / V9 right; automatic indices, not GT alignment',font=font,fill='#203047')
    for j,(sid,method,position) in enumerate(guards):
        row=index[sid,method];old=evidence.record(row);y=45+j*200
        draw.text((10,y),sid+f' / automatic crop {position+1 if position>=0 else "last"}',font=font,fill='#203047')
        old_i=position if position>=0 else len(old['crop_paths'])-1
        new_i=position if position>=0 else len(row['crop_paths'])-1
        if old_i>=0:paste(canvas,crop_path(old,old_i,True),10,y+35,780,150)
        if new_i>=0:paste(canvas,crop_path(row,new_i),810,y+35,780,150)
    path=folder/'07-old-I-deep-guards.png';canvas.save(path);names.append(path)
    return names


def main():
    global OUT
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study',type=Path,default=OUT,help='Actual V9 saved-study storage')
    parser.add_argument('--baseline-store',type=Path,default=BASELINE,help='Actual storage of the unchanged declared V8 parent')
    parser.add_argument('--output',type=Path,help='Report destination; defaults to --study')
    parser.add_argument('--test-log',type=Path,help='Defaults to --study/audit/tests.log')
    args=parser.parse_args();study=args.study.resolve();OUT=(args.output or study).resolve()
    OUT.mkdir(parents=True,exist_ok=True)
    args.test_log=args.test_log or study/'audit/tests.log'
    log=args.test_log.read_text()
    matches=re.findall(r'(\d+) passed(?:[^\n]*?) in [0-9.]+s',log)
    assert matches, 'Completed pytest summary not found'
    tests_passed=int(matches[-1])
    value=read(study/'evaluation/results.json');records=value['records'];rows=read(study/'manifest.json')['records']
    assert len(records)==168 and len(rows)==28 and len({r['page_id'] for r in rows})==7
    by_id={r['sample_id']:r for r in rows};evidence=SavedEvidence(read(study/'baseline-provenance.json'),study,OUT,args.baseline_store.resolve())
    publish_metadata(study,OUT)
    summary={}
    expected={(r['subset'],r['method']):r for r in value['summary']}
    assert len(expected)==42
    for (subset,method),stored in expected.items():
        if subset in COHORTS:ids={r['sample_id'] for r in rows if r['cohort']==subset}
        elif subset=='legacy_five_tilts':ids={r['sample_id'] for r in rows if r['cohort']=='legacy_real11' and r['capture_condition'] in ('tilt_medium','tilt_strong')}
        elif subset=='legacy_medium3':ids={r['sample_id'] for r in rows if r['cohort']=='legacy_real11' and r['capture_condition']=='tilt_medium'}
        elif subset=='extension_clear4':ids={r['sample_id'] for r in rows if r['cohort']=='extension_real14' and r['capture_condition']=='clear'}
        elif subset=='extension_shadow10':ids={r['sample_id'] for r in rows if r['cohort']=='extension_real14' and r['capture_condition']!='clear'}
        else:raise ValueError(subset)
        group=[r for r in records if r['sample_id'] in ids and r['method']==method]
        before,after=aggregate(group,True),aggregate(group)
        for key,v in after.items():assert stored[key]==v,(subset,method,key)
        old=[evidence.record(r) for r in group]
        for r,prior in zip(group,old):
            assert r['reference']==prior['reference']
            assert all(prior[k]==v for k,v in r['baseline_metrics'].items())
        item=dict(subset=subset,method=method,before=before,after=after,
            reference_rows=sum(r['reference_line_count'] for r in group),
            before_rows=sum(r['detected_line_count'] for r in old),after_rows=sum(r['detected_line_count'] for r in group),
            before_failures=sum(r['status'] in ('error','no_lines') for r in old),after_failures=sum(r['status'] in ('error','no_lines') for r in group),
            better=sum(r['char_errors']<r['baseline_metrics']['char_errors'] for r in group),
            same=sum(r['char_errors']==r['baseline_metrics']['char_errors'] for r in group),
            worse=sum(r['char_errors']>r['baseline_metrics']['char_errors'] for r in group))
        assert (item['better'],item['same'],item['worse'])==(stored['better_than_v8'],stored['same_as_v8'],stored['worse_than_v8'])
        summary[subset,method]=item
    write(OUT/'report-data.json',{'role':'Seven-page development regression; three main cohorts never pooled',
        'summary':list(summary.values()),'report_source_sha256':sha(__file__)})
    figure_paths=make_figures(records,summary,by_id,evidence)
    def group_table(name):
        rendered=[]
        for method in METHODS:
            d=summary[name,method];a,b=d['before'],d['after']
            rendered.append(dict(method=LABELS[method],cer=f"{a['cer']:.2%} → {b['cer']:.2%}",
                wer=f"{a['wer']:.2%} → {b['wer']:.2%}",chars=f"{a['char_errors']} → {b['char_errors']} / {b['char_count']}",
                words=f"{a['word_errors']} → {b['word_errors']} / {b['word_count']}",rows=f"{d['before_rows']} → {d['after_rows']} / {d['reference_rows']}",
                fails=f"{d['before_failures']} → {d['after_failures']}",paired=f"{d['better']} / {d['same']} / {d['worse']}"))
        return table(rendered,[('method','分支'),('cer','CER 旧→新'),('wer','WER 旧→新'),('chars','字符错误/分母'),
            ('words','词错误/分母'),('rows','检测行旧→新/参考'),('fails','零行或执行失败'),('paired','CER改善/相同/退化')])
    receipt=read(study/'recognition-attempt-001.json');run=read(study/'evaluation/run.json')
    assert receipt['status']=='completed'
    span=(datetime.fromisoformat(receipt['ended_utc'])-datetime.fromisoformat(receipt['started_utc'])).total_seconds()
    assert abs(span-receipt['utc_span_seconds'])<1e-6
    timing=dict(receipt_sha256=sha(study/'recognition-attempt-001.json'),recognize_body_perf_seconds=receipt['recognize_body_perf_seconds'],
        utc_span_seconds=span,internal_loop_perf_seconds=receipt['internal_ocr_loop_and_scoring_seconds'],
        utc_and_perf_agree=abs(span-receipt['recognize_body_perf_seconds'])<1,discrepancy_cause='not established',
        end_to_end_latency_claim=False,body_timer_scope=receipt['body_timer_scope'])
    write(OUT/'timing-review.json',timing)
    body=['<h1>V9：p09行首与S分支背景修复回归</h1>',
        '<p>25张既有真实照片与3张派生半合成输入，共168条六分支结果。七张实体页已全部用于开发；本轮不是新盲测，也没有补拍。</p>',
        '<p class="warn">原真实11、扩展真实14、半合成3分别计分，不池化总CER。完整参考、漏行、额外行、缺失裁图和失败均保留；不按每图最优分数选择分支。</p>',
        '<p>所有28输入、H/output shape与168个G/S/B恢复控制继承V8，经源/config/input/PNG/float身份检查；本轮只重新提取168组行图。Raw也使用本轮统一行处理，不做整页恢复。新增/变化数值源：'+html.escape(', '.join(run['numeric_changed_sources']+run.get('numeric_added_sources',[])))+'。</p>',
        '<p>完整测试'+str(tests_passed)+'项通过；统计来自实际pytest日志（SHA256 '+sha(args.test_log)+'）。固定八文件TrOCR的一次最终识别运行处理'+str(receipt['new_unique_ocr_crops'])+'个新RGB键，4096个历史键保持不变。</p>']
    for name,figure in zip(COHORTS,figure_paths[:3]):
        body+=['<h2>'+TITLES[name]+'</h2>',group_table(name),pic(figure.relative_to(OUT),'固定V8恢复像素上的V8→V9切行/处理差异；同页多拍相关。')]
    body+=['<h2>实际图像证据</h2>',
        pic(figure_paths[3].relative_to(OUT),'p09柔影Raw首个自动裁图：输入全宽上下文、V8、V9。上下文只为展示，不进入检测。'),
        pic(figure_paths[4].relative_to(OUT),'p08-clear GS与p09-clear GBS：左V8、右V9完整proposal；不裁掉纸角/桌面，也不按已知行数筛选。'),
        pic(figure_paths[5].relative_to(OUT),'以上两个S分支目标的全部当前自动裁图，含任何额外行、空白、残留背景。'),
        pic(figure_paths[6].relative_to(OUT),'旧g02原图第五个自动crop与p08/p09深阴影首/末自动crop，左V8右V9；序号不是人工真值对齐。'),
        '<p>正确行数、原RGB未改或图像身份一致都不证明普遍墨迹保全。局部可视检查与全页识别分数是不同证据；剩余裁词、背景、跨行归属和模糊失败必须按实际结果解释。</p>',
        '<h2>预声明次要子集</h2>']
    for name in ('legacy_five_tilts','legacy_medium3','extension_clear4','extension_shadow10'):
        body+=['<h3>'+name+'</h3>',group_table(name)]
    body+=['<h2>完整 168 条数字与预测</h2>']
    numeric=[]
    for r in records:
        p=evidence.record(r);a=r['baseline_metrics']
        numeric.append(dict(sample=r['sample_id'],cohort=r['cohort'],method=LABELS[r['method']],
            status=p['status']+' → '+r['status'],cer=f"{a['cer']:.2%} → {r['cer']:.2%}",
            wer=f"{a['wer']:.2%} → {r['wer']:.2%}",chars=f"{a['char_errors']} → {r['char_errors']} / {r['char_count']}",
            rows=f"{p['detected_line_count']} → {r['detected_line_count']} / {r['reference_line_count']}"))
    body+=[table(numeric,[('sample','输入'),('cohort','组'),('method','分支'),('status','状态'),('cer','CER'),('wer','WER'),('chars','字符错误/分母'),('rows','检测行/参考')])]
    for r in records:
        prior=evidence.record(r)
        body+=['<details class="record"><summary>'+html.escape(r['sample_id']+' / '+LABELS[r['method']])+f" · {r['baseline_metrics']['cer']:.2%} → {r['cer']:.2%}</summary>",
            '<p>完整参考：'+html.escape(' '.join(r['reference']))+'</p>',
            '<p>V8 全部预测：'+html.escape(' | '.join(prior['prediction']))+'</p>',
            '<p>V9 全部预测：'+html.escape(' | '.join(r['prediction']))+'</p>']
        if r.get('proposal_path'):body+=[pic(evidence.current(r['proposal_path']).relative_to(OUT),'V9 actual automatic proposals / '+r['status'])]
        body+=['<details><summary>全部当前行裁图与逐行文本</summary>']
        for i,(path,prediction) in enumerate(zip(r['crop_paths'],r['prediction']),1):
            body+=['<p>L'+str(i)+': '+html.escape(prediction or '(empty)')+'</p>']
            if path:body+=[pic(evidence.current(path).relative_to(OUT),f'L{i} actual inference crop')]
        if not r['prediction']:body+=['<p>零检测行；全部参考仍计分。</p>']
        body+=['</details></details>']
    body+=['<h2>计时、身份与限制</h2>',
        '<p>识别主体perf_counter '+f"{receipt['recognize_body_perf_seconds']:.2f}"+'秒；内部读图/解码/缓存/计分 '+f"{receipt['internal_ocr_loop_and_scoring_seconds']:.2f}"+'秒；UTC起止跨度 '+f"{span:.2f}"+'秒。是否相符：'+str(timing['utc_and_perf_agree'])+'。主体计时排除进程启动、前置冻结/模型文件检查和Torch导入，包含模型构造与最终验证。若UTC与perf有差异，原因未确定，不推测；这些值不是端到端延迟。恢复阶段时钟继承自V8，不冒充本轮实测。</p>',
        '<p>全部页面为已见开发数据；没有独立角点/墨迹像素真值，也不能将作者、设备、纸张和环境混杂的数据写成独立作者泛化。半合成仍来自旧三页，非新增实体。</p>',
        '<p><a href="manifest.json">输入与完整参考</a> · <a href="evaluation/results.json">全部结果</a> · <a href="evaluation/run.json">冻结运行</a> · <a href="baseline-provenance.json">V8来源</a> · <a href="report-data.json">表格数据</a> · <a href="timing-review.json">计时原值</a></p>']
    css='body{font:16px/1.6 system-ui;max-width:1450px;margin:35px auto;padding:0 20px;color:#182b3d}h1,h2{line-height:1.3}h2{margin-top:40px}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;margin:15px 0;font-size:14px}td,th{border:1px solid #ccd6df;padding:7px;text-align:left;white-space:nowrap}th{background:#edf2f6}figure{margin:14px 0}img{max-width:100%;height:auto}figcaption{font-size:13px;color:#526575}.warn{background:#fff2d9;padding:15px}.record{border-top:1px solid #d1d9e0;padding:10px 0;overflow-wrap:anywhere}summary{cursor:pointer;font-weight:600}'
    target=OUT/'REPORT.html';target.write_text('<!doctype html><html lang="zh"><meta charset="utf-8"><title>V9 p09与S背景回归</title><style>'+css+'</style><body>'+'\n'.join(body)+'</body></html>')
    write(OUT/'report-evidence-inputs.json',evidence.consumed)
    links=re.findall(r'(?:src|href)="([^"]+)"',target.read_text());assert all((OUT/html.unescape(link)).is_file() for link in links)
    from PIL import Image
    images={html.unescape(link) for link in links if Path(link).suffix.lower()=='.png'}
    for relative in images:
        with Image.open(OUT/relative) as im:im.verify()
    proof=dict(passed=True,created_utc=datetime.now(timezone.utc).isoformat(),records=168,summary_rows=42,
        cohorts_separate=True,pooled_CER_reported=False,new_model_or_pipeline_calls=0,
        links=len(links),unique_images=len(images),broken_links=0,all_linked_png_crc_checked=True,
        browser_render_checked=False,figures_visually_reviewed=False,report_sha256=sha(target),
        report_source_sha256=sha(__file__),saved_evidence_files=len(evidence.consumed),
        baseline_evidence_files=sum('parent_study' in r for r in evidence.consumed.values()),
        actual_study_read_path=str(study),actual_baseline_read_path=str(args.baseline_store.resolve()),report_output_path=str(OUT),
        declared_parent_study=str(BASELINE),test_log_sha256=sha(args.test_log),tests_passed=tests_passed)
    write(OUT/'html-verification.json',proof);print(json.dumps(proof,indent=2),flush=True)


if __name__=='__main__':main()
