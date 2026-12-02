"""Offline report for the matched four-method dense-field DocRes study."""
import argparse
import html
import json
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageFont

METHODS = ('raw', 'v1', 'v2', 'docres')
LABELS = {'raw': '原始页', 'v1': 'V1', 'v2': 'V2', 'docres': 'DocRes'}
ISSUES = {
    'learned_field_fullframe_left_ink_loss': ('学习场在整页阶段裁掉左侧字母', '输入保留的左侧字母在 DocRes 官方参考与共同输出中均已缺失，早于自动行提议；这是学习场的取景损失。'),
    'automatic_quad_omits_standalone_initial': ('自动行框遗漏独立首字母', '完整页保留独立首字母，自动行框却从下一个单词开始，因此裁图漏字。'),
    'learned_curvature_and_straight_quad_interaction': ('学习到的弯曲与直行框不匹配', '行首文字在完整页仍可见，但向上弯曲后被冻结直行框排除，部分裁图还混入背景。'),
    'learned_fold_and_severe_page_deformation': ('学习到的折叠与严重页面变形', '官方参考和共同输出均出现严重 U 形变形与首行压缩/拖影；独立三角网格分析确认折叠。裁图漏掉行首并混入邻行或打孔，有限折叠场仍原样保留。'),
    'inherited_automatic_guide_truncation_and_neighbor_ink': ('控制分支已有的行首裁切与混行', '控制分支的自动行框遗漏部分行首，并混入相邻行。这些已有失败未被修补或删除。'),
    'inherited_automatic_guide_leading_word_loss': ('控制分支已有的行首文字遗漏', '部分控制裁图遗漏行首文字；本照片的 DocRes 输出保留了可见行首，但未因此逐图选择或替换方法。'),
    'inherited_automatic_initial_word_loss': ('控制分支已有的首词遗漏', '自动行框或裁图遗漏原本可见的首词，仍保留其预测与完整参照分母。'),
    'inherited_cloth_false_rows_and_overwide_guides': ('控制分支已有的背景误检与过宽行框', '布料等背景被提议为额外行，部分行框过宽；这些额外行全部参与页指标。'),
    'uniform_bbox_fallback_retains_false_rows': ('整组行框回退保留了背景误检', '联合隔离失败后，全部提议统一使用行框裁图，包括错误的背景提议，未按文字或行数删除。'),
}
STYLE = "body{font:16px/1.6 -apple-system,sans-serif;color:#203047;background:#f4f6f9;margin:0}main{max-width:1500px;margin:auto;padding:28px}table{border-collapse:collapse;background:white;width:100%;margin:14px 0}td,th{border:1px solid #cdd6e2;padding:10px;text-align:left;vertical-align:top}th{background:#edf2f8}small{display:block;color:#596579}details{background:white;border:1px solid #cdd6e2;padding:14px;margin:14px 0}summary{cursor:pointer;font-weight:650}.notice{background:#e6effc;padding:16px}.warning{background:#fff0d1;padding:14px}.images{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.images img{width:100%;height:330px;object-fit:contain;background:#edf0f4}.crop,.sheet{max-width:100%;height:auto}.text{white-space:pre-wrap;overflow-wrap:anywhere;font-family:Georgia,serif}a{color:#1755a0}.bad{color:#9d2525}@media(max-width:700px){main{padding:12px}.images{grid-template-columns:1fr}table{font-size:12px}td,th{padding:6px}}"


def esc(value):return html.escape(str(value), quote=True)
def pct(value):return f'{float(value)*100:.2f}%'


def url(study, relative):
    path=(study/relative).resolve()
    if not path.is_relative_to(study):raise ValueError('Artifact path escapes study')
    return quote(path.relative_to(study).as_posix(),safe='/')


def image(study, relative, label, css='crop'):
    if relative is None or not (study/relative).is_file():return f'<p class="bad">{esc(label)}：未生成</p>'
    target=url(study,relative)
    return f'<a href="{target}" target="_blank" rel="noopener"><img class="{css}" loading="lazy" src="{target}" alt="{esc(label)}；点击原尺寸"></a><small>{esc(label)}</small>'


def contact_sheets(study, samples, records):
    output=study/'contact-sheets';output.mkdir(exist_ok=True);paths={}
    font_path=Path('/System/Library/Fonts/Supplemental/Arial.ttf')
    font=ImageFont.truetype(str(font_path),17) if font_path.is_file() else ImageFont.load_default(size=17)
    for sample in samples:
        group=[records[(sample,m)] for m in METHODS];rows=[];heights=[]
        for i in range(max(len(r['crop_paths']) for r in group)):
            row=[]
            for record in group:
                path=record['crop_paths'][i] if i<len(record['crop_paths']) else None;thumb=None
                if path is not None:
                    url(study,path)
                    with Image.open(study/path) as source:thumb=source.convert('RGB')
                    factor=min(608/thumb.width,280/thumb.height)
                    thumb=thumb.resize((max(1,round(thumb.width*factor)),max(1,round(thumb.height*factor))),Image.Resampling.LANCZOS)
                row.append(thumb)
            rows.append(row);heights.append(max(96,max((im.height for im in row if im is not None),default=0)+46))
        canvas=Image.new('RGB',(2560,100+sum(heights)),'#edf0f4');draw=ImageDraw.Draw(canvas)
        draw.text((16,10),sample+' | own detection order; NOT physical-row alignment',fill='#203047',font=font)
        for col,record in enumerate(group):draw.text((col*640+16,48),record['geometry'].upper()+f" | {len(record['crop_paths'])} detected",fill='#203047',font=font)
        top=100
        for i,(row,height) in enumerate(zip(rows,heights)):
            for col,thumb in enumerate(row):
                left=col*640;draw.rectangle((left,top,left+639,top+height-1),fill='white',outline='#cdd6e2')
                draw.text((left+16,top+6),f'Detection {i+1:02d}',fill='#596579',font=font)
                if thumb is not None:canvas.paste(thumb,(left+16,top+34))
                else:draw.text((left+16,top+38),'NO CROP / NO SLOT',fill='#9d2525',font=font)
            top+=height
        target=output/f'{sample}--four-methods.png';canvas.save(target);paths[sample]=str(target.relative_to(study))
    return paths


def score(record):
    if 'cer' not in record:return 'OCR 尚未完成'
    return f'<b>{pct(record["cer"])}</b> / {pct(record["wer"])}<small>字符错误 {record["char_errors"]}/{record["char_count"]}；词错误 {record["word_errors"]}/{record["word_count"]}</small>'


def summary_table(summary, subset, records):
    parts=['<table><tr><th>方法</th><th>页 CER / WER</th><th>检测行 / 参照行</th><th>计数完全一致照片</th><th>绝对计数误差和</th><th>可用裁图 / 执行失败或无行照片</th><th>整组行框回退照片</th></tr>']
    for r in summary:
        if r['subset']!=subset:continue
        group=[v for v in records if v['geometry']==r['geometry'] and (subset=='all11' or v['capture_condition'] in {'tilt_medium','tilt_strong'})]
        fallback=sum(v.get('extraction_mode')=='isolation_failed_bbox_all_rows' for v in group)
        count_error=sum(abs(v['detected_line_count']-v['reference_line_count']) for v in group)
        parts.append(f'<tr><th>{esc(LABELS[r["geometry"]])}</th><td>{score(r)}</td><td>{r["detected_lines"]}/{r["reference_lines"]}</td><td>{r["exact_count_captures"]}/{r["captures"]}</td><td>{count_error}</td><td>{r["usable_crops"]} / {r["failures"]}</td><td>{fallback}/{len(group)}</td></tr>')
    return ''.join(parts)+'</table>'


def generate(study, contacts_only=False):
    study=Path(study).resolve();evaluation=study/'evaluation'
    data=json.loads((evaluation/('plan.json' if contacts_only else 'results.json')).read_text());records=data['records']
    qa=json.loads((study/'image-qa.json').read_text()) if (study/'image-qa.json').is_file() else {}
    manifest=json.loads((study/'manifest.json').read_text())['records'];samples=[r['sample_id'] for r in manifest];by_id={r['sample_id']:r for r in manifest}
    indexed={(r['sample_id'],r['geometry']):r for r in records}
    if len(indexed)!=len(records) or len(records)!=len(samples)*4:raise ValueError('Require all four methods for every capture')
    for sample in samples:
        for method in METHODS:
            r=indexed[(sample,method)]
            if r['reference']!=by_id[sample]['lines']:raise ValueError('Fixed references changed')
            if r.get('expected_count_used') or r.get('manual_guides_used_for_detection'):raise ValueError('Image-only inference contract changed')
            if not contacts_only and len(r['prediction'])!=len(r['crop_paths']):raise ValueError('Prediction/crop slots changed')
    sheets=contact_sheets(study,samples,indexed)
    parts=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',f'<title>DocRes 几何 · 四方法匹配实验</title><style>{STYLE}</style><main><h1>DocRes 几何：四方法匹配实验</h1>',
           '<p class="notice">三页、11 张照片全部已见。本轮 V5 对原始页、V1、V2、DocRes <b>全部重新按同一稠密场采样协议评测</b>：共同的三次 B 样条插值与白边填充、原图一次正文采样、同一自动行提议与隔离政策。自动检测和 DocRes 只使用图像，不输入预期行数、人工行框/正文 ROI、参照文字或 OCR 结果。</p>',
           '<p><b>主指标按页计算：</b>按阅读顺序分别连接全部参照行与全部预测行，保留多检、漏检、不可用裁图和失败页；CER 不截断。连接时的行间空格使分母与 V3 逐物理行指标不同。V4 旧表属于历史协议，不能与本轮某一行拼接为“四方法对照”。</p>',
           '<p>模型使用固定上游源码与 SHA-256 校验的社区镜像权重；未独立与作者 OneDrive 文件逐字节比对。当前是 CPU FP32 路径，保存的神经输出所对应的预/后处理复核，不等于 CUDA 神经网络输出逐数值一致。</p>',
           '<p class="warning">DocRes 原生参考输出使用 cv2 线性插值与黑边，仅用于验证官方计算路径；主表使用四方法共同的三次 B 样条 / 白边输出。稠密反向场中的有限折叠映射只记录、不清理；支持率与 Jacobian 不是笔画完整率。源支持率只表示输出像素能找到原图来源，不表示原图每段文字都被输出覆盖。DocRes 没有被拟合成虚构的 H，也不报告由假 H 导出的角点误差。全体页面已用于开发，不构成新盲测。</p>']
    links=[('manifest.json','固定清单'),('evaluation/plan.json','冻结检测与裁图计划'),('evaluation/run.json','模型/源文件/运行记录'),('asset-specification.json','模型资产规格'),('retrieval-records.json','检索与校验记录'),('parity/NOTES.md','CPU 路径复核说明'),('parity/adapter-parity-fake-forward.json','假前向复核'),('parity/first-actual-prediction-parity.json','首次实际输出复核'),('parity/actual-common-pixel-grid-review.json','全部实际输出与像素来源复核'),('parity/actual-common-crop-hashes.json','全部裁图哈希'),('first-smoke-timing.json','首次单图耗时与内存'),('pre-ocr-verification.json','识别前冻结复核'),('verification.json','最终完整性复核'),('REPRODUCE.txt','复现命令'),('RESULTS.md','结果说明'),('summary.json','独立汇总 JSON')]
    if not contacts_only:links.append(('evaluation/results.json','完整结果与预测'))
    parts.append('<p>'+' · '.join(f'<a href="{url(study,p)}">{esc(label)}</a>' for p,label in links if (study/p).is_file())+'</p>')
    if contacts_only:parts.append('<p class="notice">图像 QA 预览：尚未显示 OCR 数字或预测；所有自动裁图完整列出。</p>')
    else:
        summaries={(r['subset'],r['geometry']):r for r in data['summary']}
        parts.append(f'<p class="notice">共同 V5 自动行协议下，全 11 张 DocRes 页 CER 为 {pct(summaries[("all11","docres")]["cer"])}，V2 为 {pct(summaries[("all11","v2")]["cer"])}，原始页为 {pct(summaries[("all11","raw")]["cer"])}；五张倾斜页 DocRes 为 {pct(summaries[("five_tilts","docres")]["cer"])}，V2 为 {pct(summaries[("five_tilts","v2")]["cer"])}。以下完整保留逐图改善与退化，不逐图选择赢家。</p>')
        parts+=['<h2>全部 11 张照片</h2>',summary_table(data['summary'],'all11',records),'<h2>五张完整倾斜页</h2>',summary_table(data['summary'],'five_tilts',records)]
    if qa.get('cases'):
        parts.append('<h2>识别前图像复核发现的问题</h2><p class="warning">以下负例在查看本轮 OCR 前记录，冻结输出未被修补或删除。复核 GO 仅表示允许带着这些失败继续计分，不是图像质量合格。源支持率、正 Jacobian、检测行数相同，都不能证明字母或笔画完整保留。</p><p><a href="image-qa.json">完整图像复核记录</a> · <a href="IMAGE_QA_NOTES.md">实际图像复核说明</a></p><ul>')
        for case in qa['cases']:
            targets=[s.strip() for s in case['sample_id'].split(' / ') if s.strip() in samples]
            anchors=' / '.join(f'<a href="#{esc(s)}">{esc(s)}</a>' for s in targets)
            parts.append(f'<li>{anchors or esc(case["sample_id"])} · {esc(case.get("geometry",""))} · {esc(ISSUES.get(case["issue"],(case["issue"],))[0])}</li>')
        parts.append('</ul>')
    figure_names=('01-common-protocol-cer.png','02-g01-medium-common.png','03-g02-clear-framing-loss.png','04-g03-strong-fold.png')
    figures=[study/'figures'/name for name in figure_names if (study/'figures'/name).is_file()]
    if figures:
        parts.append('<h2>汇总图与实际案例</h2>')
        if (study/'figures/figure-data.json').is_file():parts.append('<p><a href="figures/figure-data.json">图表数据与来源</a></p>')
        captions={'01-common-protocol-cer.png':'共同 V5 协议：全部照片与倾斜页 CER', '02-g01-medium-common.png':'g01 中等透视：共同完整页与原图一次采样裁图', '03-g02-clear-framing-loss.png':'g02 清晰页：学习场在完整页阶段裁字', '04-g03-strong-fold.png':'g03 强透视：学习场折叠与 U 形变形'}
        for figure in figures:parts.append(image(study,str(figure.relative_to(study)),captions.get(figure.name,figure.stem.replace('-',' '))))
    parts.append('<p>状态仅为程序执行状态，不是保字质量判定。四列联系表仅按各方法自己的检测阅读序号排版，不表示同一序号是同一物理行。等比例缩放仅用于显示；点击图像可打开完整原文件。计数一致也可能裁词、混行或损失淡笔画。</p>')
    for sample in samples:
        row=by_id[sample];parts.append(f'<details id="{esc(sample)}"><summary>{esc(sample)} · {esc(row["capture_condition"])}</summary>')
        for case in qa.get('cases',[]):
            if sample in [s.strip() for s in case['sample_id'].split(' / ')]:
                title,description=ISSUES.get(case['issue'],(case['issue'],case['details']))
                parts.append(f'<p class="warning"><b>{esc(case.get("geometry",""))}：{esc(title)}</b><br>{esc(description)}</p><details><summary>原始复核措辞与具体数值</summary><p>{esc(case["details"])}</p></details><p>')
                for path in case.get('artifacts',[]):
                    if (study/path).is_file():parts.append(f'<a href="{url(study,path)}">{esc(Path(path).name)}</a> · ')
                parts.append('</p>')
        parts.append(image(study,row['source_input'],'完整原始照片'))
        parts.append('<h3>固定参照全文</h3><ol>'+''.join(f'<li class="text">{esc(t)}</li>' for t in row['lines'])+'</ol>')
        parts.append('<table><tr><th>方法</th><th>页 CER / WER</th><th>检测行 / 参照行 / 可用裁图</th><th>状态 / 提取政策</th></tr>')
        for method in METHODS:
            r=indexed[(sample,method)];parts.append(f'<tr><th>{esc(LABELS[method])}</th><td>{score(r)}</td><td>{r.get("detected_line_count",len(r["crop_paths"]))}/{r.get("reference_line_count",len(row["lines"]))}/{r.get("usable_crop_count",sum(p is not None for p in r["crop_paths"]))}</td><td>{esc(r["status"])} / {esc(r.get("extraction_mode",""))}<small>准备总计 {float(r.get("preparation_elapsed_ms",0)):.2f} ms（含保存，不含 OCR）</small></td></tr>')
        parts.append('</table>'+image(study,sheets[sample],'四方法检测序号联系表','sheet'))
        for method in METHODS:
            r=indexed[(sample,method)];base=f'evaluation/{method}/{sample}'
            parts.append(f'<details><summary>{esc(LABELS[method])}：完整图像、诊断、全部裁图与预测</summary>')
            if r.get('error'):parts.append(f'<p class="bad">失败：{esc(r["error"])}</p>')
            if r.get('isolation_failure'):parts.append(f'<p class="warning">联合隔离失败，所有提议统一回退为行框；额外行未删除。原因：{esc(r["isolation_failure"])}</p>')
            parts.append('<div class="images">')
            for path,label in [(r.get('common_image_path'),'主指标：共同三次 B 样条 / 白边完整页'),(r.get('proposal_path'),'自动提议叠图'),(r.get('body_path',base+'/body.png'),'原图一次采样正文'),(r.get('seams_path',base+'/seams.png'),'隔离缝叠图')]:parts.append('<div>'+image(study,path,label)+'</div>')
            if method=='docres':
                parts.append('<div>'+image(study,r.get('canonical_image_path'),'仅复核：官方 cv2 线性 / 黑边完整页')+'</div>')
                parts.append('<div>'+image(study,r.get('mask_path',base+'/document_mask.png'),'MBD 文档掩码；不代表文字保留率')+'</div>')
            parts.append('</div>')
            model=r.get('model_diagnostics') or {}
            if model:
                names=[('source_support_fraction','源像素中心支持率',True),('jacobian_negative_fraction','负 Jacobian 比例',True),('jacobian_nonpositive_fraction','非正 Jacobian 比例',True),('jacobian_near_zero_fraction','近零 Jacobian 比例',True),('jacobian_min','Jacobian 最小值',False),('jacobian_max','Jacobian 最大值',False)]
                parts.append('<table><tr><th>DocRes 诊断</th><th>值（有限折叠未删除）</th></tr>')
                for key,label,is_pct in names:
                    if key in model:parts.append(f'<tr><th>{esc(label)}</th><td>{pct(model[key]) if is_pct else esc(model[key])}</td></tr>')
                for key,value in model.get('stage_ms',{}).items():parts.append(f'<tr><th>{esc(key)} 阶段耗时</th><td>{float(value):.2f} ms</td></tr>')
                parts.append('</table><small>此表 Jacobian 使用梯度差分；独立三角网格复核的定义与数值另见图像复核记录。阶段计时不含单次初始化，不能视为所有设备的性能保证。CPU FP32 路径不宣称与 CUDA 逐数值相同。</small>')
                if model.get('warnings'):parts.append('<p class="warning">'+esc('；'.join(model['warnings']))+'</p>')
            parts.append('<h3>全部自动裁图 / 预测</h3>')
            predictions=r.get('prediction',['OCR 尚未完成']*len(r['crop_paths']))
            for i,(path,prediction) in enumerate(zip(r['crop_paths'],predictions)):
                parts.append(f'<p><b>检测 {i+1}</b></p>'+image(study,path,f'检测 {i+1} 原尺寸裁图')+f'<p class="text">{esc(prediction) if prediction else "（空预测，保留分母）"}</p>')
            if not r['crop_paths']:parts.append('<p class="bad">零裁图：空页预测，完整参照分母保留。</p>')
            parts.append('</details>')
        parts.append('</details>')
    parts.append('<p>此离线报告只读取冻结结果，不执行模型、检测或 OCR，不按每图最好结果筛选方法。</p></main></html>')
    target=study/('IMAGE_QA.html' if contacts_only else 'REPORT.html');target.write_text(''.join(parts),encoding='utf-8');return target


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--study',type=Path,required=True);parser.add_argument('--contacts-only',action='store_true');args=parser.parse_args();print(generate(args.study,args.contacts_only))


if __name__=='__main__':main()
