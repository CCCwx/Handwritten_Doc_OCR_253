"""Offline report for the matched four-method dense-field DocRes study."""
import argparse
import html
import json
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageFont

METHODS = ('raw', 'v1', 'v2', 'docres')
LABELS = {'raw': 'Raw page', 'v1': 'V1', 'v2': 'V2', 'docres': 'DocRes'}
ISSUES = {
    'learned_field_fullframe_left_ink_loss': ('Learned field clips leading letters', 'Letters visible in the input are already missing from both DocRes page renderings before row proposals.'),
    'automatic_quad_omits_standalone_initial': ('Automatic box misses a detached initial letter', 'The full image retains the initial letter, while the proposed box starts at the next word.'),
    'learned_curvature_and_straight_quad_interaction': ('Curved lines extend outside straight guides', 'The first words remain on the page but curve outside the frozen straight guides. Some crops also include background.'),
    'learned_fold_and_severe_page_deformation': ('Fold in the learned page field', 'Both renderings show a U-shaped deformation and distortion of the first row. A triangular-mesh check confirms folding. Some crops omit initial words or include neighboring text and punch holes.'),
    'inherited_automatic_guide_truncation_and_neighbor_ink': ('Leading words clipped and neighboring rows mixed in the control', 'Control crops omit some initial words and admit adjacent handwriting. These cases remain in the scores.'),
    'inherited_automatic_guide_leading_word_loss': ('Leading text missing in the control', 'Control crops omit leading text that remains visible in DocRes. Each branch keeps its own score.'),
    'inherited_automatic_initial_word_loss': ('First word missing in the control', 'The proposed box or crop drops a visible initial word. Predictions are scored against the full reference.'),
    'inherited_cloth_false_rows_and_overwide_guides': ('False background rows and wide boxes in the control', 'The detector includes fabric as extra rows and some boxes are too wide. All detections contribute to the page score.'),
    'uniform_bbox_fallback_retains_false_rows': ('Box fallback keeps false detections', 'After joint isolation failed, every proposal used a rectangular crop. This includes background detections.'),
}
STYLE = "body{font:16px/1.6 -apple-system,sans-serif;color:#203047;background:#f4f6f9;margin:0}main{max-width:1500px;margin:auto;padding:28px}table{border-collapse:collapse;background:white;width:100%;margin:14px 0}td,th{border:1px solid #cdd6e2;padding:10px;text-align:left;vertical-align:top}th{background:#edf2f8}small{display:block;color:#596579}details{background:white;border:1px solid #cdd6e2;padding:14px;margin:14px 0}summary{cursor:pointer;font-weight:650}.notice{background:#e6effc;padding:16px}.warning{background:#fff0d1;padding:14px}.images{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.images img{width:100%;height:330px;object-fit:contain;background:#edf0f4}.crop,.sheet{max-width:100%;height:auto}.text{white-space:pre-wrap;overflow-wrap:anywhere;font-family:Georgia,serif}a{color:#1755a0}.bad{color:#9d2525}@media(max-width:700px){main{padding:12px}.images{grid-template-columns:1fr}table{font-size:12px}td,th{padding:6px}}"


def esc(value):return html.escape(str(value), quote=True)
def pct(value):return f'{float(value)*100:.2f}%'


def url(study, relative):
    path=(study/relative).resolve()
    if not path.is_relative_to(study):raise ValueError('Artifact path escapes study')
    return quote(path.relative_to(study).as_posix(),safe='/')


def image(study, relative, label, css='crop'):
    if relative is None or not (study/relative).is_file():return f'<p class="bad">{esc(label)}: unavailable</p>'
    target=url(study,relative)
    return f'<a href="{target}" target="_blank" rel="noopener"><img class="{css}" loading="lazy" src="{target}" alt="{esc(label)} (open at original size)"></a><small>{esc(label)}</small>'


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
    if 'cer' not in record:return 'OCR pending'
    return f'<b>{pct(record["cer"])}</b> / {pct(record["wer"])}<small>Character edits {record["char_errors"]}/{record["char_count"]}, word edits {record["word_errors"]}/{record["word_count"]}</small>'


def summary_table(summary, subset, records):
    parts=['<table><tr><th>Method</th><th>Page CER / WER</th><th>Detected / reference rows</th><th>Captures with exact row count</th><th>Sum of absolute count errors</th><th>Available crops / failed or empty pages</th><th>Captures using rectangular fallback</th></tr>']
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
    parts=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',f'<title>DocRes geometry: matched four-method experiment</title><style>{STYLE}</style><main><h1>DocRes geometry under a common four-method protocol</h1>',
           '<p class="notice">All three sheets and 11 captures were seen during development. In V5, raw, V1, V2 and DocRes  <b>share one dense sampling protocol</b> with cubic B-spline interpolation, white padding, native body sampling and the same row detector and isolation policy. The detector and DocRes use the image alone.</p>',
           '<p><b>Page scoring. </b> Each page is scored by joining all reference and detected lines in order. Missing, extra and failed rows remain in the calculation. CER is uncapped. Joining adds spaces compared with V3 line scoring. V4 uses a different sampler.</p>',
           '<p>The study used pinned upstream code and SHA-256-verified community-mirror weights. The official OneDrive bytes were not compared independently. CPU FP32 pre/postprocessing was checked using saved network outputs. CUDA inference parity was not tested.</p>',
           '<p class="warning">The canonical DocRes preview uses OpenCV linear interpolation and black padding. The scored branches share a cubic B-spline sampler and white padding. Finite folds remain in the dense field. A source-supported output pixel can still omit parts of the input handwriting. DocRes has a dense backward field, so homography-based corner error is unavailable.</p>']
    links=[('manifest.json','Frozen manifest'),('evaluation/plan.json','Frozen detection and crop plan'),('evaluation/run.json','Model, source and run records'),('asset-specification.json','Model specifications'),('retrieval-records.json','Retrieval and checksum record'),('parity/NOTES.md','CPU implementation checks'),('parity/adapter-parity-fake-forward.json','Synthetic forward-pass check'),('parity/first-actual-prediction-parity.json','First network-output check'),('parity/actual-common-pixel-grid-review.json','Network-output and source-pixel checks'),('parity/actual-common-crop-hashes.json','Crop hashes'),('first-smoke-timing.json','First-image runtime and memory'),('pre-ocr-verification.json','Pre-OCR freeze verification'),('verification.json','Final verification'),('REPRODUCE.txt','Reproduction commands'),('RESULTS.md','Results'),('summary.json','Independent summary JSON')]
    if not contacts_only:links.append(('evaluation/results.json','Complete predictions and scores'))
    parts.append('<p>'+' · '.join(f'<a href="{url(study,p)}">{esc(label)}</a>' for p,label in links if (study/p).is_file())+'</p>')
    if contacts_only:parts.append('<p class="notice">Pre-OCR image review. All automatic crops are shown. Predictions and scores are pending.</p>')
    else:
        summaries={(r['subset'],r['geometry']):r for r in data['summary']}
        parts.append(f'<p class="notice">On all 11 captures under the V5 protocol, DocRes page CER was {pct(summaries[("all11","docres")]["cer"])} and V2 CER was {pct(summaries[("all11","v2")]["cer"])}, while raw scored {pct(summaries[("all11","raw")]["cer"])}. On the five oblique views DocRes scored {pct(summaries[("five_tilts","docres")]["cer"])} and V2 CER was {pct(summaries[("five_tilts","v2")]["cer"])}. All per-capture improvements and regressions are included.</p>')
        parts+=['<h2>All 11 captures</h2>',summary_table(data['summary'],'all11',records),'<h2>Five complete oblique views</h2>',summary_table(data['summary'],'five_tilts',records)]
    if qa.get('cases'):
        parts.append('<h2>Image failures recorded before OCR</h2><p class="warning">These cases were recorded before OCR and remain in the frozen outputs. Approval authorized scoring with these failures present. Source support, positive Jacobians and exact row counts cannot establish ink preservation.</p><p><a href="image-qa.json">Full image review</a> · <a href="IMAGE_QA_NOTES.md">Image observations</a></p><ul>')
        for case in qa['cases']:
            targets=[s.strip() for s in case['sample_id'].split(' / ') if s.strip() in samples]
            anchors=' / '.join(f'<a href="#{esc(s)}">{esc(s)}</a>' for s in targets)
            parts.append(f'<li>{anchors or esc(case["sample_id"])} · {esc(case.get("geometry",""))} · {esc(ISSUES.get(case["issue"],(case["issue"],))[0])}</li>')
        parts.append('</ul>')
    figure_names=('01-common-protocol-cer.png','02-g01-medium-common.png','03-g02-clear-framing-loss.png','04-g03-strong-fold.png')
    figures=[study/'figures'/name for name in figure_names if (study/'figures'/name).is_file()]
    if figures:
        parts.append('<h2>Summary and examples</h2>')
        if (study/'figures/figure-data.json').is_file():parts.append('<p><a href="figures/figure-data.json">Figure data and sources</a></p>')
        captions={'01-common-protocol-cer.png':'Common V5 protocol: all captures and oblique subset', '02-g01-medium-common.png':'Moderate g01: common page rendering and native crops', '03-g02-clear-framing-loss.png':'Clear g02: learned page field clips letters', '04-g03-strong-fold.png':'Strong g03: fold and U-shaped deformation'}
        for figure in figures:parts.append(image(study,str(figure.relative_to(study)),captions.get(figure.name,figure.stem.replace('-',' '))))
    parts.append('<p>Execution status measures completion. Each contact-sheet column uses its own detection order, so the same row number can refer to different handwriting. Open the full-resolution crops to inspect clipped words, mixed lines and faint strokes.</p>')
    for sample in samples:
        row=by_id[sample];parts.append(f'<details id="{esc(sample)}"><summary>{esc(sample)} · {esc(row["capture_condition"])}</summary>')
        for case in qa.get('cases',[]):
            if sample in [s.strip() for s in case['sample_id'].split(' / ')]:
                title,description=ISSUES.get(case['issue'],(case['issue'],case['details']))
                parts.append(f'<p class="warning"><b>{esc(case.get("geometry",""))}: {esc(title)}</b><br>{esc(description)}</p><details><summary>Original observations and measurements</summary><p>{esc(case["details"])}</p></details><p>')
                for path in case.get('artifacts',[]):
                    if (study/path).is_file():parts.append(f'<a href="{url(study,path)}">{esc(Path(path).name)}</a> · ')
                parts.append('</p>')
        parts.append(image(study,row['source_input'],'Original photograph'))
        parts.append('<h3>Full reference text</h3><ol>'+''.join(f'<li class="text">{esc(t)}</li>' for t in row['lines'])+'</ol>')
        parts.append('<table><tr><th>Method</th><th>Page CER / WER</th><th>Detected / reference / available crops</th><th>Status / extraction policy</th></tr>')
        for method in METHODS:
            r=indexed[(sample,method)];parts.append(f'<tr><th>{esc(LABELS[method])}</th><td>{score(r)}</td><td>{r.get("detected_line_count",len(r["crop_paths"]))}/{r.get("reference_line_count",len(row["lines"]))}/{r.get("usable_crop_count",sum(p is not None for p in r["crop_paths"]))}</td><td>{esc(r["status"])} / {esc(r.get("extraction_mode",""))}<small>Total preparation {float(r.get("preparation_elapsed_ms",0)):.2f}  ms (includes saving, excludes OCR)</small></td></tr>')
        parts.append('</table>'+image(study,sheets[sample],'Detections for all four methods','sheet'))
        for method in METHODS:
            r=indexed[(sample,method)];base=f'evaluation/{method}/{sample}'
            parts.append(f'<details><summary>{esc(LABELS[method])}: full images, diagnostics, crops and predictions</summary>')
            if r.get('error'):parts.append(f'<p class="bad">Failure: {esc(r["error"])}</p>')
            if r.get('isolation_failure'):parts.append(f'<p class="warning">Joint isolation failed. All proposals, including extras, used box crops. Reason: {esc(r["isolation_failure"])}</p>')
            parts.append('<div class="images">')
            for path,label in [(r.get('common_image_path'),'Scored image: common B-spline with white padding'),(r.get('proposal_path'),'Automatic proposals'),(r.get('body_path',base+'/body.png'),'Native body sample'),(r.get('seams_path',base+'/seams.png'),'Isolation seams')]:parts.append('<div>'+image(study,path,label)+'</div>')
            if method=='docres':
                parts.append('<div>'+image(study,r.get('canonical_image_path'),'Canonical preview: OpenCV linear with black padding')+'</div>')
                parts.append('<div>'+image(study,r.get('mask_path',base+'/document_mask.png'),'MBD page mask')+'</div>')
            parts.append('</div>')
            model=r.get('model_diagnostics') or {}
            if model:
                names=[('source_support_fraction','Source pixel-center support',True),('jacobian_negative_fraction','Negative Jacobians',True),('jacobian_nonpositive_fraction','Nonpositive Jacobians',True),('jacobian_near_zero_fraction','Near-zero Jacobians',True),('jacobian_min','Minimum Jacobian',False),('jacobian_max','Maximum Jacobian',False)]
                parts.append('<table><tr><th>DocRes diagnostics</th><th>Value (finite folds retained)</th></tr>')
                for key,label,is_pct in names:
                    if key in model:parts.append(f'<tr><th>{esc(label)}</th><td>{pct(model[key]) if is_pct else esc(model[key])}</td></tr>')
                for key,value in model.get('stage_ms',{}).items():parts.append(f'<tr><th>{esc(key)} Stage timing</th><td>{float(value):.2f} ms</td></tr>')
                parts.append('</table><small>This table uses gradient differences. The image-review record defines the separate triangular-mesh check. Stage times exclude initialization. CPU FP32 checks cover this implementation.</small>')
                if model.get('warnings'):parts.append('<p class="warning">'+esc('. '.join(model['warnings']))+'</p>')
            parts.append('<h3>Automatic crops and predictions</h3>')
            predictions=r.get('prediction',['OCR pending']*len(r['crop_paths']))
            for i,(path,prediction) in enumerate(zip(r['crop_paths'],predictions)):
                parts.append(f'<p><b>Detection {i+1}</b></p>'+image(study,path,f'Detection {i+1} Original crop')+f'<p class="text">{esc(prediction) if prediction else "(empty prediction, full reference retained)"}</p>')
            if not r['crop_paths']:parts.append('<p class="bad">No crops. The full reference is scored against an empty page.</p>')
            parts.append('</details>')
        parts.append('</details>')
    parts.append('<p>This offline report reads the frozen results. All branches and captures remain in the comparison.</p></main></html>')
    target=study/('IMAGE_QA.html' if contacts_only else 'REPORT.html');target.write_text(''.join(parts),encoding='utf-8');return target


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--study',type=Path,required=True);parser.add_argument('--contacts-only',action='store_true');args=parser.parse_args();print(generate(args.study,args.contacts_only))


if __name__=='__main__':main()
