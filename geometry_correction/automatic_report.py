"""Offline manual/automatic line report; consumes frozen artifacts, never OCR."""
import argparse
import html
import json
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageFont

GEOMETRIES = ("raw", "v1", "v2")
PROTOCOLS = ("manual_native", "automatic_native")
LABELS = {"manual_native": "Manual guides", "automatic_native": "Automatic row proposals", "raw": "Raw page", "v1": "V1", "v2": "V2"}
CSS = "body{font:16px/1.6 -apple-system,sans-serif;color:#203047;background:#f4f6f9;margin:0}main{max-width:1440px;margin:auto;padding:28px}table{border-collapse:collapse;background:white;width:100%;margin:14px 0}td,th{border:1px solid #ccd5e1;padding:10px;text-align:left;vertical-align:top}th{background:#edf2f8}small{display:block;color:#596579}details{background:white;border:1px solid #ccd5e1;padding:14px;margin:14px 0}summary{cursor:pointer;font-weight:650}.notice{background:#e6effc;padding:16px}.warn{background:#fff0cf;padding:14px}.images{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.images img{width:100%;height:320px;object-fit:contain;background:#edf0f4}.crop{max-width:100%;height:auto}.sheet{width:100%;height:auto}.text{white-space:pre-wrap;overflow-wrap:anywhere;font-family:Georgia,serif}a{color:#1755a0}.bad{color:#9e2424}@media(max-width:700px){main{padding:12px}.images{grid-template-columns:1fr}table{font-size:12px}td,th{padding:6px}}"


def esc(value):return html.escape(str(value), quote=True)
def pct(value):return f"{float(value)*100:.2f}%"


def link(study, relative):
    path=(study/relative).resolve()
    if not path.is_relative_to(study):raise ValueError('Artifact path escapes study')
    return quote(path.relative_to(study).as_posix(),safe='/')


def image(study, relative, label, css='crop'):
    if relative is None or not (study/relative).is_file():return f'<p class="bad">{esc(label)}: unavailable</p>'
    url=link(study,relative)
    return f'<a href="{url}" target="_blank" rel="noopener"><img class="{css}" loading="lazy" src="{url}" alt="{esc(label)} (open at original size)"></a><small>{esc(label)}</small>'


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
    if 'cer' not in record:return 'OCR pending'
    return f'<b>{pct(record["cer"])}</b> / {pct(record["wer"])}<small>Character edits {record["char_errors"]}/{record["char_count"]}, word edits {record["word_errors"]}/{record["word_count"]}</small>'


def summary_table(summary, subset):
    parts=['<table><tr><th>Protocol / page transform</th><th>Page CER / WER</th><th>Detected / reference rows</th><th>Captures with exact row count</th><th>Sum of absolute count errors</th><th>Available crops / failed captures</th></tr>']
    for r in summary:
        if r['subset']!=subset:continue
        parts.append(f'<tr><th>{esc(LABELS[r["protocol"]])} · {esc(LABELS[r["geometry"]])}</th><td>{score(r)}</td><td>{r["detected_lines"]}/{r["reference_lines"]}</td><td>{r["exact_count_captures"]}/{r["captures"]}</td><td>{r["absolute_count_error"]}</td><td>{r["usable_crops"]} / {r["failed_captures"]}</td></tr>')
    return ''.join(parts)+'</table>'


def guide_table(records, subset):
    parts=['<table><tr><th>Automatic branch / page transform</th><th>Matched TP / extra FP / missed FN</th><th>Micro P / R / F1</th><th>Captures with whole-group box fallback</th></tr>']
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
    parts=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',f'<title>Automatic row proposals and page OCR</title><style>{CSS}</style><main><h1>Page OCR with manual and automatic row guides</h1>',
           '<p class="notice">The 11 captures of three previously seen sheets form a development set. Automatic proposals use the full saved image alone. Raw, V1 and V2 page transforms and the subsequent native sampling and row-isolation policy were fixed.</p>',
           '<p><b>Page scoring. </b> Reference and detected lines are joined separately in reading order. Each branch keeps all extra lines, missing crops and empty pages. CER can exceed 100%.<b>Page joins add spaces between lines. The V3 line-level denominator differs.</b></p>',
           '<p class="warn">Manual guides enter agreement diagnostics after the proposals are frozen. P/R/F1, IoU and merge/split flags measure guide agreement. They do not measure stroke preservation. Native sampling also changes resolution and the isolation mask. If joint isolation fails, every proposal in that group receives a rectangular crop, including false detections.</p>',
           '<p><a href="manifest.json">Frozen manifest</a> · <a href="evaluation/plan.json">Detection and crop plan</a> · <a href="evaluation/run.json">Model, source and protocol</a> · <a href="manual-control.json">Original manual controls</a>' + (' · <a href="evaluation/results.json">Full results</a>' if not contacts_only else '')+'</p>']
    if contacts_only:parts.append('<p class="notice">Pre-OCR image review. Automatic scores and predictions are pending. Manual predictions come from the fixed controls.</p>')
    else:
        main={(r['protocol'],r['geometry']):r for r in data['summary'] if r['subset']=='all11'}
        parts.append(f'<p class="notice">With automatic proposals, raw CER was {pct(main[("automatic_native","raw")]["cer"])} and V2 CER was {pct(main[("automatic_native","v2")]["cer"])}. V2 with manual guides scored {pct(main[("manual_native","v2")]["cer"])}. Suppressing background proposals accounts for much of the gain. Strong g03 still has cropped initial words. Raw g02 front and medium exceeded 100% CER and are retained.</p>')
        parts+=['<h2>All 11 captures</h2>',summary_table(data['summary'],'all11'),'<h3>Micro-averaged guide agreement</h3>',guide_table(records,'all11'),'<h2>Five complete oblique views</h2>',summary_table(data['summary'],'five_tilts'),'<h3>Micro-averaged guide agreement</h3>',guide_table(records,'five_tilts')]
    if (study/'docres-readiness/README.md').is_file():parts.append('<p>DocRes geometry was outside this run. <a href="docres-readiness/README.md">DocRes resources and CPU setup</a> describe a separate comparison.</p>')
    figures=[('01-paired-page-cer.png','Paired page CER and exact row counts for both guide types'),('02-g02-front-full-frame.png','Frontal g02 with full background and extra proposals'),('03-g03-strong-leading-word-failure.png','Strong g03 with correct row count and clipped leading words')]
    if any((study/'figures'/name).is_file() for name,_ in figures):
        parts.append('<h2>Results and failure examples</h2><p>All cases remain in the scores. See  <a href="figures/figure-data.json">figure data</a>.</p>')
        for name,label in figures:
            if (study/'figures'/name).is_file():parts.append(image(study,'figures/'+name,label))
    for sample in samples:
        row=by_id[sample];parts.append(f'<details id="{esc(sample)}"><summary>{esc(sample)} · {esc(row["capture_condition"])}</summary>')
        parts.append(image(study,row['source_input'],'Original photograph'))
        parts.append('<h3>Reference text in physical line order</h3><ol>'+''.join(f'<li class="text">{esc(t)}</li>' for t in row['lines'])+'</ol>')
        parts.append('<table><tr><th>Page transform</th><th>Manual page CER / WER</th><th>Automatic page CER / WER</th><th>Detected / reference rows</th><th>Guide agreement P / R / F1</th></tr>')
        for g in GEOMETRIES:
            auto=indexed[(sample,'automatic_native',g)];manual=indexed[(sample,'manual_native',g)];agreement=auto.get('guide_agreement')
            metrics=' / '.join(pct(agreement[k]) for k in ['precision','recall','f1']) if agreement else 'Available after OCR'
            manual_score='Page score pending' if contacts_only else score(manual)
            parts.append(f'<tr><th>{esc(LABELS[g])}</th><td>{manual_score}</td><td>{score(auto)}</td><td>{len(auto["crop_paths"])}/{len(row["lines"])}</td><td>{metrics}</td></tr>')
        parts.append('</table><p>The contact sheet follows detection order for each transform. Matching row numbers can refer to different physical lines. Click a crop for its original resolution.</p>'+image(study,sheets[sample],'All detections in reading order','sheet'))
        for g in GEOMETRIES:
            auto=indexed[(sample,'automatic_native',g)];manual=indexed[(sample,'manual_native',g)];base=f'evaluation/automatic/{g}/{sample}'
            parts.append(f'<details><summary>{esc(LABELS[g])}: full proposals, body, separation seams and predictions</summary><p>Status: {esc(auto["status"])}. Extraction mode: {esc(auto.get("extraction_mode","incomplete"))}. {esc(auto.get("error",""))}</p>')
            if auto.get('isolation_failure'):parts.append(f'<p class="warn">Joint isolation failed. All proposals, including extras, used rectangular crops. Reason: {esc(auto["isolation_failure"])}. No seam overlay is available.</p>')
            parts.append('<div class="images">')
            for path,label in [(f'geometry/{g}/{sample}/restored.png','Full detector input'),(base+'/proposals.png','Proposals on the full page'),(base+'/body.png','Native body sample'),(base+'/seams.png','Isolation seams')]:parts.append('<div>'+image(study,path,label)+'</div>')
            parts.append('</div>')
            agreement=auto.get('guide_agreement')
            if agreement:
                parts.append(f'<p>Unmatched reference rows after freezing {[i+1 for i in agreement["unmatched_reference_indices"]]}, extra proposals {[i+1 for i in agreement["unmatched_prediction_indices"]]}, possible merges {len(agreement["merge_candidates"])}, possible splits {len(agreement["split_candidates"])}. These are guide-agreement diagnostics.</p>')
            parts.append('<h3>All automatic crops and predictions in reading order</h3>')
            predictions=auto.get('prediction',['OCR pending']*len(auto['crop_paths']))
            for i,(path,prediction) in enumerate(zip(auto['crop_paths'],predictions)):
                parts.append(f'<p><b>Detection {i+1}</b></p>'+image(study,path,f'Detection {i+1} Original crop')+f'<p class="text">{esc(prediction) if prediction else "(empty prediction)"}</p>')
            if not auto['crop_paths']:parts.append('<p class="bad">Zero detections. The full reference is scored against an empty prediction.</p>')
            parts.append('<details><summary>Manual predictions and references</summary><table><tr><th>Physical row</th><th>Reference</th><th>Manual predictions (open crops at original size)</th></tr>')
            for i,(reference,prediction,path) in enumerate(zip(row['lines'],manual['prediction'],manual['crop_paths'])):
                crop=f'<a href="{link(study,path)}">{esc(prediction) if prediction else "(empty prediction)"}</a>' if path else esc(prediction or '(empty prediction)')
                parts.append(f'<tr><th>{i+1}</th><td class="text">{esc(reference)}</td><td class="text">{crop}</td></tr>')
            parts.append('</table></details></details>')
        parts.append('</details>')
    parts.append('<p>This report reads the frozen images, predictions and measurements without selecting a method per photograph.</p></main></html>')
    target=study/('IMAGE_QA.html' if contacts_only else 'REPORT.html');target.write_text(''.join(parts),encoding='utf-8');return target


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--study',type=Path,required=True);parser.add_argument('--contacts-only',action='store_true');args=parser.parse_args();print(generate(args.study,args.contacts_only))


if __name__=='__main__':main()
