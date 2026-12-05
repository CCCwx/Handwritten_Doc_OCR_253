"""Generate standalone charts, Markdown, and a self-contained HTML report."""

import argparse
import base64
from collections import defaultdict
import html
import json
from pathlib import Path
import subprocess
import textwrap
import os
import shutil
import sys

_mpl_cache=Path.cwd()/'.tmp/matplotlib'
_mpl_cache.mkdir(parents=True,exist_ok=True)
os.environ.setdefault('MPLCONFIGDIR',str(_mpl_cache))

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from framework.io import read_image,write_json
from .models import recognition_metrics
from .study import METHODS,save_csv,digest_file,config_for
from dataclasses import asdict,replace


LABELS={'none':'Input','rl_fixed':'Fixed RL','wiener_fixed':'Wiener',
        'rl_tv_fixed':'Fixed RL-TV','adaptive_no_tv':'Adaptive, no TV',
        'adaptive_fixed_psf':'Adaptive, fixed PSF','adaptive_no_stop':'Adaptive, no early stop',
        'adaptive_tv':'Adaptive RL-TV','adaptive_tiled':'Tiled adaptive',
        'docres_tiled':'Tiled DocRes','oracle_rl':'Known-kernel RL'}
COLORS={'none':'#b4534b','rl_fixed':'#9ca3af','wiener_fixed':'#64748b','rl_tv_fixed':'#a78bfa',
        'adaptive_fixed_psf':'#c4a06a','adaptive_no_stop':'#609ba6',
        'adaptive_no_tv':'#93b4a5','adaptive_tv':'#168879','adaptive_tiled':'#44b3a2',
        'docres_tiled':'#3978b7','oracle_rl':'#343434'}


def style():
    plt.rcParams.update({'font.size':10,'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False,
                         'axes.titleweight':'bold','axes.unicode_minus':False,'figure.facecolor':'white',
                         'savefig.facecolor':'white','axes.labelcolor':'#334155','text.color':'#16243b',
                         'xtick.color':'#334155','ytick.color':'#334155'})


def aggregate(rows,method=None):
    if method is not None:
        rows=[r for r in rows if r['method']==method]
    return {'images':len(rows),'pages':len({r['page_id'] for r in rows}),
            'cer':sum(r['char_errors'] for r in rows)/max(sum(r['char_count'] for r in rows),1),
            'wer':sum(r['word_errors'] for r in rows)/max(sum(r['word_count'] for r in rows),1),
            'raw_cer':float(np.mean([r['raw_cer'] for r in rows])) if rows else 0,
            'psnr_db':float(np.mean([r['psnr_db'] for r in rows if r['psnr_db'] is not None])) if any(r['psnr_db'] is not None for r in rows) else None,
            'ssim':float(np.mean([r['ssim'] for r in rows if r['ssim'] is not None])) if any(r['ssim'] is not None for r in rows) else None,
            'elapsed_ms':float(np.mean([r['elapsed_ms'] for r in rows])) if rows else 0}


def save_figure(fig,folder,name):
    fig.savefig(folder/f'{name}.png',dpi=190,bbox_inches='tight')
    fig.savefig(folder/f'{name}.svg',bbox_inches='tight')
    plt.close(fig)
    return name+'.png'


def build_report(root):
    root=Path(root).resolve();target=root/'report';target.mkdir(parents=True,exist_ok=True)
    figures=target/'figures';figures.mkdir(exist_ok=True)
    style()
    samples=json.loads((root/'samples.json').read_text(encoding='utf-8'))['samples']
    sample_map={r['sample_id']:r for r in samples}
    rows=sum([json.loads((root/f'metrics_{split}.json').read_text(encoding='utf-8')) for split in ['tuning','test']],[])
    qualities=sum([json.loads((root/f'quality_{split}.json').read_text(encoding='utf-8')) for split in ['tuning','test']],[])
    estimates=sum([json.loads((root/f'estimates_{split}.json').read_text(encoding='utf-8')) for split in ['tuning','test']],[])
    selection=json.loads((root/'method_selection.json').read_text(encoding='utf-8'))
    parameters=json.loads((root/'tuning/frozen_parameters.json').read_text(encoding='utf-8'))
    adaptive=parameters['adaptive_config']
    test_real=[r for r in rows if r['split']=='test' and r['dataset']=='real']
    test_synthetic=[r for r in rows if r['split']=='test' and r['dataset']=='synthetic']
    summary=[]
    for split in ['tuning','test']:
        for dataset in ['clear','real','synthetic']:
            subset=[r for r in rows if r['split']==split and r['dataset']==dataset]
            for method in METHODS+(['oracle_rl'] if dataset=='synthetic' else []):
                summary.append({'split':split,'dataset':dataset,'method':method,**aggregate(subset,method)})
    save_csv(target/'summary.csv',summary)
    save_csv(target/'all_metrics.csv',rows)
    write_json(target/'summary.json',summary)

    # 1. Actual photographs: show the same text line and display scale within each row.
    fig,axes=plt.subplots(3,6,figsize=(15.5,3.8),layout='constrained')
    conditions=[('clear',0),('defocus',1),('defocus',3),('motion',1),('motion',2),('motion',3)]
    for pi,page_id in enumerate(sorted({r['page_id'] for r in samples})):
        records=[r for r in samples if r['page_id']==page_id and r['dataset'] in ['real','clear']]
        reference=next(r for r in records if r['kind']=='clear')
        clean=read_image(reference['input'],grayscale=True)
        low,high=np.percentile(clean,[1,98])
        for ci,(kind,severity) in enumerate(conditions):
            item=next(r for r in records if r['kind']==kind and r['nominal_severity']==severity)
            image=read_image(item['input'],grayscale=True)
            x0,y0,x1,y1=item['line_boxes'][3]
            center=(x0+x1)//2;half=170
            crop=image[y0:y1,max(x0,center-half):min(x1,center+half)]
            axes[pi,ci].imshow(crop,cmap='gray',vmin=low,vmax=high,aspect='equal')
            axes[pi,ci].axis('off')
            if pi==0:
                axes[pi,ci].set_title('Reference' if kind=='clear' else f"{'Defocus' if kind=='defocus' else 'Motion'} S{severity}")
            if ci==0:
                axes[pi,ci].text(-.08,.5,f'Page {pi+1}',transform=axes[pi,ci].transAxes,rotation=90,va='center')
    fig.suptitle('Captured handwriting at a fixed display range within each page\nS1–S3 are the intended capture conditions',fontsize=14)
    qc_image=save_figure(fig,figures,'01_capture_quality')

    # 2. Severity labels need not be monotone. Focus is a diagnostic, not ground truth.
    fig,axes=plt.subplots(1,3,figsize=(13.5,3.8),layout='constrained')
    reversals=[]
    for pi,page_id in enumerate(sorted({r['page_id'] for r in samples})):
        for kind,color,label in [('defocus','#3978b7','Defocus'),('motion','#b46b3a','Motion')]:
            group=sorted([r for r in qualities if r['dataset']=='real' and r['page_id']==page_id and r['kind']==kind],key=lambda r:r['nominal_severity'])
            values=[r['median_line_focus'] for r in group]
            axes[pi].plot([1,2,3],values,'o-',color=color,label=label,lw=2)
            if values[2]>values[1]:
                reversals.append({'page_id':page_id,'kind':kind,'s2_focus':values[1],'s3_focus':values[2]})
        axes[pi].set(title=f'Page {pi+1}',xlabel='Capture label',xticks=[1,2,3],xticklabels=['S1','S2','S3'])
        axes[pi].grid(axis='y',alpha=.2);axes[pi].legend(frameon=False)
    axes[0].set_ylabel('Median line focus score')
    fig.suptitle('Measured line sharpness by intended capture severity',fontsize=14)
    severity_image=save_figure(fig,figures,'02_nominal_severity')

    # 3. Held-out recognition metrics; no pseudo-replicate confidence intervals.
    fig,axes=plt.subplots(2,2,figsize=(14.5,8.5),layout='constrained')
    for ri,(dataset,subset,label) in enumerate([('real',test_real,'Photographs'),('synthetic',test_synthetic,'Synthetic blur')]):
        for ci,(metric,name) in enumerate([('cer','CER'),('wer','WER')]):
            values=[aggregate(subset,m)[metric]*100 for m in METHODS]
            ax=axes[ri,ci]
            ax.bar(np.arange(len(METHODS)),values,color=[COLORS[m] for m in METHODS],width=.75)
            for x,value in enumerate(values):
                ax.text(x,value+.3,f'{value:.1f}',ha='center',fontsize=8)
            ax.set_xticks(np.arange(len(METHODS)),[LABELS[m] for m in METHODS],rotation=35,ha='right')
            ax.set_ylabel(name+' (%)');ax.set_title(f'{label} · held-out page')
            ax.set_ylim(0,max(values)*1.22+1);ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
    fig.suptitle('Recognition errors with frozen TrOCR (lower is better)\nSix conditions per group on one held-out page',fontsize=14)
    recognition_image=save_figure(fig,figures,'03_heldout_ocr')

    # 4. Paired metrics on controlled, perfectly corresponding synthetic images.
    fig,axes=plt.subplots(2,2,figsize=(13,8),layout='constrained')
    display=['none','rl_fixed','wiener_fixed','adaptive_tv','adaptive_tiled','docres_tiled','oracle_rl']
    for ci,(kind,xkey,xname) in enumerate([('gaussian','sigma','Added Gaussian σ (pixels)'),('motion','length','Linear motion kernel length (pixels)')]):
        for ri,(metric,yname) in enumerate([('psnr_db','PSNR (dB)'),('ssim','SSIM')]):
            ax=axes[ri,ci]
            for method in display:
                group=[r for r in test_synthetic if r['kind']==kind and r['method']==method]
                group.sort(key=lambda r:sample_map[r['sample_id']]['psf'][xkey])
                ax.plot([sample_map[r['sample_id']]['psf'][xkey] for r in group], [r[metric] for r in group],
                        'o--' if method=='oracle_rl' else 'o-',color=COLORS[method],label=LABELS[method],lw=1.7,ms=4)
            ax.set(xlabel=xname,ylabel=yname,title='Gaussian defocus approximation' if kind=='gaussian' else 'Linear motion blur')
            ax.grid(alpha=.18)
    axes[0,0].legend(frameon=False,ncol=2,fontsize=8)
    fig.suptitle('Paired image quality on the held-out page\nKnown-kernel RL measures recovery when the blur kernel is supplied',fontsize=14)
    image_metrics_image=save_figure(fig,figures,'04_synthetic_image_metrics')

    # 5. Per-capture real CER, without silently relabeling S2 and S3.
    real_samples=[s for s in samples if s['split']=='test' and s['dataset']=='real']
    grid=np.array([[next(r['cer']*100 for r in test_real if r['sample_id']==s['sample_id'] and r['method']==m) for m in METHODS] for s in real_samples])
    fig,ax=plt.subplots(figsize=(13,5),layout='constrained')
    image=ax.imshow(grid,cmap='YlOrRd',aspect='auto',vmin=0,vmax=max(20,float(grid.max())))
    for y in range(grid.shape[0]):
        for x in range(grid.shape[1]):
            ax.text(x,y,f'{grid[y,x]:.1f}',ha='center',va='center',color='black',fontsize=10)
    ax.set_xticks(range(len(METHODS)),[LABELS[m] for m in METHODS],rotation=25,ha='right')
    ax.set_yticks(range(len(real_samples)),[f"{'Defocus' if s['kind']=='defocus' else 'Motion'} S{s['nominal_severity']}" for s in real_samples])
    ax.set_title('Character error rate (%) on each photograph of the held-out page',pad=15)
    fig.colorbar(image,ax=ax,label='CER (%)',shrink=.85)
    heatmap_image=save_figure(fig,figures,'05_real_per_capture')

    # 6. One largest DocRes improvement and one largest adaptive failure, chosen only for illustration.
    by_condition=defaultdict(dict)
    for row in test_real:
        by_condition[row['sample_id']][row['method']]=row
    gain_id=max(by_condition,key=lambda sid:by_condition[sid]['none']['cer']-by_condition[sid]['docres_tiled']['cer'])
    moderate=[sid for sid in by_condition if by_condition[sid]['none']['cer']<.5] or list(by_condition)
    moderate_id=max(moderate,key=lambda sid:by_condition[sid]['none']['cer']-by_condition[sid]['docres_tiled']['cer'])
    fail_id=max(by_condition,key=lambda sid:by_condition[sid]['adaptive_tiled']['cer']-by_condition[sid]['none']['cer'])
    gain_title='DocRes gain' if by_condition[gain_id]['none']['cer']>by_condition[gain_id]['docres_tiled']['cer'] else 'DocRes error change'
    selected_cases=[('Moderate blur',moderate_id,'docres_tiled'),(gain_title+' (severe blur)',gain_id,'docres_tiled'),
                    ('Loss after tiled restoration',fail_id,'adaptive_tiled')]
    fig,axes=plt.subplots(3,5,figsize=(15.5,4.8),layout='constrained')
    excerpts=[]
    visual_methods=['none','rl_fixed','adaptive_tv','adaptive_tiled','docres_tiled']
    for ri,(title,sid,comparison) in enumerate(selected_cases):
        sample=sample_map[sid]
        baseline=json.loads((root/'ocr'/sid/'none.json').read_text(encoding='utf-8'))
        compared=json.loads((root/'ocr'/sid/f'{comparison}.json').read_text(encoding='utf-8'))
        if ri<2:
            index=max(range(8),key=lambda k:recognition_metrics([sample['lines'][k]],[baseline['predictions'][k]])['cer']-recognition_metrics([sample['lines'][k]],[compared['predictions'][k]])['cer'])
        else:
            index=max(range(8),key=lambda k:recognition_metrics([sample['lines'][k]],[compared['predictions'][k]])['cer']-recognition_metrics([sample['lines'][k]],[baseline['predictions'][k]])['cer'])
        x0,y0,x1,y1=sample['line_boxes'][index]
        center=(x0+x1)//2;left=max(x0,center-190);right=min(x1,center+190)
        raw=read_image(root/'restored'/sid/'none.png',grayscale=True)
        lo,hi=np.percentile(raw[y0:y1,x0:x1],[1,98])
        for ci,method in enumerate(visual_methods):
            restored=read_image(root/'restored'/sid/f'{method}.png',grayscale=True)
            axes[ri,ci].imshow(restored[y0:y1,left:right],cmap='gray',vmin=lo,vmax=hi)
            axes[ri,ci].axis('off')
            cer=by_condition[sid][method]['cer']*100
            axes[ri,ci].set_title(f'{LABELS[method]}\nPage CER {cer:.1f}%',fontsize=10)
        axes[ri,0].text(-.05,.5,['Gain','Severe blur','Loss'][ri],transform=axes[ri,0].transAxes,rotation=90,va='center',ha='right')
        excerpts.append({'title':title,'sample_id':sid,'line':index+1,'reference':sample['lines'][index],
                         'baseline':baseline['predictions'][index],'comparison_method':comparison,
                         'comparison_prediction':compared['predictions'][index]})
    fig.suptitle('Restored line crops and page-level errors\nCases selected for illustration after testing',fontsize=14)
    comparison_image=save_figure(fig,figures,'06_visual_comparison')
    write_json(target/'ocr_excerpts.json',excerpts)

    # 7. PSF calibration and held-out parameter recovery.
    fig,axes=plt.subplots(1,2,figsize=(11.5,4.2),layout='constrained')
    for split,marker,color in [('tuning','o','#168879'),('test','^','#3978b7')]:
        gauss=[r for r in estimates if r['dataset']=='synthetic' and r['split']==split and r['true_psf']['kind']=='gaussian']
        axes[0].scatter([r['true_psf']['sigma'] for r in gauss],
                        [np.clip(r['gaussian']['sigma']*adaptive['sigma_scale']+adaptive['sigma_offset'],.35,4) for r in gauss],
                        marker=marker,color=color,label='Tuning pages' if split=='tuning' else 'Held-out page',s=45)
        motion=[r for r in estimates if r['dataset']=='synthetic' and r['split']==split and r['true_psf']['kind']=='motion']
        axes[1].scatter([r['true_psf']['length'] for r in motion],[r['motion']['length'] for r in motion],
                        marker=marker,color=color,label='Tuning pages' if split=='tuning' else 'Held-out page',s=45)
    axes[0].plot([.5,2.5],[.5,2.5],'--',color='#9ca3af');axes[1].plot([3,15],[3,15],'--',color='#9ca3af')
    axes[0].set(xlabel='Known added Gaussian σ',ylabel='Calibrated estimate of σ',title='Gaussian blur from edge width')
    axes[1].set(xlabel='Known motion length (pixels)',ylabel='Fitted length (pixels)',title='Spectral motion kernel estimate')
    for ax in axes:
        ax.grid(alpha=.15);ax.legend(frameon=False,fontsize=8)
    fig.suptitle('Point spread estimates against the known synthetic kernels',fontsize=14)
    estimation_image=save_figure(fig,figures,'07_psf_estimation')

    # Exact summary values drive both report formats.
    real_stats={m:aggregate(test_real,m) for m in METHODS}
    synthetic_stats={m:aggregate(test_synthetic,m) for m in METHODS+['oracle_rl']}
    selected=selection['selected_classical'];overall=selection['selected_overall']
    def pp(base,value):
        return (base-value)*100
    real_base=real_stats['none']['cer']
    synthetic_base=synthetic_stats['none']['cer']
    clear_reference=aggregate([r for r in rows if r['split']=='test' and r['dataset']=='clear'],'none')
    overview_methods=['none','rl_fixed',selected,'docres_tiled']
    overview_labels=['Input','Fixed RL','Tuning selection\n'+LABELS[selected],'Tiled DocRes']
    fig,ax=plt.subplots(figsize=(9.5,4.2),layout='constrained')
    values=[real_stats[m]['cer']*100 for m in overview_methods]
    bars=ax.bar(range(4),values,color=[COLORS[m] for m in overview_methods],width=.62)
    ax.bar_label(bars,labels=[f'{v:.2f}%' for v in values],padding=5,fontsize=13)
    ax.set_xticks(range(4),overview_labels,fontsize=11)
    ax.set_ylim(0,max(values)*1.2);ax.set_ylabel('Character error rate (%)',fontsize=12)
    ax.set_title('Deblurring and handwriting recognition\nSix photographs of one held-out page',fontsize=14,pad=15)
    ax.axhline(clear_reference['cer']*100,color='#64748b',ls='--',lw=1,
               label=f"Clear reference CER {clear_reference['cer']*100:.2f}%")
    ax.legend(loc='upper right',frameon=False,fontsize=10)
    ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
    overview_image=save_figure(fig,figures,'08_key_result')
    registrations=sum([list(json.loads((root/f'registration_{s}.json').read_text(encoding='utf-8')).values()) for s in ['tuning','test']],[])
    valid_registration=sum(r['valid'] for r in registrations)
    psf_test=[r for r in estimates if r['dataset']=='synthetic' and r['split']=='test']
    type_correct=sum((r['motion']['spectral_score']>=adaptive['motion_threshold'])==(r['true_psf']['kind']=='motion') for r in psf_test)
    gauss_test=[r for r in psf_test if r['true_psf']['kind']=='gaussian']
    sigma_mae=float(np.mean([abs(np.clip(r['gaussian']['sigma']*adaptive['sigma_scale']+adaptive['sigma_offset'],.35,4)-r['true_psf']['sigma']) for r in gauss_test]))
    motion_test=[r for r in psf_test if r['true_psf']['kind']=='motion']
    length_mae=float(np.mean([abs(r['motion']['length']-r['true_psf']['length']) for r in motion_test]))
    angle_mae=float(np.mean([min(abs(r['motion']['angle']-r['true_psf']['angle']),180-abs(r['motion']['angle']-r['true_psf']['angle'])) for r in motion_test]))
    findings={'heldout_real':real_stats,'heldout_synthetic':synthetic_stats,'heldout_clear_reference':clear_reference,
              'selected_classical_on_tuning':selected,'selected_overall_on_tuning':overall,
              'nominal_severity_focus_reversals':reversals,'psf_test_type_correct':type_correct,
              'psf_test_count':len(psf_test),'gaussian_sigma_mae_px':sigma_mae,
              'motion_length_mae_px':length_mae,'motion_angle_mae_degrees':angle_mae,
              'real_registration_valid':valid_registration,'real_registration_total':len(registrations),
              'ocr_excerpts':excerpts}
    write_json(target/'findings.json',findings)
    md=[]
    md.append("# Deblurring handwritten pages under real and synthetic blur\n")
    md.append("## Study design\n")
    md.append("One writer contributed 21 photographs of three ink pages (three clear and eighteen blurred). The manifest uses device label phone1. The device model was unverified during this pilot. The first two pages were used for tuning and the third for testing. Eighteen additional synthetic inputs have known kernels.\n")
    md.append(f"CER on real held-out photographs was **{real_base*100:.2f}%** for the input, **{real_stats[selected]['cer']*100:.2f}%** for the tuning-selected classical method (**{LABELS[selected]}**) and **{real_stats['docres_tiled']['cer']*100:.2f}%** for tiled DocRes.\n")
    md.append(f'![Held-out CER](figures/{overview_image})\n')
    md.append(f"The tuning-selected classical method reduced CER by {pp(real_base,real_stats[selected]['cer']):.2f} percentage points and DocRes by {pp(real_base,real_stats['docres_tiled']['cer']):.2f} points on this page.\n")
    md.append(f"The clear reference on the same test page had {clear_reference['cer']*100:.2f}% CER.\n")
    md.append("## Capture quality\n")
    md.append(f'![Capture examples](figures/{qc_image})\n')
    md.append("The manifest identifies each original clear.jpg. All methods use the same grayscale preparation, 90° counterclockwise rotation, scaling, light deskew and text-region crop. The input baseline uses this common preparation.\n")
    md.append(f'![Capture labels and measured sharpness](figures/{severity_image})\n')
    if reversals:
        descriptions=[f"{r['page_id']} ({r['kind']})" for r in reversals]
        md.append("S3 had a higher median focus score than S2 for " + ", ".join(descriptions) + ". The score is median line Var(Laplacian)/Var(intensity) and depends on stroke texture and noise.\n")
    else:
        md.append("The page medians showed no S3-over-S2 sharpness reversals. Local sharpness may still vary.\n")
    md.append("A real camera movement can change blur direction across a single page. S1/S2/S3 describe the intended capture. Response curves use the known synthetic blur levels.\n")
    md.append("## Selection and restoration\n")
    md.append(f"Fixed RL used Gaussian σ={parameters['fixed_sigma']:.2f} and {parameters['fixed_iterations']} iterations. Wiener balance was {parameters['wiener_balance']:.4f}. The adaptive estimator used spectral motion threshold {adaptive['motion_threshold']:.3f} and calibrated σ=clip({adaptive['sigma_scale']:.4f} × estimate {adaptive['sigma_offset']:+.4f}, 0.35, 4). TV weight was {adaptive['tv_weight']:.4f} and the iteration limit was {adaptive['iterations']}. Gaussian blur used a tuning lookup table and residual stopping.\n")
    md.append("PSNR on a central text tile in each of 12 synthetic tuning conditions determined the parameters. CER on real tuning photographs selected deployment candidates before the held-out evaluation. The fixed-PSF, no-TV and no-early-stop ablations isolate one component each. The no-stop solver still returns the iterate with minimum residual. Classical tiles were 384 pixels wide with 64 pixels of overlap.\n")
    md.append("Both Gaussian lookup bins selected 35 iterations. Residual stopping could vary the number of iterations per image, but this study identified no benefit from severity-dependent iteration limits.\n")
    md.append("DocRes used the upstream Restormer and official Sobel prompt with 512-pixel tiles, 64-pixel overlap and FP16 GPU inference. Tiling changes the context for attention. The community weight mirror is identified by revision and SHA-256. Independent equivalence to the original OneDrive file was unverified.\n")
    md.append("On a single tile, upstream FP16 NumPy writeback differed from local FP32 writeback by at most one 8-bit gray level. Matching the writeback precision gave identical pixels, including padding, prompts and channel conversions. See verification/docres_upstream_equivalence.json.\n")
    md.append("## Recognition with frozen TrOCR\n")
    md.append("Transcripts follow the actual handwriting, including stroke, differences, become and singular photograph. CER and WER sum per-line edits over reference characters or words after lowercasing, stripping punctuation and normalizing whitespace. The CSV also records raw scores.\n")
    md.append("The microsoft/trocr-base-handwritten checkpoint used FP32 greedy decoding with one beam and up to 96 new tokens. Each method used the same eight fixed line boxes per input. Some boxes used a known-line-count fallback, so the scores measure recognition conditional on the supplied crops.\n")
    md.append(f'![Held-out recognition errors](figures/{recognition_image})\n')
    md.append("| Method | Real CER | Real WER | Synthetic CER | Synthetic PSNR | Synthetic SSIM |\n|---|---:|---:|---:|---:|---:|\n")
    for method in METHODS+['oracle_rl']:
        r=real_stats.get(method);s=synthetic_stats[method]
        md.append(f"| {LABELS[method]} | {r['cer']*100:.2f}% | {r['wer']*100:.2f}% | {s['cer']*100:.2f}% | {s['psnr_db']:.2f} dB | {s['ssim']:.4f} |" if r else f"| {LABELS[method]} (synthetic control) | — | — | {s['cer']*100:.2f}% | {s['psnr_db']:.2f} dB | {s['ssim']:.4f} |")
    md.append("The six conditions share one independent test page in each group. PSNR and SSIM in this table compare aligned synthetic images.\n")
    md.append(f"Tiled DocRes had the lowest real CER ({real_stats['docres_tiled']['cer']*100:.2f}%). Global restoration without TV produced {real_stats['adaptive_no_tv']['cer']*100:.2f}% compared with {real_stats['adaptive_tv']['cer']*100:.2f}% with TV. The method selected before testing remained the tiled classical method.\n")
    md.append("Disabling early stopping gave the same scores as the full global method. Adaptive RL-TV had higher synthetic PSNR than DocRes and similar CER. The real camera and synthetic uniform kernels gave different rankings.\n")
    md.append(f'![CER by photograph](figures/{heatmap_image})\n')
    md.append("## Image quality and point spread estimates\n")
    md.append(f'![Synthetic image quality](figures/{image_metrics_image})\n')
    md.append("Image metrics use reread 8-bit grayscale PNGs with data_range=1. Known uniform kernels and Gaussian noise (σ=0.001) were added to photographed clear references that retain their texture and lighting. Known-kernel RL is a solver control. Motion length varied jointly with angles 0°, 40° and 80°.\n")
    md.append("Tuning and test pages shared six kernel conditions. Timings include first-use costs and compare CPU classical methods with GPU inference, so they describe the measured implementation and hardware.\n")
    md.append(f'![PSF estimation](figures/{estimation_image})\n')
    md.append(f"The type classifier identified {type_correct}/{len(psf_test)} held-out synthetic kernels. Gaussian σ MAE was {sigma_mae:.3f} pixels. Motion length and angle MAE were {length_mae:.2f} pixels and {angle_mae:.2f}° across three motion conditions.\n")
    md.append(f"SIFT and RANSAC homography checks passed for {valid_registration}/{len(registrations)} real inputs. All methods shared each input transform for metric computation. Real images still differ in lighting and local geometry, so real-image pixel metrics in the CSV are exploratory.\n")
    md.append("## Crop examples and recognition errors\n")
    md.append(f'![Restored line crops](figures/{comparison_image})\n')
    for case in excerpts:
        md.append(f"**{case['title']}, {case['sample_id']}, line {case['line']}**\n\n- Reference: `{case['reference']}`\n- Input: `{case['baseline']}`\n- {LABELS[case['comparison_method']]}: `{case['comparison_prediction']}`\n")
    md.append("Each set shows the same image coordinates and display intensity range across methods. Kernel mismatch, spatially varying motion, loss of thin strokes during TV, ringing and learned texture changes may affect recognition.\n")
    md.append("## Scope\n")
    md.append("The module includes RL, Wiener and RL-TV, Gaussian and motion estimators, residual stopping, iteration tables, tiled restoration, DocRes and fixed TrOCR. The framework calls DeblurModule.run(image) or DocResModel.run(image).\n")
    md.append("A single writer and held-out page limit generalization. Real blur kernels were unknown. See the separate framework results for module-order comparisons.\n")
    md.append("This pilot reports no external benchmark scores. The HCCD data requests returned HTTP 403 and IAM was not evaluated.\n")
    md.append("## Reproduction and sources\n")
    md.append("See deblurring/STUDY.md for commands. The report directory contains all_metrics.csv, summary.csv, summary.json and findings.json, plus figures in PNG and SVG formats. Per-line predictions, parameter searches, registration and provenance are in its parent directory.\n")
    md.append("- DocRes implementation: https://github.com/ZZZHANG-jx/DocRes\n- Weight mirror: https://huggingface.co/DaVinciCode/doctra-docres-main\n- OCR checkpoint: https://huggingface.co/microsoft/trocr-base-handwritten\n- Classical solvers: https://scikit-image.org/docs/stable/api/skimage.restoration.html\n")
    markdown='\n'.join(md)+'\n'
    (target/'REPORT.md').write_text(markdown,encoding='utf-8')
    # Small renderer for this controlled report; no runtime/CDN dependencies.
    fragments=[];table=False;code=False
    for line in markdown.splitlines():
        if line.startswith('|'):
            if not table:
                fragments.append('<div class="table-wrap"><table>');table=True
            cells=line.strip('|').split('|')
            if all(set(cell.strip())<=set('-: ') for cell in cells):
                continue
            tag='th' if '<tr>' not in ''.join(fragments[-2:]) and fragments[-1].endswith('<table>') else 'td'
            fragments.append('<tr>'+''.join(f'<{tag}>{html.escape(cell.strip())}</{tag}>' for cell in cells)+'</tr>')
            continue
        if table:
            fragments.append('</table></div>');table=False
        if line.startswith('!['):
            alt=line[2:line.index(']')];relative=line[line.index('(')+1:line.rindex(')')]
            encoded=base64.b64encode((target/relative).read_bytes()).decode()
            fragments.append(f'<figure><img alt="{html.escape(alt)}" src="data:image/png;base64,{encoded}"></figure>')
        elif line.startswith('#'):
            n=len(line)-len(line.lstrip('#'));fragments.append(f'<h{n}>{html.escape(line[n:].strip())}</h{n}>')
        elif line.strip():
            text=html.escape(line)
            import re
            text=re.sub(r'\*\*(.*?)\*\*',r'<strong>\1</strong>',text)
            text=re.sub(r'`([^`]+)`',r'<code>\1</code>',text)
            fragments.append('<p>'+text+'</p>')
    if table:
        fragments.append('</table></div>')
    css='''body{font:16px/1.85 system-ui,sans-serif;color:#24344c;background:#edf1f5;margin:0}main{max-width:1200px;margin:36px auto;padding:44px 52px;background:white;border-radius:12px}h1{font-size:30px;line-height:1.4;color:#16354e}h2{margin-top:38px;font-size:23px;border-bottom:2px solid #dce8ec;padding-bottom:9px;color:#176f70}p{margin:14px 0}strong{color:#123c55}code{background:#f0f4f7;padding:2px 5px;border-radius:4px;font-size:14px;overflow-wrap:anywhere}figure{margin:26px -12px}img{width:100%;height:auto}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:10px;border-bottom:1px solid #dce3e9;text-align:right;white-space:nowrap}td:first-child,th:first-child{text-align:left}tr:first-child{background:#eaf3f3;font-weight:600}.table-wrap{overflow:auto}footer{color:#64748b;font-size:13px;margin-top:40px}@media print{body{background:white}main{margin:0;padding:0;max-width:none}figure{break-inside:avoid}h2{break-after:avoid}}'''
    document='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Deblurring pilot report</title><style>'+css+'</style><main>'+''.join(fragments)+'<footer>Images are embedded for offline review. All inference ran locally.</footer></main></html>'
    (target/'REPORT.html').write_text(document,encoding='utf-8')
    from framework.provenance import source_revision
    provenance={'prepared':digest_file(root/'prepared/records.json'),'samples':digest_file(root/'samples.json'),
                'parameters':digest_file(root/'tuning/frozen_parameters.json'),'selection':selection,
                'upstream_docres_commit':source_revision('external/DocRes'),
                'model_sources':json.loads(Path('weights/model_sources.json').read_text(encoding='utf-8')),
                'source_hashes':{str(path):digest_file(path) for path in Path('deblurring').glob('*.py')}}
    provenance['capture_collection_sha256']=digest_file('data/deblur_capture_pilot/collection.json')
    provenance['annotations_sha256']=digest_file('deblurring/annotations/pilot.json')
    write_json(target/'provenance.json',provenance)
    # Keep compact aggregate results in the module directory for repository review.
    # Raw handwriting previews and the complete image-containing report stay in the study output directory.
    module_root=Path(__file__).parent
    compact=module_root/'results';compact.mkdir(exist_ok=True)
    for name in [severity_image,recognition_image,image_metrics_image,estimation_image,overview_image]:
        for suffix in ['.png','.svg']:
            source=figures/Path(name).with_suffix(suffix)
            shutil.copyfile(source,compact/source.name)
    shutil.copyfile(target/'summary.csv',compact/'pilot_summary.csv')
    config_folder=module_root/'configs'
    for name in ['tv','no_tv']:
        source=root/f'tuning/iteration_table_{name}.json'
        if source.exists():
            shutil.copyfile(source,config_folder/f'pilot_iteration_{name}.json')
    def portable(config):
        if config.iteration_table:
            filename='pilot_iteration_no_tv.json' if 'no_tv' in config.iteration_table else 'pilot_iteration_tv.json'
            config=replace(config,iteration_table='deblurring/configs/'+filename)
        return config
    write_json(config_folder/'pilot_adaptive.json',asdict(portable(config_for('adaptive_tv',parameters))))
    write_json(config_folder/'pilot_selected.json',asdict(portable(config_for(selected,parameters))))
    write_json(config_folder/'pilot_calibration_provenance.json',
               {'parameters_sha256':digest_file(root/'tuning/frozen_parameters.json'),
                'selection':selection,'tuning_pages':parameters['tuning_page_ids'],
                'scope':'Same prepared resolution/author pilot only; not universal camera calibration'})
    compact_md=['# Deblurring pilot results','',
                'One writer contributed three ink pages and 21 photographs. Two pages were used for tuning and the third was held out. The study also included 18 synthetic variants. The capture device model was unverified during the pilot.',
                '',f"The tuning pages selected **{LABELS[selected]}** among the classical methods and **{LABELS[overall]}** overall.",'',
                '| Method | Held-out real CER | Held-out real WER | Held-out synthetic CER | Held-out synthetic PSNR |',
                '|---|---:|---:|---:|---:|']
    for method in METHODS:
        r,s=real_stats[method],synthetic_stats[method]
        compact_md.append(f"| {LABELS[method]} | {r['cer']*100:.2f}% | {r['wer']*100:.2f}% | {s['cer']*100:.2f}% | {s['psnr_db']:.2f} dB |")
    compact_md += ['',f'![Held-out CER](results/{overview_image})','',f'![Recognition errors by method](results/{recognition_image})','',
                   f'![Synthetic image quality](results/{image_metrics_image})','',
                   f'![Capture labels and focus scores](results/{severity_image})','',
                   'S1/S2/S3 describe the intended severity at capture time. Normalized CER and WER combine per-line edit counts across the common frozen line crops. Six conditions share one independent test page.',
                   '', 'Both Gaussian iteration bins selected 35 iterations. PSNR and SSIM in the figures use paired synthetic images. The real registration was exploratory. Tiled DocRes used 512-pixel tiles and 64-pixel overlap. The pinned mirror is identified by SHA-256.',
                   '', f'![Synthetic PSF estimates](results/{estimation_image})',
                   '', 'See [reproduction commands](STUDY.md), the [module interface](README.md) and the [complete numerical summary](results/pilot_summary.csv).',
                   '', 'The pilot did not evaluate pencil handwriting, other writers or external benchmarks.']
    compact_text='\n'.join(compact_md)+'\n'
    (module_root/'RESULTS.md').write_text(compact_text,encoding='utf-8')
    freeze=subprocess.run([sys.executable,'-m','pip','freeze'],capture_output=True,text=True,check=True)
    dependencies='\n'.join(line for line in freeze.stdout.splitlines() if not line.startswith('-e ') and 'file:///' not in line)
    (compact/'environment-py313-cu128.txt').write_text('# Observed Windows Python 3.13 CUDA 12.8 research environment; install instructions in STUDY.md\n'+dependencies+'\n',encoding='utf-8')
    return target/'REPORT.html'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',default='outputs/deblur-study')
    print(build_report(parser.parse_args().root))
