"""Generate standalone charts, Chinese Markdown, and a self-contained HTML report."""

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
from matplotlib import font_manager
import numpy as np

from framework.io import read_image,write_json
from .models import recognition_metrics
from .study import METHODS,save_csv,digest_file,config_for
from dataclasses import asdict,replace


LABELS={'none':'不去模糊','rl_fixed':'固定 RL','wiener_fixed':'Wiener',
        'rl_tv_fixed':'固定 RL-TV','adaptive_no_tv':'自适应 / 无 TV',
        'adaptive_fixed_psf':'自适应 / 固定核','adaptive_no_stop':'自适应 / 无停止',
        'adaptive_tv':'自适应 RL-TV','adaptive_tiled':'分块自适应',
        'docres_tiled':'DocRes 分块','oracle_rl':'已知核 RL'}
COLORS={'none':'#b4534b','rl_fixed':'#9ca3af','wiener_fixed':'#64748b','rl_tv_fixed':'#a78bfa',
        'adaptive_fixed_psf':'#c4a06a','adaptive_no_stop':'#609ba6',
        'adaptive_no_tv':'#93b4a5','adaptive_tv':'#168879','adaptive_tiled':'#44b3a2',
        'docres_tiled':'#3978b7','oracle_rl':'#343434'}


def style():
    font=Path('C:/Windows/Fonts/msyh.ttc')
    if font.is_file():
        font_manager.fontManager.addfont(str(font))
        plt.rcParams['font.family']=font_manager.FontProperties(fname=str(font)).get_name()
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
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
                axes[pi,ci].set_title('清晰参考' if kind=='clear' else f"{'失焦' if kind=='defocus' else '抖动'} S{severity}")
            if ci==0:
                axes[pi,ci].text(-.08,.5,f'第 {pi+1} 页',transform=axes[pi,ci].transAxes,rotation=90,va='center')
    fig.suptitle('真实照片检查：各页同一文本行的局部\n每行统一显示范围；S1/S2/S3 为拍摄意图标签',fontsize=14)
    qc_image=save_figure(fig,figures,'01_capture_quality')

    # 2. Severity labels need not be monotone. Focus is a diagnostic, not ground truth.
    fig,axes=plt.subplots(1,3,figsize=(13.5,3.8),layout='constrained')
    reversals=[]
    for pi,page_id in enumerate(sorted({r['page_id'] for r in samples})):
        for kind,color,label in [('defocus','#3978b7','失焦'),('motion','#b46b3a','抖动')]:
            group=sorted([r for r in qualities if r['dataset']=='real' and r['page_id']==page_id and r['kind']==kind],key=lambda r:r['nominal_severity'])
            values=[r['median_line_focus'] for r in group]
            axes[pi].plot([1,2,3],values,'o-',color=color,label=label,lw=2)
            if values[2]>values[1]:
                reversals.append({'page_id':page_id,'kind':kind,'s2_focus':values[1],'s3_focus':values[2]})
        axes[pi].set(title=f'第 {pi+1} 页',xlabel='拍摄标签',xticks=[1,2,3],xticklabels=['S1','S2','S3'])
        axes[pi].grid(axis='y',alpha=.2);axes[pi].legend(frameon=False)
    axes[0].set_ylabel('文本行清晰度代理分数（越高通常越锐利）')
    fig.suptitle('标签与实际图像分开记录：不强制 S3 比 S2 更模糊',fontsize=14)
    severity_image=save_figure(fig,figures,'02_nominal_severity')

    # 3. Held-out recognition metrics; no pseudo-replicate confidence intervals.
    fig,axes=plt.subplots(2,2,figsize=(14.5,8.5),layout='constrained')
    for ri,(dataset,subset,label) in enumerate([('real',test_real,'真实拍摄'),('synthetic',test_synthetic,'可控合成')]):
        for ci,(metric,name) in enumerate([('cer','CER'),('wer','WER')]):
            values=[aggregate(subset,m)[metric]*100 for m in METHODS]
            ax=axes[ri,ci]
            ax.bar(np.arange(len(METHODS)),values,color=[COLORS[m] for m in METHODS],width=.75)
            for x,value in enumerate(values):
                ax.text(x,value+.3,f'{value:.1f}',ha='center',fontsize=8)
            ax.set_xticks(np.arange(len(METHODS)),[LABELS[m] for m in METHODS],rotation=35,ha='right')
            ax.set_ylabel(name+' (%)');ax.set_title(f'{label} · 第三页留出测试')
            ax.set_ylim(0,max(values)*1.22+1);ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
    fig.suptitle('固定 TrOCR 的内容识别错误率：越低越好\n每组 1 个留出页面、6 个条件；无跨作者泛化或统计显著性结论',fontsize=14)
    recognition_image=save_figure(fig,figures,'03_heldout_ocr')

    # 4. Paired metrics on controlled, perfectly corresponding synthetic images.
    fig,axes=plt.subplots(2,2,figsize=(13,8),layout='constrained')
    display=['none','rl_fixed','wiener_fixed','adaptive_tv','adaptive_tiled','docres_tiled','oracle_rl']
    for ci,(kind,xkey,xname) in enumerate([('gaussian','sigma','额外 Gaussian σ（处理图像像素）'),('motion','length','线性运动核长度（像素）')]):
        for ri,(metric,yname) in enumerate([('psnr_db','PSNR (dB)'),('ssim','SSIM')]):
            ax=axes[ri,ci]
            for method in display:
                group=[r for r in test_synthetic if r['kind']==kind and r['method']==method]
                group.sort(key=lambda r:sample_map[r['sample_id']]['psf'][xkey])
                ax.plot([sample_map[r['sample_id']]['psf'][xkey] for r in group], [r[metric] for r in group],
                        'o--' if method=='oracle_rl' else 'o-',color=COLORS[method],label=LABELS[method],lw=1.7,ms=4)
            ax.set(xlabel=xname,ylabel=yname,title='Gaussian 失焦近似' if kind=='gaussian' else '线性运动模糊')
            ax.grid(alpha=.18)
    axes[0,0].legend(frameon=False,ncol=2,fontsize=8)
    fig.suptitle('已知退化参数、严格配对的图像指标（第三页）\n已知核 RL 为控制对照，不是未知核方法，也不是理论性能上界',fontsize=14)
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
    ax.set_yticks(range(len(real_samples)),[f"{'失焦' if s['kind']=='defocus' else '抖动'} S{s['nominal_severity']}" for s in real_samples])
    ax.set_title('第三页真实照片：逐图 CER (%)，越低越好',pad=15)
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
    gain_title='DocRes 改善示例' if by_condition[gain_id]['none']['cer']>by_condition[gain_id]['docres_tiled']['cer'] else 'DocRes 误差变化示例'
    selected_cases=[('中等退化改善示例',moderate_id,'docres_tiled'),(gain_title+'（重度限制）',gain_id,'docres_tiled'),
                    ('分块方法损伤示例',fail_id,'adaptive_tiled')]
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
            axes[ri,ci].set_title(f'{LABELS[method]}\n整页 CER {cer:.1f}%',fontsize=10)
        axes[ri,0].text(-.05,.5,['改善案例','重度限制','损伤案例'][ri],transform=axes[ri,0].transAxes,rotation=90,va='center',ha='right')
        excerpts.append({'title':title,'sample_id':sid,'line':index+1,'reference':sample['lines'][index],
                         'baseline':baseline['predictions'][index],'comparison_method':comparison,
                         'comparison_prediction':compared['predictions'][index]})
    fig.suptitle('局部效果与识别结果一起看：锐化观感不等于 OCR 改善\n展示样例按测试结果选取用于解释；参数选择未使用测试集',fontsize=14)
    comparison_image=save_figure(fig,figures,'06_visual_comparison')
    write_json(target/'ocr_excerpts.json',excerpts)

    # 7. PSF calibration and held-out parameter recovery.
    fig,axes=plt.subplots(1,2,figsize=(11.5,4.2),layout='constrained')
    for split,marker,color in [('tuning','o','#168879'),('test','^','#3978b7')]:
        gauss=[r for r in estimates if r['dataset']=='synthetic' and r['split']==split and r['true_psf']['kind']=='gaussian']
        axes[0].scatter([r['true_psf']['sigma'] for r in gauss],
                        [np.clip(r['gaussian']['sigma']*adaptive['sigma_scale']+adaptive['sigma_offset'],.35,4) for r in gauss],
                        marker=marker,color=color,label='参数选择页' if split=='tuning' else '留出测试页',s=45)
        motion=[r for r in estimates if r['dataset']=='synthetic' and r['split']==split and r['true_psf']['kind']=='motion']
        axes[1].scatter([r['true_psf']['length'] for r in motion],[r['motion']['length'] for r in motion],
                        marker=marker,color=color,label='参数选择页' if split=='tuning' else '留出测试页',s=45)
    axes[0].plot([.5,2.5],[.5,2.5],'--',color='#9ca3af');axes[1].plot([3,15],[3,15],'--',color='#9ca3af')
    axes[0].set(xlabel='已知额外 Gaussian σ',ylabel='校准后的估计 σ',title='边缘宽度估计与经验校准')
    axes[1].set(xlabel='已知线性运动长度',ylabel='频谱零点拟合长度',title='粗网格运动核估计')
    for ax in axes:
        ax.grid(alpha=.15);ax.legend(frameon=False,fontsize=8)
    fig.suptitle('估计参数有独立真值：这些真值只存在于合成实验',fontsize=14)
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
    overview_labels=['不去模糊','固定 RL','调参页选定的\n'+LABELS[selected],'DocRes 分块']
    fig,ax=plt.subplots(figsize=(9.5,4.2),layout='constrained')
    values=[real_stats[m]['cer']*100 for m in overview_methods]
    bars=ax.bar(range(4),values,color=[COLORS[m] for m in overview_methods],width=.62)
    ax.bar_label(bars,labels=[f'{v:.2f}%' for v in values],padding=5,fontsize=13)
    ax.set_xticks(range(4),overview_labels,fontsize=11)
    ax.set_ylim(0,max(values)*1.2);ax.set_ylabel('字符错误率 CER (%)',fontsize=12)
    ax.set_title('真实手写照片去模糊：固定 TrOCR 留出结果\n第三页 6 张照片；仅 1 个独立测试页面',fontsize=14,pad=15)
    ax.axhline(clear_reference['cer']*100,color='#64748b',ls='--',lw=1,
               label=f"清晰参考 CER {clear_reference['cer']*100:.2f}%")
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
    md.append('# 去模糊模块：真实手写试采与可控合成实验\n')
    md.append('## 结论与适用范围\n')
    md.append(f"本批照片合格，可以用于独立去模糊试验。共 3 个不同手写页面、21 张原始照片（3 清晰 + 18 模糊），按采集清单归为同一作者 writer1 和一个设备标签 phone1；实际设备型号尚未提供，不能仅凭标签断言具体手机型号。用户已确认第 2 页也是墨水笔，本批不作为铅笔对照。前两页用于选择参数，第三页留出测试。另从清晰参考生成 18 个已知退化样本。**这是小规模先导实验，不是 Proposal 的全量数据集或跨作者泛化结论。**\n")
    md.append(f"第三页真实拍摄的无去模糊基线 CER 为 **{real_base*100:.2f}%**；训练页选出的传统方法是 **{LABELS[selected]}**，留出 CER 为 **{real_stats[selected]['cer']*100:.2f}%**；DocRes 留出 CER 为 **{real_stats['docres_tiled']['cer']*100:.2f}%**。下面完整展示所有方法，包括没有改善的结果。\n")
    md.append(f'![主要留出结果](figures/{overview_image})\n')
    md.append(f"相对基线，调参页选定传统方法降低 CER {pp(real_base,real_stats[selected]['cer']):.2f} 个百分点，DocRes 降低 {pp(real_base,real_stats['docres_tiled']['cer']):.2f} 个百分点。这些是本页的描述性差值，不是统计显著性声明。\n")
    md.append(f"同一测试页的清晰参考图 CER 为 {clear_reference['cer']*100:.2f}%，说明识别器在清晰输入上仍有误差，也说明模糊后的损失没有被完全消除。它是实际清晰参照，不是理论性能上界。\n")
    md.append('## 1. 照片检查与 S2/S3 问题\n')
    md.append(f'![真实样本检查](figures/{qc_image})\n')
    md.append('所有原图均保留。清晰参考实际名为 `clear.jpg`，清单已适配。照片横置，实验统一逆时针旋转 90°、转换灰度、统一图像尺度，并进行相同的轻微去斜和文本区域裁剪；这些公共操作对所有方法一致。“不去模糊”指经过这些共同输入准备后不做恢复，不是把方向错误的原图直接送入 OCR。\n')
    md.append(f'![标签与清晰度](figures/{severity_image})\n')
    if reversals:
        descriptions=[f"第 {r['page_id'][-2:]} 页{'抖动' if r['kind']=='motion' else '失焦'}" for r in reversals]
        md.append('清晰度代理分数中，'+ '、'.join(descriptions)+'出现 S3 高于 S2 的情况。这不需要重拍，也不应偷偷交换文件名。分数是各文本行 `Var(Laplacian)/Var(intensity)` 的中位数，会受笔画、噪声和运动方向影响；它不是已知物理模糊强度。\n')
    else:
        md.append('这组代理分数未显示整页中位数的 S3>S2，并不否定某些局部更清晰。手动拍摄标签不保证顺序，分数也不能作为物理真值。\n')
    md.append('部分真实抖动在页面不同位置有不同模糊、方向或重影。因此不强制真实 S1/S2/S3 单调，也不用它们拟合物理 σ/长度曲线；强度响应曲线只用合成数据的已知参数。\n')
    md.append('## 2. 方法与参数如何确定\n')
    md.append(f"固定 RL：Gaussian σ={parameters['fixed_sigma']:.2f}、{parameters['fixed_iterations']} 次；Wiener balance={parameters['wiener_balance']:.4f}。自适应方法先估边缘宽度，再按频谱线核零点相关分数判断运动；阈值 {adaptive['motion_threshold']:.3f}，Gaussian 校准为 `σ=clip({adaptive['sigma_scale']:.4f}×原估计{adaptive['sigma_offset']:+.4f}, 0.35, 4)`。TV 权重 {adaptive['tv_weight']:.4f}，迭代上限 {adaptive['iterations']}，Gaussian 情况使用 tuning 查表并结合残差停止。\n")
    md.append('先在前两页的 12 个合成条件上，以每条件一个中央文字块的 PSNR 选择参数；再用两页真实拍摄的 CER 比较部署候选，写入 `method_selection.json`，之后才评测第三页。固定核消融只替换估核结果，无 TV 消融保留相同的估核与迭代查表，无停止消融计算全部迭代但仍保留最佳残差结果选择；三者分别检查估核、TV 和提前停止。分块版本使用 384 像素块、64 像素重叠。所有结果都展示，不能用第三页结果再改参数。\n')
    md.append('本批 Gaussian 查表的两个分箱最终都选中 35 次，因此它没有证明按强度改变迭代上限有收益；只有残差停止仍可能逐图改变实际次数。无停止消融在本批同样使用 35 次上限，保持这一控制条件一致。\n')
    md.append('DocRes 使用上游 Restormer 架构、对应权重和官方 Sobel 任务提示；本机采用 512 像素块、64 像素重叠、FP16 GPU 推理。分块会改变全局注意力上下文，因此明确标注为 DocRes 分块，不能声称与官方整页调用逐像素相同。权重取自声明为官方权重的社区镜像，已记录下载 revision 和 SHA-256；未与原 OneDrive 文件独立比对。\n')
    md.append('还执行了上游函数的单块数值核对：原官方 NumPy FP16 写回与本地 FP32 写回最大差 1 个 8-bit 灰度级；统一 FP32 写回后逐像素一致。该核对包括非八倍尺寸、补边、提示和通道处理，不等于分块与整页注意力上下文等价。验证文件在 `verification/docres_upstream_equivalence.json`。\n')
    md.append('## 3. 固定 TrOCR 识别结果\n')
    md.append('转录按清晰照片实际笔迹审阅，独立于未核对的抄写模板；例如实际写出的 `stroke`、`differences`、`become` 和单数 `photograph` 都保留。主 CER/WER 使用小写、去标点、合并多余空白；逐行计算编辑距离，再按真值字符/词数加权。原始大小写/标点指标也在 CSV 中保留。\n')
    md.append('TrOCR 权重与解码固定：`microsoft/trocr-base-handwritten`，FP32、greedy、beam=1、无采样、最多 96 个新 token，不做识别器微调。使用每张输入图上一次确定并冻结的八个文本行框；部分行框定位使用已知行数回退。此处测的是固定行裁剪条件下的恢复/OCR影响，不能据此宣称完整自动行切分系统的端到端精度。\n')
    md.append(f'![留出 OCR 结果](figures/{recognition_image})\n')
    md.append('| 方法 | 真实 CER | 真实 WER | 合成 CER | 合成 PSNR | 合成 SSIM |\n|---|---:|---:|---:|---:|---:|')
    for method in METHODS+['oracle_rl']:
        r=real_stats.get(method);s=synthetic_stats[method]
        md.append(f"| {LABELS[method]} | {r['cer']*100:.2f}% | {r['wer']*100:.2f}% | {s['cer']*100:.2f}% | {s['psnr_db']:.2f} dB | {s['ssim']:.4f} |" if r else f"| {LABELS[method]}（合成控制） | — | — | {s['cer']*100:.2f}% | {s['psnr_db']:.2f} dB | {s['ssim']:.4f} |")
    md.append('\n真实与合成各只有一个独立留出页面，六个退化变体不是六位独立作者/六个独立页面，因此不绘制误导的独立样本置信区间。表中 PSNR/SSIM 仅为合成对齐数据。\n')
    md.append(f"**结果解释。** DocRes 在真实照片上最有效，但仍有 {real_stats['docres_tiled']['cer']*100:.2f}% CER，重度信息损失没有被完全恢复。全局无 TV 在测试页为 {real_stats['adaptive_no_tv']['cer']*100:.2f}%，低于全局 RL-TV 的 {real_stats['adaptive_tv']['cer']*100:.2f}%；这说明本批用 PSNR 选出的 TV 设置并没有稳定提高真实 OCR。分块方法由调参页预先选定，测试页上不能再事后改选无 TV 来冒充提前选择的结果。\n")
    md.append('无提前停止与完整全局自适应在本批结果相同，不能声称停止策略已带来精度收益。合成上自适应 RL-TV 的 PSNR 高于 DocRes，CER 也仅小幅不同；数据量小，不能由此宣布显著优于学习模型。真实与合成的差异说明已知、空间不变核上的收益并不等于复杂真实抖动上的收益。\n')
    md.append(f'![真实逐图 CER](figures/{heatmap_image})\n')
    md.append('## 4. 图像质量与 PSF 估计\n')
    md.append(f'![合成图像指标](figures/{image_metrics_image})\n')
    md.append('所有图像指标都对保存后再读取的 8-bit 灰度 PNG 计算，data_range=1。合成是对拍摄清晰参考额外施加的空间不变核与 σ=0.001 高斯噪声；参考本身的纹理、光照和残余相机模糊仍存在。已知核 RL 只用于区分求解器与估核误差，并非可部署的未知核方法或理论上界。运动曲线的角度也随 0°/40°/80° 改变，不能把长度曲线解读为完全隔离方向因素。\n')
    md.append('训练页与测试页使用相同的六组核条件，切分隔离的是页面内容；没有证明对未见方向/长度/强度的外推能力。CSV 中的耗时采用本机 CPU 传统方法和 GPU 学习模型，且包含首次初始化影响，不能当作相同硬件上的严格算法速度排名。\n')
    md.append(f'![PSF 估计](figures/{estimation_image})\n')
    md.append(f"留出 6 个合成样本的类型判断正确 {type_correct}/{len(psf_test)}；3 个 Gaussian 条件的 σ MAE 为 {sigma_mae:.3f} 像素，3 个运动条件的长度 MAE 为 {length_mae:.2f} 像素、角度 MAE 为 {angle_mae:.2f}°。这是本批离散候选上的小样本结果，不代表真实相机 PSF 的恢复准确率。\n")
    md.append(f"真实图像还尝试了 SIFT + RANSAC 单应配准；{valid_registration}/{len(registrations)} 个输入通过预设匹配数、覆盖、重投影误差检查。每张输入的同一变换用于全部方法，仅在指标计算时重采样。通过几何检查仍不保证像素精确、局部无变化或光照一致，所以真实 PSNR/SSIM 只在原始 CSV 作为探索性附项，主结论以 CER/WER 和严格配对合成指标为准。\n")
    md.append('## 5. 视觉与错误案例\n')
    md.append(f'![方法局部对照](figures/{comparison_image})\n')
    for case in excerpts:
        md.append(f"**{case['title']}：{case['sample_id']}，第 {case['line']} 行。**\n\n- 真值：`{case['reference']}`\n- 不去模糊：`{case['baseline']}`\n- {LABELS[case['comparison_method']]}：`{case['comparison_prediction']}`\n")
    md.append('图中按同一输入的同一局部展示，亮度显示范围在该组内固定；显示拉伸不进入算法或指标。示例用于解释具体收益/损伤，不能代替完整结果表。PSF 失配、空间变化抖动、TV 擦除细笔画、RL 振铃及学习模型的纹理改变都可能使图片更锐利但识别更差。\n')
    md.append('## 6. 完成内容与后续边界\n')
    md.append('已交付固定 RL/Wiener/RL-TV、Gaussian 与频谱运动核估计、类型判断、tuning 迭代查表与残差停止、TV 消融、重叠分块、实际 DocRes 与固定 TrOCR、真实/合成对照、缓存与来源记录、图表与报告，以及独立公共接口。框架可直接调用 `DeblurModule.run(image)` 或 `DocResModel.run(image)`。\n')
    md.append('尚不能替代的后续验证包括 Proposal 的多作者、多设备、更多页面、HCCD/IAM 外部验证，以及与去阴影/几何模块串联后的顺序实验。真实手写样本没有已知 PSF，不能把人工失焦/抖动标签当作物理核真值。本模块和这批试验完成，不等于整个三模块课程项目已完成。\n')
    md.append('本次也检查了 HCCD 公共文件接口，三个请求返回 HTTP 403，未取得可用于核对的外部配对/转录，因此不编造 HCCD 指标。IAM 未下载，不能把 TrOCR 预训练来源写成本项目实际运行过的外部验证集。\n')
    md.append('## 7. 复现与来源\n')
    md.append('运行顺序见 `deblurring/STUDY.md`。本报告旁的 `all_metrics.csv`、`summary.csv`、`summary.json` 和 `findings.json` 可用于复核；完整中间图、逐行预测、参数搜索、配准与原始来源在父目录。PNG 与 SVG 图均可单独导出。\n')
    md.append('- DocRes 官方实现：https://github.com/ZZZHANG-jx/DocRes\n- DocRes 权重镜像：https://huggingface.co/DaVinciCode/doctra-docres-main\n- 固定 TrOCR：https://huggingface.co/microsoft/trocr-base-handwritten\n- scikit-image 方法接口：https://scikit-image.org/docs/stable/api/skimage.restoration.html\n')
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
    css='''body{font:16px/1.85 "Microsoft YaHei",system-ui,sans-serif;color:#24344c;background:#edf1f5;margin:0}main{max-width:1200px;margin:36px auto;padding:44px 52px;background:white;border-radius:12px}h1{font-size:30px;line-height:1.4;color:#16354e}h2{margin-top:38px;font-size:23px;border-bottom:2px solid #dce8ec;padding-bottom:9px;color:#176f70}p{margin:14px 0}strong{color:#123c55}code{background:#f0f4f7;padding:2px 5px;border-radius:4px;font-size:14px;overflow-wrap:anywhere}figure{margin:26px -12px}img{width:100%;height:auto}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:10px;border-bottom:1px solid #dce3e9;text-align:right;white-space:nowrap}td:first-child,th:first-child{text-align:left}tr:first-child{background:#eaf3f3;font-weight:600}.table-wrap{overflow:auto}footer{color:#64748b;font-size:13px;margin-top:40px}@media print{body{background:white}main{margin:0;padding:0;max-width:none}figure{break-inside:avoid}h2{break-after:avoid}}'''
    document='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>去模糊试验报告</title><style>'+css+'</style><main>'+''.join(fragments)+'<footer>全部推理在本机完成；本页为包含图像的独立 HTML，无外部脚本或网络依赖。</footer></main></html>'
    (target/'REPORT.html').write_text(document,encoding='utf-8')
    revision=subprocess.run(['git','-C','external/DocRes','rev-parse','HEAD'],capture_output=True,text=True,check=False)
    provenance={'prepared':digest_file(root/'prepared/records.json'),'samples':digest_file(root/'samples.json'),
                'parameters':digest_file(root/'tuning/frozen_parameters.json'),'selection':selection,
                'upstream_docres_commit':revision.stdout.strip(),
                'model_sources':json.loads(Path('weights/model_sources.json').read_text(encoding='utf-8')),
                'source_hashes':{str(path):digest_file(path) for path in Path('deblurring').glob('*.py')}}
    provenance['capture_collection_sha256']=digest_file('data/deblur_capture_pilot/collection.json')
    provenance['annotations_sha256']=digest_file('deblurring/annotations/pilot.json')
    write_json(target/'provenance.json',provenance)
    # Keep compact aggregate results in the module directory for repository review.
    # Raw handwriting previews and the complete image-containing report stay in ignored outputs.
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
    compact_md=['# 去模糊模块试验结果','',
                '完整模块与本批先导实验已运行。3 个手写页面、21 张实拍图；前两页选择参数，第三页留出。另有 18 个已知退化合成样本。设备型号未核实，第 2 页用户确认是墨水笔。',
                '',f"参数选择页选出的传统方法为 **{LABELS[selected]}**，整体候选为 **{LABELS[overall]}**。",'',
                '| 方法 | 留出真实 CER | 留出真实 WER | 留出合成 CER | 留出合成 PSNR |',
                '|---|---:|---:|---:|---:|']
    for method in METHODS:
        r,s=real_stats[method],synthetic_stats[method]
        compact_md.append(f"| {LABELS[method]} | {r['cer']*100:.2f}% | {r['wer']*100:.2f}% | {s['cer']*100:.2f}% | {s['psnr_db']:.2f} dB |")
    compact_md += ['',f'![主要留出结果](results/{overview_image})','',f'![完整留出识别结果](results/{recognition_image})','',
                   f'![合成图像指标](results/{image_metrics_image})','',
                   f'![拍摄标签与清晰度](results/{severity_image})','',
                   'S1/S2/S3 是拍摄意图，保留原文件名，不假设物理强度单调。主 CER/WER 小写、去标点、按逐行编辑计数加权；全部方法共用冻结输入行框。每组只有一个独立留出页面，不能把六种退化当成六个独立页面或证明跨作者泛化。',
                   '', 'Gaussian 查表两个分箱均选中 35，不能宣称分箱本身已有强度自适应收益。真实配准仅用于探索性附加指标，图中 PSNR/SSIM 取严格配对的合成数据。DocRes 为 512/64 分块；社区镜像权重的 snapshot 与 SHA-256 已记录，未与原始 OneDrive 独立核对。',
                   '', '完整中文 HTML 报告由复现命令在本地生成，路径为仓库根目录 `outputs/deblur-study/report/REPORT.html`，含原始字迹预览，不默认加入 Git。远端可直接查看本页的汇总图表与下方 CSV。',
                   '', '复现步骤见 [STUDY.md](STUDY.md)，方法与接口见 [README.md](README.md)。归档汇总表见 [pilot_summary.csv](results/pilot_summary.csv)。',
                   '', '后续项目级验证：更多作者/设备/页面、实际铅笔样本、HCCD/IAM 外部数据，以及三模块组合。']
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
