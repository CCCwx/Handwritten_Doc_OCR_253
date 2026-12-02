"""Display the saved seven-page development regression; no pipeline/model calls."""
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import re
import shutil

BASE = Path('/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an')
OUT = BASE / 'outputs/geometry-crosspage-v8-20261130'
METHODS = ('raw', 'g', 'gs', 'gb', 'gsb', 'gbs')
LABELS = dict(zip(METHODS, ('Raw', 'G', 'G→S', 'G→B', 'G→S→B', 'G→B→S')))
COHORTS = ('legacy_real11', 'extension_real14', 'mixed3')
TITLES = {'legacy_real11': '旧三页：11 张真实照片',
          'extension_real14': '扩展四页：14 张真实照片',
          'mixed3': '旧三页派生：3 张半合成混合输入'}
PARENTS = (BASE / 'outputs/pipeline-v7-raw-prefix-20261129',
           BASE / 'outputs/geometry-crosspage-v7-20261129')
MIRRORS = {str(PARENTS[0]): Path('/private/tmp/ece253-raw-prefix-inference-20261129-5p_vgtoe'),
           str(PARENTS[1]): Path('/private/tmp/ece253-crosspage-v7-restoration-cache')}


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


class SavedEvidence:
    """Read immutable parent PNGs through hash-checked ordinary local aliases."""
    def __init__(self, provenance):
        self.parents = {}
        self.consumed = {}
        self.provenance = {p['study']:p for p in provenance['parents']}
        for parent in PARENTS:
            entry = self.provenance[str(parent)]
            assert sha(parent/'evaluation/run.json') == entry['run_sha256']
            assert sha(parent/'evaluation/results.json') == entry['results_sha256']
            run, results = read(parent/'evaluation/run.json'), read(parent/'evaluation/results.json')
            self.parents[str(parent)] = (run, {(r['sample_id'],r['method']):r for r in results['records']})

    def record(self, row):
        return self.parents[row['baseline_study']][1][row['sample_id'],row['method']]

    def image(self, row, relative):
        if not relative:
            return None
        parent = row['baseline_study']; run = self.parents[parent][0]
        digest = run['artifact_sha256'][relative]
        alias = MIRRORS[parent]/relative
        source = alias if alias.is_file() else Path(parent)/relative
        assert sha(source) == digest, str(source)
        target = OUT/'report-assets/baseline'/Path(digest+Path(relative).suffix)
        if target.exists():
            assert sha(target) == digest
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            assert sha(target) == digest
        self.consumed[str(target.relative_to(OUT))] = dict(parent_study=parent,
            parent_relative_path=relative, actual_read_path=str(source), sha256=digest)
        return target


def make_figures(records, summaries, by_id, evidence):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from PIL import Image, ImageDraw, ImageFont
    figures = OUT/'figures'; figures.mkdir(exist_ok=True)
    names = []
    english = ('Legacy real: 11 captures / 3 seen pages',
               'Extension real: 14 captures / 4 seen pages',
               'Semi-mixed: 3 inputs derived from the legacy pages')
    for index,(cohort,title) in enumerate(zip(COHORTS,english),1):
        data = [summaries[cohort,m] for m in METHODS]
        xs = list(range(6)); width = .36
        fig, ax = plt.subplots(figsize=(10.5,4.6), layout='constrained')
        ax.bar([x-width/2 for x in xs], [r['before']['cer']*100 for r in data], width, label='V7 baseline', color='#7b8da4')
        ax.bar([x+width/2 for x in xs], [r['after']['cer']*100 for r in data], width, label='V8 repair', color='#167e89')
        ax.set(xticks=xs, xticklabels=[LABELS[m] for m in METHODS], ylabel='Whole-page CER (%)',
               title=title+'\nDevelopment regression; no pooled score or unseen-test claim')
        ax.legend(); ax.grid(axis='y',alpha=.2); ax.set_axisbelow(True)
        path=figures/f'{index:02d}-{cohort}-cer.png';fig.savefig(path,dpi=170);plt.close(fig);names.append(path)
    font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',18)
    index={(r['sample_id'],r['method']):r for r in records}
    def open_image(path):
        with Image.open(path) as im:return im.convert('RGB').copy()
    def paste(canvas,path,x,y,width,height,top_half=False):
        if path is None:return
        im=open_image(path)
        if top_half:im=im.crop((0,0,im.width,(im.height+1)//2))
        im.thumbnail((width,height));canvas.paste(im,(x,y))
    sid='writer1-p07-shadow-hard';r=index[sid,'g'];prior=evidence.record(r)
    canvas=Image.new('RGB',(1600,750),'#edf0f4');draw=ImageDraw.Draw(canvas)
    tiles=[(OUT/by_id[sid]['input'],'Input'),
           (evidence.image(r,prior.get('final_image_path')),f"V7 G: {prior['status']}, {prior['detected_line_count']} rows"),
           (OUT/r['final_image_path'] if r.get('final_image_path') else None,f"V8 G: {r['status']}, {r['detected_line_count']} rows"),
           (OUT/r['proposal_path'] if r.get('proposal_path') else None,'V8 actual row proposals')]
    for j,(path,title) in enumerate(tiles):
        draw.text((j*400+10,10),title,font=font,fill='#203047');paste(canvas,path,j*400+10,50,380,650)
    path=figures/'04-p07-hard-page.png';canvas.save(path);names.append(path)
    targets=[(f'writer1-p0{p}-shadow-hard-dark',m) for p in (8,9) for m in ('raw','gs')]
    canvas=Image.new('RGB',(1600,2380),'#edf0f4');draw=ImageDraw.Draw(canvas)
    draw.text((15,8),'Actual proposal overlays, top half displayed only; full frames remain the inference inputs',font=font,fill='#203047')
    for i,(sid,method) in enumerate(targets):
        r=index[sid,method];prior=evidence.record(r);y=45+i*580
        draw.text((15,y),f"{sid.replace('writer1-','')} / {LABELS[method]}: V7 {prior['detected_line_count']} rows -> V8 {r['detected_line_count']} rows",font=font,fill='#203047')
        paste(canvas,evidence.image(r,prior.get('proposal_path')),15,y+40,770,520,True)
        paste(canvas,OUT/r['proposal_path'] if r.get('proposal_path') else None,815,y+40,770,520,True)
    path=figures/'05-deep-shadow-rows.png';canvas.save(path);names.append(path)
    sid='writer1-p08-clear';r=index[sid,'raw'];prior=evidence.record(r)
    canvas=Image.new('RGB',(1600,490),'#edf0f4');draw=ImageDraw.Draw(canvas)
    for j,title in enumerate(('Input full-width row context','V7 actual Raw crop','V8 actual Raw crop')):
        draw.text((j*530+10,10),title,font=font,fill='#203047')
    source=open_image(OUT/by_id[sid]['input'])
    for i in range(3):
        quads=[q for rows in (prior['guides_page_xy'],r['guides_page_xy']) if i<len(rows) for q in rows[i]]
        if quads:
            y0=max(0,int(min(p[1] for p in quads))-3);y1=min(source.height,int(max(p[1] for p in quads))+4)
            context=source.crop((0,y0,source.width,y1));context.thumbnail((510,110));canvas.paste(context,(10,65+i*135))
        old_path=prior['crop_paths'][i] if i<len(prior['crop_paths']) else None
        new_path=r['crop_paths'][i] if i<len(r['crop_paths']) else None
        paste(canvas,evidence.image(r,old_path),540,65+i*135,510,110)
        paste(canvas,OUT/new_path if new_path else None,1070,65+i*135,510,110)
    path=figures/'06-p08-clear-prefix.png';canvas.save(path);names.append(path)
    return names


def main():
    value=read(OUT/'evaluation/results.json');records=value['records'];rows=read(OUT/'manifest.json')['records']
    assert len(records)==168 and len(rows)==28 and len({r['page_id'] for r in rows})==7
    by_id={r['sample_id']:r for r in rows};evidence=SavedEvidence(read(OUT/'baseline-provenance.json'))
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
        assert (item['better'],item['same'],item['worse'])==(stored['better_than_v7'],stored['same_as_v7'],stored['worse_than_v7'])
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
    body=['<h1>V8：七页全部开发回归</h1>',
        '<p>25 张既有真实照片及 3 张派生半合成输入，共 168 条六分支结果。原三页与扩展四页均已用于本次修复，因此全部属于开发回归，不能称新盲测。</p>',
        '<p class="warn">旧真实11、扩展真实14、半合成3分别计分，不提供 pooled 总 CER。全部失败、额外行和完整参考均保留；不按每图分数选择分支，也不默认推荐某个模块顺序。</p>']
    changed=[r['sample_id'] for r in rows if not r['H_same']]
    extension=[r for r in rows if r['cohort']=='extension_real14']
    receipt=read(OUT/'recognition-attempt-001.json')
    run=read(OUT/'evaluation/run.json')
    utc_span=(datetime.fromisoformat(receipt['ended_utc'])-datetime.fromisoformat(receipt['started_utc'])).total_seconds()
    write(OUT/'timing-review.json',dict(receipt_sha256=sha(OUT/'recognition-attempt-001.json'),
        utc_start_to_end_seconds=utc_span,reported_perf_counter_seconds=receipt['recognize_wall_seconds'],
        internal_loop_perf_counter_seconds=receipt['internal_ocr_loop_and_scoring_seconds'],
        utc_and_monotonic_agree=abs(utc_span-receipt['recognize_wall_seconds'])<1,
        discrepancy_cause='not established',end_to_end_latency_claim=False,
        perf_timer_scope='Starts after initial freeze/model-file checks and Torch import; includes combo model construction, OCR loop and final verification; excludes process startup/preflight'))
    legacy_raw=summary['legacy_real11','raw']
    extension_gs=summary['extension_real14','gs']
    body+=['<h2>本轮行为与范围</h2>',
        '<p>新增独立文字链穿边检查，拒绝阴影楔形误框；取消检测和行首延展的绝对背景亮度门限，保留局部对比度及结构约束。长格线过滤须有同一区域的三横三竖实际交叉证据，仅影响分析图。</p>',
        '<p>本轮改变 H 的输入：'+html.escape(', '.join(changed))+f"。扩展14张有 {sum(r['geometry_status']=='skipped' for r in extension)} 张跳过整页几何；这是保守安全处理，不能称为成功校正或纸边检出改善。旧11张真实图的映射与输出形状全部不变。</p>",
        '<p>完整测试362项通过。所有168条重新提取行；'+str(run['restoration_reused_records'])+'条精确复用恢复像素、'+str(run['fresh_restoration_records'])+'条重新恢复。固定模型的一次最终识别运行处理 '+str(receipt['new_unique_ocr_crops'])+' 个新RGB键，既有3579键不改。</p>',
        '<p>旧真实Raw的总CER相同，但'+f"{legacy_raw['better']}张改善、{legacy_raw['same']}张相同、{legacy_raw['worse']}张退化；WER {legacy_raw['before']['wer']:.2%} → {legacy_raw['after']['wer']:.2%}"+'，不能称无回归。旧真实其余五分支的CER保持不变。扩展GS虽总CER下降，仍有'+str(extension_gs['worse'])+'张比V7退化，且本轮GS及两个三模块顺序均高于Raw；不支持无条件叠加S或按每图最优选择分支。</p>',
        '<p class="warn">图像复核保留一个新增干扰：g03强透视Raw的既有孔洞在第3/4行间重新分配，第4行出现孔洞片；原Raw的部分行首残缺、邻行碎字也未完全解决，同图G/GS裁图与V7相同。p09柔影Raw虽恢复8行，第一行仍裁掉The的T/部分h，同图GS该词完整。纸角假行和跨行归属仍须逐例检查；全部实际输出在下方公开计分。</p>',
        '<p>边界保护只在多条可信文字链被切穿时否决，不能认证单行、离散词或纯空白中的切边。文字贴住已确认格线时仍可能从分析mask移除，影响后续定位；原RGB未被该mask修改不等于普遍保字。</p>',
        '<p>recognize主体的perf_counter计时 '+f"{receipt['recognize_wall_seconds']:.2f}"+' 秒，内部读取/解码/缓存/计分 '+f"{receipt['internal_ocr_loop_and_scoring_seconds']:.2f}"+' 秒；该主体计时不含进程启动、前置冻结/模型文件检查和Torch导入。记录的UTC起止跨度为 '+f"{utc_span:.2f}"+' 秒，与perf_counter明显不一致，原因未确定，不能当作连续墙钟耗时或端到端延迟。恢复复用计时继承自父实验；当前H计时含被丢弃的预览warp。<a href="timing-review.json">原值与范围说明</a></p>']
    for name,figure in zip(COHORTS,figure_paths[:3]):
        body+=['<h2>'+TITLES[name]+'</h2>',group_table(name),pic(figure.relative_to(OUT),'固定输入与参考上的 V7 → V8；同页重复拍摄不是独立页面。')]
    body+=['<h2>实际前后图证据</h2>',
        pic(figure_paths[3].relative_to(OUT),'p07-hard：输入、V7 G、V8 G 及当前自动行框；图像显示按版面缩放，推理图未修改。'),
        pic(figure_paths[4].relative_to(OUT),'p08/p09 深阴影 Raw 与 G→S：左旧右新，仅显示实际 proposal 的上半幅；框数与状态取保存记录。'),
        pic(figure_paths[5].relative_to(OUT),'p08-clear Raw 前三个自动检测裁图。输入上下文为旧/新行框纵向并集的全宽区域；序号不是人工真值配准。'),
        '<p>行数吻合不证明首尾文字、孔洞干扰或跨行归属正确。上述展示只读取保存图，不调用处理器或模型，也不会修正预测。</p>',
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
            '<p>V7 全部预测：'+html.escape(' | '.join(prior['prediction']))+'</p>',
            '<p>V8 全部预测：'+html.escape(' | '.join(r['prediction']))+'</p>']
        if r.get('proposal_path'):body+=[pic(r['proposal_path'],'V8 actual automatic proposals / '+r['status'])]
        body+=['<details><summary>全部当前行裁图与逐行文本</summary>']
        for i,(path,prediction) in enumerate(zip(r['crop_paths'],r['prediction']),1):
            body+=['<p>L'+str(i)+': '+html.escape(prediction or '(empty)')+'</p>']
            if path:body+=[pic(path,f'L{i} actual inference crop')]
        if not r['prediction']:body+=['<p>零检测行；全部参考仍计分。</p>']
        body+=['</details></details>']
    body+=['<h2>来源、计分与限制</h2><ul>',
        '<li>Raw 表示不做整页恢复，仍使用当前统一自动行检测/隔离/清理及固定 OCR。G/S/B 与六分支配置一致，所有预测保持实际阅读顺序。</li>',
        '<li>半合成沿用真实 medium 母图的本轮 H，不独立重新检测；其恢复与真实照片分组报告。像素重构与行数检查不等于人工墨迹真值。</li>',
        '<li>这是使用已知失败修复后的七页开发回归。不能用开发分数宣称跨作者、跨设备或全新页面泛化；半合成并非额外独立实体页。</li>',
        '<li><a href="manifest.json">清单与参考</a> · <a href="evaluation/results.json">全部实际结果</a> · <a href="evaluation/run.json">冻结执行记录</a> · <a href="baseline-provenance.json">V7 来源</a> · <a href="report-data.json">展示表格数据</a></li>',
        '</ul>']
    css='body{font:16px/1.6 system-ui;max-width:1450px;margin:35px auto;padding:0 20px;color:#182b3d}h1,h2{line-height:1.3}h2{margin-top:40px}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;margin:15px 0;font-size:14px}td,th{border:1px solid #ccd6df;padding:7px;text-align:left;white-space:nowrap}th{background:#edf2f6}figure{margin:14px 0}img{max-width:100%;height:auto}figcaption{font-size:13px;color:#526575}.warn{background:#fff2d9;padding:15px}.record{border-top:1px solid #d1d9e0;padding:10px 0;overflow-wrap:anywhere}summary{cursor:pointer;font-weight:600}'
    target=OUT/'REPORT.html';target.write_text('<!doctype html><html lang="zh"><meta charset="utf-8"><title>V8 七页开发回归</title><style>'+css+'</style><body>'+'\n'.join(body)+'</body></html>')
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
        report_source_sha256=sha(__file__),baseline_evidence_files=len(evidence.consumed))
    write(OUT/'html-verification.json',proof);print(json.dumps(proof,indent=2),flush=True)


if __name__=='__main__':main()
