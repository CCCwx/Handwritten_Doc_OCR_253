"""Offline manual/automatic line report; consumes frozen artifacts, never OCR."""
import argparse
import html
import json
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageFont

GEOMETRIES = ("raw", "v1", "v2")
PROTOCOLS = ("manual_native", "automatic_native")
LABELS = {"manual_native": "人工引导控制", "automatic_native": "自动行提议", "raw": "原始页", "v1": "V1", "v2": "V2"}
CSS = "body{font:16px/1.6 -apple-system,sans-serif;color:#203047;background:#f4f6f9;margin:0}main{max-width:1440px;margin:auto;padding:28px}table{border-collapse:collapse;background:white;width:100%;margin:14px 0}td,th{border:1px solid #ccd5e1;padding:10px;text-align:left;vertical-align:top}th{background:#edf2f8}small{display:block;color:#596579}details{background:white;border:1px solid #ccd5e1;padding:14px;margin:14px 0}summary{cursor:pointer;font-weight:650}.notice{background:#e6effc;padding:16px}.warn{background:#fff0cf;padding:14px}.images{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.images img{width:100%;height:320px;object-fit:contain;background:#edf0f4}.crop{max-width:100%;height:auto}.sheet{width:100%;height:auto}.text{white-space:pre-wrap;overflow-wrap:anywhere;font-family:Georgia,serif}a{color:#1755a0}.bad{color:#9e2424}@media(max-width:700px){main{padding:12px}.images{grid-template-columns:1fr}table{font-size:12px}td,th{padding:6px}}"


def esc(value):return html.escape(str(value), quote=True)
def pct(value):return f"{float(value)*100:.2f}%"


def link(study, relative):
    path=(study/relative).resolve()
    if not path.is_relative_to(study):raise ValueError('Artifact path escapes study')
    return quote(path.relative_to(study).as_posix(),safe='/')


def image(study, relative, label, css='crop'):
    if relative is None or not (study/relative).is_file():return f'<p class="bad">{esc(label)}：未生成</p>'
    url=link(study,relative)
    return f'<a href="{url}" target="_blank" rel="noopener"><img class="{css}" loading="lazy" src="{url}" alt="{esc(label)}；点击原尺寸"></a><small>{esc(label)}</small>'


def contacts(study, samples, indexed):
    output=study/'contact-sheets';output.mkdir(exist_ok=True);paths={}
    font_path=Path('/System/Library/Fonts/Supplemental/Arial.ttf')
    font=ImageFont.truetype(str(font_path),18) if font_path.is_file() else ImageFont.load_default(size=18)
    for sample in samples:
        records=[indexed[(sample,'automatic_native',g)] for g in GEOMETRIES];rows=[];heights=[]
        for i in range(max(len(r['crop_paths']) for r in records)):
            row=[]
            for record in records:
                relative=record['crop_paths'][i] if i<len(record['crop_paths']) else None
                thumb=None
                if relative is not None:
                    link(study,relative)
                    with Image.open(study/relative) as source:thumb=source.convert('RGB')
                    factor=min(688/thumb.width,280/thumb.height)
                    thumb=thumb.resize((max(1,round(thumb.width*factor)),max(1,round(thumb.height*factor))),Image.Resampling.LANCZOS)
                row.append(thumb)
            rows.append(row);heights.append(max(96,max((im.height for im in row if im is not None),default=0)+46))
        canvas=Image.new('RGB',(2160,100+sum(heights)),'#edf0f4');draw=ImageDraw.Draw(canvas)
        draw.text((16,10),sample+' | detected reading order (not manual row alignment)',fill='#203047',font=font)
        for col,record in enumerate(records):draw.text((col*720+16,48),record['geometry'].upper()+f" | {len(record['crop_paths'])} detected",fill='#203047',font=font)
        top=100
        for i,(row,height) in enumerate(zip(rows,heights)):
            for col,thumb in enumerate(row):
                left=col*720;draw.rectangle((left,top,left+719,top+height-1),fill='white',outline='#ccd5e1')
                draw.text((left+16,top+6),f'Detection {i+1:02d}',fill='#596579',font=font)
                if thumb is not None:canvas.paste(thumb,(left+16,top+34))
                else:draw.text((left+16,top+38),'NO CROP / NO DETECTION SLOT',fill='#9e2424',font=font)
            top+=height
        path=output/f'{sample}--automatic.png';canvas.save(path);paths[sample]=str(path.relative_to(study))
    return paths


def score(record):
    if 'cer' not in record:return 'OCR 尚未完成'
    return f'<b>{pct(record["cer"])}</b> / {pct(record["wer"])}<small>字符错误 {record["char_errors"]}/{record["char_count"]}；词错误 {record["word_errors"]}/{record["word_count"]}</small>'


def summary_table(summary, subset):
    parts=['<table><tr><th>协议 · 页变换</th><th>页 CER / WER</th><th>检测行 / 参照行</th><th>计数完全一致照片</th><th>绝对计数误差和</th><th>可用裁图 / 失败照片</th></tr>']
    for r in summary:
        if r['subset']!=subset:continue
        parts.append(f'<tr><th>{esc(LABELS[r["protocol"]])} · {esc(LABELS[r["geometry"]])}</th><td>{score(r)}</td><td>{r["detected_lines"]}/{r["reference_lines"]}</td><td>{r["exact_count_captures"]}/{r["captures"]}</td><td>{r["absolute_count_error"]}</td><td>{r["usable_crops"]} / {r["failed_captures"]}</td></tr>')
    return ''.join(parts)+'</table>'


def guide_table(records, subset):
    parts=['<table><tr><th>自动分支 · 页变换</th><th>匹配 TP / 多余 FP / 漏检 FN</th><th>微平均 P / R / F1</th><th>整体行框回退照片</th></tr>']
    for geometry in GEOMETRIES:
        group=[r for r in records if r['protocol']=='automatic_native' and r['geometry']==geometry and (subset=='all11' or r['capture_condition'] in {'tilt_medium','tilt_strong'})]
        tp=sum(r['guide_agreement']['true_positives'] for r in group);fp=sum(r['guide_agreement']['false_positives'] for r in group);fn=sum(r['guide_agreement']['false_negatives'] for r in group)
        precision=tp/(tp+fp) if tp+fp else 0;recall=tp/(tp+fn) if tp+fn else 0;f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0
        fallback=sum(r.get('extraction_mode')=='isolation_failed_bbox_all_rows' for r in group)
        parts.append(f'<tr><th>{esc(LABELS[geometry])}</th><td>{tp} / {fp} / {fn}</td><td>{pct(precision)} / {pct(recall)} / {pct(f1)}</td><td>{fallback}/{len(group)}</td></tr>')
    return ''.join(parts)+'</table>'


def generate(study, contacts_only=False):
    study=Path(study).resolve();evaluation=study/'evaluation'
    data=json.loads((evaluation/('plan.json' if contacts_only else 'results.json')).read_text())
    records=data['records']+(json.loads((study/'manual-control.json').read_text())['records'] if contacts_only else [])
    manifest=json.loads((study/'manifest.json').read_text())['records'];samples=[r['sample_id'] for r in manifest];by_id={r['sample_id']:r for r in manifest}
    indexed={(r['sample_id'],r['protocol'],r['geometry']):r for r in records}
    if len(indexed)!=len(records) or len(records)!=len(samples)*6:raise ValueError('Require matched automatic/manual records for every sample/geometry')
    for sample in samples:
        for protocol in PROTOCOLS:
            for g in GEOMETRIES:
                r=indexed[(sample,protocol,g)]
                if r['reference']!=by_id[sample]['lines']:raise ValueError('Fixed references changed')
                if 'prediction' in r and len(r['prediction'])!=len(r['crop_paths']):raise ValueError('Detected slots or predictions were discarded')
                if protocol=='automatic_native' and (r['expected_count_used'] or r['manual_guides_used_for_detection']):raise ValueError('Automatic proposal contract violated')
    sheets=contacts(study,samples,indexed)
    parts=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',f'<title>自动行提议 · 匹配页 OCR</title><style>{CSS}</style><main><h1>自动行提议与人工引导：匹配页 OCR</h1>',
           '<p class="notice">三页、11 张照片全部已见，仅为探索性开发。自动提议只接收完整已保存页图像；不接收预期行数、人工行框/角点/正文 ROI、参照文字或 OCR 结果。原始页 / V1 / V2 变换固定，不重跑页面检测。随后使用同一原图一次采样与隔离政策。</p>',
           '<p><b>主指标按页计算：</b>分别按阅读顺序连接全部参照行和全部预测行，再计算 CER/WER；人工控制也重新按同一页指标计分。所有多检、漏检与不可用裁图保留，零检测对应空页预测，CER 不截断。<b>连接时增加行间空格，因此分母与 V3 逐物理行累加不同，不能直接用旧百分比声称提升。</b></p>',
           '<p class="warn">人工框只在提议冻结后用于人工引导框一致性诊断。Precision/Recall/F1、IoU、合并/拆分提示都不是像素级检测准确率，也不能证明全部笔画保留；计数一致不等于切行正确。原始像素分支包含采样、分辨率与图像派生隔离掩码变化。若整组隔离失败，所有提议统一回退到行框裁图，保留全部多余行并记录失败原因；不逐行挑选结果。</p>',
           '<p><a href="manifest.json">固定清单</a> · <a href="evaluation/plan.json">检测与裁图冻结计划</a> · <a href="evaluation/run.json">模型、源文件与协议记录</a> · <a href="manual-control.json">人工控制原始记录</a>' + (' · <a href="evaluation/results.json">完整结果</a>' if not contacts_only else '')+'</p>']
    if contacts_only:parts.append('<p class="notice">图像 QA 预览：自动分支尚未显示 OCR 分数或自动预测；人工控制预测来自既有固定记录。</p>')
    else:
        main={(r['protocol'],r['geometry']):r for r in data['summary'] if r['subset']=='all11'}
        parts.append(f'<p class="notice">本次自动行协议下，原始页 CER 为 {pct(main[("automatic_native","raw")]["cer"])}，V2 为 {pct(main[("automatic_native","v2")]["cer"])}；同样页指标的人工控制 V2 为 {pct(main[("manual_native","v2")]["cer"])}。这是自动提议流程中的条件性收益，主要涉及纸外背景的额外提议被抑制，不能解释为普遍恢复手写字形。计数完全一致仍可能裁词或混行；g03 强透视 V2 的首词裁切问题保留。g02 正面/中等倾斜原始页的 CER 超过 100%，以下保持原值。</p>')
        parts+=['<h2>全部 11 张照片</h2>',summary_table(data['summary'],'all11'),'<h3>人工引导框一致性：微平均</h3>',guide_table(records,'all11'),'<h2>五张完整倾斜页</h2>',summary_table(data['summary'],'five_tilts'),'<h3>人工引导框一致性：微平均</h3>',guide_table(records,'five_tilts')]
    if (study/'docres-readiness/README.md').is_file():parts.append('<p>DocRes 几何本轮未运行，也未下载或安装模型资产。<a href="docres-readiness/README.md">后续 DocRes 资产、CPU 可行性与具体执行交接</a>已单独保留，不能当作本轮 ML 基线结果。</p>')
    figures=[('01-paired-page-cer.png','人工控制 / 自动提议的配对页 CER 与独立计数一致性'),('02-g02-front-full-frame.png','g02 正面：完整背景与额外行提议'),('03-g03-strong-leading-word-failure.png','g03 强透视：计数相同仍存在首词裁切')]
    if any((study/'figures'/name).is_file() for name,_ in figures):
        parts.append('<h2>完整结果与失败实例</h2><p>实例仅解释已报告的完整数据，不用于挑选或删除结果。图像来源与数字见 <a href="figures/figure-data.json">图表数据</a>。</p>')
        for name,label in figures:
            if (study/'figures'/name).is_file():parts.append(image(study,'figures/'+name,label))
    for sample in samples:
        row=by_id[sample];parts.append(f'<details id="{esc(sample)}"><summary>{esc(sample)} · {esc(row["capture_condition"])}</summary>')
        parts.append(image(study,row['source_input'],'完整原始照片'))
        parts.append('<h3>固定参照全文（全部物理行）</h3><ol>'+''.join(f'<li class="text">{esc(t)}</li>' for t in row['lines'])+'</ol>')
        parts.append('<table><tr><th>页变换</th><th>人工控制页 CER / WER</th><th>自动页 CER / WER</th><th>自动检测 / 参照行</th><th>引导范围一致性 P / R / F1</th></tr>')
        for g in GEOMETRIES:
            auto=indexed[(sample,'automatic_native',g)];manual=indexed[(sample,'manual_native',g)];agreement=auto.get('guide_agreement')
            metrics=' / '.join(pct(agreement[k]) for k in ['precision','recall','f1']) if agreement else 'OCR 完成后列示'
            manual_score='页指标待重算' if contacts_only else score(manual)
            parts.append(f'<tr><th>{esc(LABELS[g])}</th><td>{manual_score}</td><td>{score(auto)}</td><td>{len(auto["crop_paths"])}/{len(row["lines"])}</td><td>{metrics}</td></tr>')
        parts.append('</table><p>联系表按检测阅读序号排版，不宣称跨页变换的序号就是同一物理行。等比例缩放仅供显示；点击各裁图可查看未缩放原文件。</p>'+image(study,sheets[sample],'自动检测序号联系表','sheet'))
        for g in GEOMETRIES:
            auto=indexed[(sample,'automatic_native',g)];manual=indexed[(sample,'manual_native',g)];base=f'evaluation/automatic/{g}/{sample}'
            parts.append(f'<details><summary>{esc(LABELS[g])}：完整提议图、正文、隔离缝与全部预测</summary><p>状态：{esc(auto["status"])}；提取模式：{esc(auto.get("extraction_mode","未完成"))}；{esc(auto.get("error",""))}</p>')
            if auto.get('isolation_failure'):parts.append(f'<p class="warn">整组隔离失败，所有自动提议统一采用行框裁图；没有删除多余提议。原因：{esc(auto["isolation_failure"])}。此分支不生成隔离缝叠图。</p>')
            parts.append('<div class="images">')
            for path,label in [(f'geometry/{g}/{sample}/restored.png','检测器实际接收的完整页'),(base+'/proposals.png','完整页自动提议叠图'),(base+'/body.png','原图一次采样正文'),(base+'/seams.png','隔离缝叠图')]:parts.append('<div>'+image(study,path,label)+'</div>')
            parts.append('</div>')
            agreement=auto.get('guide_agreement')
            if agreement:
                parts.append(f'<p>冻结后诊断：未匹配参照行 {[i+1 for i in agreement["unmatched_reference_indices"]]}；多余提议 {[i+1 for i in agreement["unmatched_prediction_indices"]]}；合并候选 {len(agreement["merge_candidates"])}；拆分候选 {len(agreement["split_candidates"])}。以上仅为人工引导范围一致性提示。</p>')
            parts.append('<h3>全部自动裁图 / 预测（检测阅读顺序，不丢弃多余行）</h3>')
            predictions=auto.get('prediction',['OCR 尚未完成']*len(auto['crop_paths']))
            for i,(path,prediction) in enumerate(zip(auto['crop_paths'],predictions)):
                parts.append(f'<p><b>检测 {i+1}</b></p>'+image(study,path,f'检测 {i+1} 原尺寸裁图')+f'<p class="text">{esc(prediction) if prediction else "（空预测）"}</p>')
            if not auto['crop_paths']:parts.append('<p class="bad">零检测：空页预测，完整参照分母保留。</p>')
            parts.append('<details><summary>全部人工控制预测 / 固定参照</summary><table><tr><th>物理行</th><th>参照</th><th>人工控制预测（原尺寸裁图可点击）</th></tr>')
            for i,(reference,prediction,path) in enumerate(zip(row['lines'],manual['prediction'],manual['crop_paths'])):
                crop=f'<a href="{link(study,path)}">{esc(prediction) if prediction else "（空预测）"}</a>' if path else esc(prediction or '（空预测）')
                parts.append(f'<tr><th>{i+1}</th><td class="text">{esc(reference)}</td><td class="text">{crop}</td></tr>')
            parts.append('</table></details></details>')
        parts.append('</details>')
    parts.append('<p>此离线报告直接读取冻结图像、预测与指标；生成器不执行检测或 OCR，不选择每图最好方法。</p></main></html>')
    target=study/('IMAGE_QA.html' if contacts_only else 'REPORT.html');target.write_text(''.join(parts),encoding='utf-8');return target


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--study',type=Path,required=True);parser.add_argument('--contacts-only',action='store_true');args=parser.parse_args();print(generate(args.study,args.contacts_only))


if __name__=='__main__':main()
