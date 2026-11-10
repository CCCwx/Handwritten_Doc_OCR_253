"""Reproducible pilot study: prepare -> synthesize -> tune -> tuning OCR -> freeze -> test.

All parameter selection excludes the held-out page. Cached restorations include
input/algorithm/parameter hashes. Real-photo registration is for metrics only.
"""

import argparse
import csv
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy import ndimage

from framework.io import read_image, write_image, write_json
from .api import DeblurConfig, DeblurModule
from .estimation import estimate_gaussian_blur, estimate_motion_blur
from .experiments import image_metrics
from .models import DocResModel, FixedTrOCR, recognition_metrics
from .psf import blur_image, gaussian_psf, motion_psf


METHODS=['none','rl_fixed','wiener_fixed','rl_tv_fixed','adaptive_fixed_psf','adaptive_no_tv',
         'adaptive_no_stop','adaptive_tv','adaptive_tiled','docres_tiled']


def digest_file(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def save_csv(path,rows):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8-sig') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)


def build_samples(prepared,output):
    records=json.loads(Path(prepared).read_text(encoding='utf-8'))['records']
    target=Path(output).resolve();target.mkdir(parents=True,exist_ok=True)
    samples=[]
    for row in records:
        current={**row,'dataset':'clear' if row['kind']=='clear' else 'real'}
        samples.append(current)
        if row['kind']!='clear':
            continue
        clean=read_image(row['input'],grayscale=True)
        specifications=[{'kind':'gaussian','sigma':s} for s in [.8,1.4,2.0]]
        specifications += [{'kind':'motion','length':l,'angle':a} for l,a in [(5,0),(9,40),(13,80)]]
        for number,spec in enumerate(specifications):
            kernel=gaussian_psf(spec['sigma']) if spec['kind']=='gaussian' else motion_psf(spec['length'],spec['angle'])
            sample_id=f"{row['page_id']}-synthetic-{number+1:02d}"
            seed=int.from_bytes(hashlib.sha256(sample_id.encode()).digest()[:8],'little')
            observed=blur_image(clean,kernel)
            observed=np.clip(observed+np.random.default_rng(seed).normal(0,.001,observed.shape),0,1).astype(np.float32)
            path=target/'synthetic'/f'{sample_id}.png'
            write_image(path,observed)
            samples.append({**row,'sample_id':sample_id,'dataset':'synthetic','kind':spec['kind'],
                            'input':str(path),'clean':row['input'],'psf':spec,'noise_std':.001,
                            'nominal_severity':number%3+1,'aligned':True})
    path=target/'samples.json'
    write_json(path,{'samples':samples,'prepared_source':str(Path(prepared).resolve()),
                     'prepared_sha256':digest_file(prepared),'synthetic_noise_std':.001,
                     'note':'Synthetic PSNR/SSIM is against a captured reference, not an ideal scan'})
    return path


def kernel_for(image,params):
    gaussian=estimate_gaussian_blur(image)
    motion=estimate_motion_blur(image)
    kind='motion' if motion['spectral_score'] >= params['motion_threshold'] else 'gaussian'
    sigma=float(np.clip(gaussian['sigma']*params['sigma_scale']+params['sigma_offset'],.35,4))
    psf=motion_psf(motion['length'],motion['angle']) if kind=='motion' else gaussian_psf(sigma)
    return psf,{'kind':kind,'sigma':sigma,'raw_sigma':gaussian['sigma'],**motion}


def tune(samples_path,output):
    target=Path(output).resolve();target.mkdir(parents=True,exist_ok=True)
    frozen=target/'frozen_parameters.json'
    if frozen.exists():
        saved=json.loads(frozen.read_text(encoding='utf-8'))
        if saved.get('samples_sha256') != digest_file(samples_path):
            raise ValueError('Frozen parameters belong to a different sample manifest; start a new study directory')
        return frozen
    all_samples=json.loads(Path(samples_path).read_text(encoding='utf-8'))['samples']
    tuning=[r for r in all_samples if r['split']=='tuning' and r['dataset']=='synthetic']
    if not tuning:
        raise ValueError('No synthetic tuning samples')
    features=[];prepared=[]
    for row in tuning:
        image=read_image(row['input'],grayscale=True)
        reference=read_image(row['clean'],grayscale=True)
        gauss=estimate_gaussian_blur(image);motion=estimate_motion_blur(image)
        features.append({'sample_id':row['sample_id'],'page_id':row['page_id'],'true_kind':row['psf']['kind'],
                         'true_sigma':row['psf'].get('sigma'),'raw_sigma':gauss['sigma'],
                         'true_length':row['psf'].get('length'),'true_angle':row['psf'].get('angle'),**motion})
        # Small, text-bearing patches make broad parameter search inexpensive.
        x0,y0,x1,y1=row['line_boxes'][3]
        cx=(x0+x1)//2;cy=(y0+y1)//2
        crop=(slice(max(0,cy-72),min(image.shape[0],cy+72)),slice(max(0,cx-192),min(image.shape[1],cx+192)))
        prepared.append((row,reference[crop],image[crop],gauss,motion))
    gauss_features=[r for r in features if r['true_kind']=='gaussian']
    design=np.array([[r['raw_sigma'],1] for r in gauss_features])
    truth=np.array([r['true_sigma'] for r in gauss_features])
    from scipy.optimize import lsq_linear
    fit=lsq_linear(design,truth,bounds=([.1,-3],[5,1]))
    thresholds=np.arange(.05,.651,.01)
    def classification_errors(threshold):
        return sum((r['spectral_score']>=threshold)!=(r['true_kind']=='motion') for r in features)
    threshold=float(min(thresholds,key=lambda t:(classification_errors(t),-t)))
    params={'sigma_scale':float(fit.x[0]),'sigma_offset':float(fit.x[1]),'motion_threshold':threshold}
    search=[]
    # Fixed baselines use one kernel for all inputs; no true PSF/type is given.
    for sigma in [.8,1.2,1.6]:
        for iterations in [10,20,35]:
            gains=[]
            for row,reference,image,gauss,motion in prepared:
                config=DeblurConfig(method='rl',sigma=sigma,iterations=iterations)
                out=DeblurModule(config).run(image).image
                gains.append(image_metrics(reference,out)['psnr_db'])
            search.append({'family':'rl_fixed','sigma':sigma,'iterations':iterations,'score_psnr':float(np.mean(gains))})
    best_rl=max(search,key=lambda r:r['score_psnr'])
    for balance in [.001,.005,.02]:
        values=[]
        for row,reference,image,gauss,motion in prepared:
            out=DeblurModule(DeblurConfig(method='wiener',sigma=best_rl['sigma'],balance=balance)).run(image).image
            values.append(image_metrics(reference,out)['psnr_db'])
        search.append({'family':'wiener_fixed','balance':balance,'score_psnr':float(np.mean(values))})
    best_wiener=max([r for r in search if r['family']=='wiener_fixed'],key=lambda r:r['score_psnr'])
    for tv in [0,.002,.005,.01]:
        for iterations in [10,20,35]:
            values=[]
            for row,reference,image,gauss,motion in prepared:
                sigma=float(np.clip(gauss['sigma']*params['sigma_scale']+params['sigma_offset'],.35,4))
                kernel=motion_psf(motion['length'],motion['angle']) if motion['spectral_score']>=threshold else gaussian_psf(sigma)
                out=DeblurModule(DeblurConfig(method='adaptive_rl',iterations=iterations,tv_weight=tv),psf=kernel).run(image).image
                values.append(image_metrics(reference,out)['psnr_db'])
            search.append({'family':'adaptive','tv_weight':tv,'iterations':iterations,'score_psnr':float(np.mean(values))})
    best_adaptive=max([r for r in search if r['family']=='adaptive'],key=lambda r:r['score_psnr'])
    # Keep a nonzero TV variant even if the unconstrained PSNR search prefers zero.
    best_tv=max([r for r in search if r['family']=='adaptive' and r['tv_weight']>0],key=lambda r:r['score_psnr'])
    config=DeblurConfig(method='adaptive_rl',psf_kind='auto',sigma_scale=params['sigma_scale'],
                       sigma_offset=params['sigma_offset'],motion_threshold=threshold,
                       iterations=best_tv['iterations'],tv_weight=best_tv['tv_weight'])
    # Fit Gaussian cap bins on the same tuning patches with *estimated* sigma.
    gaussian_samples=[]
    for row,reference,image,gauss,motion in prepared:
        if row['psf']['kind']=='gaussian' and motion['spectral_score']<threshold:
            sigma=float(np.clip(gauss['sigma']*params['sigma_scale']+params['sigma_offset'],.35,4))
            gaussian_samples.append((sigma,reference,image))
    bins=[]
    if gaussian_samples:
        median=float(np.median([s for s,_,_ in gaussian_samples]))
        previous=-np.inf
        for boundary in [median,4.0]:
            group=[(s,r,i) for s,r,i in gaussian_samples if previous<s<=boundary]
            previous=boundary
            if not group:
                continue
            scores=[]
            for cap in [10,20,35]:
                values=[]
                for sigma,reference,image in group:
                    out=DeblurModule(replace(config,psf_kind='gaussian',sigma=sigma,iterations=cap)).run(image).image
                    values.append(image_metrics(reference,out)['psnr_db'])
                scores.append((float(np.mean(values)),cap))
            best=max(scores,key=lambda r:(r[0],-r[1]))
            bins.append({'sigma_max':boundary,'iterations':best[1],'samples':len(group)})
        for weight,name in [(config.tv_weight,'tv'),(0.,'no_tv')]:
            table={'split':'tuning','psf_kind':'gaussian','bins':bins,
                   'page_ids':sorted({r['page_id'] for r in tuning}),
                   'config':{**asdict(config),'tv_weight':weight},
                   'objective':'PSNR on tuning patches; no_tv ablation reuses exactly the full model caps'}
            write_json(target/f'iteration_table_{name}.json',table)
        config=replace(config,iteration_table=str(target/'iteration_table_tv.json'))
    payload={'split':'tuning','tuning_page_ids':sorted({r['page_id'] for r in tuning}),
             'samples_sha256':digest_file(samples_path),'adaptive_config':asdict(config),
             'fixed_sigma':best_rl['sigma'],'fixed_iterations':best_rl['iterations'],
             'wiener_balance':best_wiener['balance'],
             'unconstrained_adaptive_psnr_best':best_adaptive,
             'classification_errors':classification_errors(threshold),'classification_total':len(features),
             'objective':'mean PSNR on one central text patch per synthetic tuning condition; all variants reported on held-out page',
             'note':'Single author, two tuning pages; calibration is local to this pilot and prepared resolution'}
    write_json(target/'estimation_tuning.json',features)
    save_csv(target/'parameter_search.csv',[{'family':r['family'],'sigma':r.get('sigma'),
                                            'iterations':r.get('iterations'),'tv_weight':r.get('tv_weight'),
                                            'balance':r.get('balance'),'score_psnr':r['score_psnr']} for r in search])
    write_json(frozen,payload)
    return frozen


def config_for(method,params):
    adaptive=DeblurConfig(**params['adaptive_config'])
    if method=='rl_fixed':
        return DeblurConfig(method='rl',sigma=params['fixed_sigma'],iterations=params['fixed_iterations'])
    if method=='wiener_fixed':
        return DeblurConfig(method='wiener',sigma=params['fixed_sigma'],balance=params['wiener_balance'])
    if method=='rl_tv_fixed':
        return DeblurConfig(method='rl_tv',sigma=params['fixed_sigma'],iterations=params['fixed_iterations'],tv_weight=adaptive.tv_weight)
    if method=='adaptive_no_tv':
        table=str(Path(adaptive.iteration_table).with_name('iteration_table_no_tv.json')) if adaptive.iteration_table else None
        return replace(adaptive,tv_weight=0,iteration_table=table)
    if method=='adaptive_fixed_psf':
        return replace(adaptive,psf_kind='gaussian',sigma=params['fixed_sigma'])
    if method=='adaptive_no_stop':
        return replace(adaptive,iteration_table=None,tolerance=0,patience=adaptive.iterations+1)
    if method=='adaptive_tiled':
        return replace(adaptive,tile_size=384,tile_overlap=64)
    return adaptive


def registration(observed,reference):
    """One source->reference H per raw input, shared unchanged by all methods."""
    import cv2
    cv2.setRNGSeed(253)
    def encoded(image):
        lo,hi=np.percentile(image,[1,99])
        return np.rint(np.clip((image-lo)/max(hi-lo,1e-5),0,1)*255).astype(np.uint8)
    detector=cv2.SIFT_create(nfeatures=4000)
    ka,da=detector.detectAndCompute(encoded(observed),None)
    kb,db=detector.detectAndCompute(encoded(reference),None)
    if da is None or db is None:
        return None,{'valid':False,'reason':'no_descriptors'}
    matches=cv2.BFMatcher().knnMatch(da,db,k=2)
    good=[m for pair in matches if len(pair)==2 for m,n in [pair] if m.distance<.7*n.distance]
    if len(good)<12:
        return None,{'valid':False,'reason':'too_few_matches','matches':len(good)}
    a=np.float32([ka[m.queryIdx].pt for m in good]);b=np.float32([kb[m.trainIdx].pt for m in good])
    transform,inliers=cv2.findHomography(a,b,cv2.RANSAC,3)
    if transform is None:
        return None,{'valid':False,'reason':'homography_failure'}
    keep=inliers.ravel().astype(bool)
    predicted=cv2.perspectiveTransform(a[keep,None,:],transform)[:,0,:]
    error=float(np.median(np.linalg.norm(predicted-b[keep],axis=1)))
    coverage=np.ptp(a[keep],axis=0)/np.array([observed.shape[1],observed.shape[0]])
    valid=int(keep.sum())>=15 and keep.mean()>=.3 and error<=2 and coverage.min()>=.4
    return (transform if valid else None),{'valid':bool(valid),'inliers':int(keep.sum()),
                                         'matches':len(good),'inlier_fraction':float(keep.mean()),
                                         'median_reprojection_px':error,'coverage':coverage.tolist()}


def registered_metrics(image,reference,transform):
    import cv2
    from skimage.metrics import structural_similarity
    shape=reference.shape[::-1]
    warped=cv2.warpPerspective(image,transform,shape,flags=cv2.INTER_LINEAR)
    valid=cv2.warpPerspective(np.ones(image.shape,np.uint8),transform,shape,flags=cv2.INTER_NEAREST)
    valid=cv2.erode(valid,np.ones((15,15),np.uint8)).astype(bool)
    if valid.mean()<.6:
        return {'psnr_db':None,'ssim':None,'valid_fraction':float(valid.mean())}
    mse=float(np.mean((warped[valid].astype(float)-reference[valid])**2))
    _,ssim_map=structural_similarity(reference,warped,data_range=1,full=True)
    return {'psnr_db':float(-10*np.log10(max(mse,1e-15))),'ssim':float(ssim_map[valid].mean()),
            'valid_fraction':float(valid.mean())}


def restore_split(samples_path,parameters,output,split):
    params=json.loads(Path(parameters).read_text(encoding='utf-8'))
    if params.get('samples_sha256') != digest_file(samples_path):
        raise ValueError('Samples changed after parameter freezing; use a new study directory')
    samples=json.loads(Path(samples_path).read_text(encoding='utf-8'))['samples']
    rows=[r for r in samples if r['split']==split]
    if split=='test' and ({r['page_id'] for r in rows}&set(params['tuning_page_ids'])):
        raise ValueError('Test page leaked into parameter tuning')
    target=Path(output).resolve();target.mkdir(parents=True,exist_ok=True)
    if split=='test':
        selection_path=target/'method_selection.json'
        if not selection_path.is_file():
            raise ValueError('Freeze tuning-based method selection before running held-out restoration')
        selected=json.loads(selection_path.read_text(encoding='utf-8'))
        if selected.get('parameters_sha256') != digest_file(parameters):
            raise ValueError('Parameters changed after method selection')
    algorithm=hashlib.sha256(b''.join((Path(__file__).parent/name).read_bytes() for name in
                                    ['api.py','estimation.py','solvers.py','psf.py','models.py'])).hexdigest()
    paths=[];model=None
    for number,row in enumerate(rows,1):
        image=read_image(row['input'],grayscale=True)
        methods=METHODS+(['oracle_rl'] if row['dataset']=='synthetic' else [])
        for method in methods:
            destination=target/'restored'/row['sample_id']/f'{method}.png'
            metadata_path=destination.with_suffix('.json')
            key=hashlib.sha256(json.dumps({'params':params,'input':digest_file(row['input']),
                                          'method':method,'algorithm':algorithm},sort_keys=True).encode()).hexdigest()
            if not destination.is_file() or not metadata_path.is_file() or json.loads(metadata_path.read_text(encoding='utf-8')).get('cache_key')!=key:
                start=time.perf_counter()
                if method=='none':
                    restored=image;diagnostics={'baseline':'shared orientation/scale/deskew/crop, no restoration'}
                elif method=='docres_tiled':
                    if model is None:
                        model=DocResModel()
                    result=model.run(image);restored=result.image;diagnostics=result.diagnostics
                elif method=='oracle_rl':
                    spec=row['psf'];psf=gaussian_psf(spec['sigma']) if spec['kind']=='gaussian' else motion_psf(spec['length'],spec['angle'])
                    result=DeblurModule(DeblurConfig(method='rl',iterations=params['fixed_iterations']),psf=psf).run(image)
                    restored=result.image;diagnostics=result.diagnostics
                else:
                    result=DeblurModule(config_for(method,params)).run(image)
                    restored=result.image;diagnostics=result.diagnostics
                elapsed=(time.perf_counter()-start)*1000
                write_image(destination,restored)
                write_json(metadata_path,{'cache_key':key,'elapsed_ms':elapsed,'diagnostics':diagnostics})
            paths.append({'sample_id':row['sample_id'],'method':method,'path':str(destination)})
        print(f"restore {split} {number}/{len(rows)} {row['sample_id']}",flush=True)
    write_json(target/f'restoration_index_{split}.json',paths)
    return target/f'restoration_index_{split}.json'


def evaluate_split(samples_path,output,split):
    import torch
    target=Path(output).resolve()
    all_samples=json.loads(Path(samples_path).read_text(encoding='utf-8'))['samples']
    sample_map={row['sample_id']:row for row in all_samples}
    refs={row['page_id']:read_image(row['input'],grayscale=True) for row in all_samples if row['dataset']=='clear'}
    entries=json.loads((target/f'restoration_index_{split}.json').read_text(encoding='utf-8'))
    ocr=FixedTrOCR()
    metadata=ocr.metadata
    write_json(target/'ocr_settings.json',metadata)
    rows=[];registrations={};quality=[];estimates=[]
    for number,entry in enumerate(entries,1):
        sample=sample_map[entry['sample_id']]
        image=read_image(entry['path'],grayscale=True)
        boxes=sample['line_boxes']
        crops=[image[y0:y1,x0:x1] for x0,y0,x1,y1 in boxes]
        ocr_path=target/'ocr'/entry['sample_id']/f"{entry['method']}.json"
        key=hashlib.sha256(json.dumps({'image':digest_file(entry['path']),'boxes':boxes,'ocr':metadata},sort_keys=True).encode()).hexdigest()
        if ocr_path.exists() and json.loads(ocr_path.read_text(encoding='utf-8')).get('cache_key')==key:
            predictions=json.loads(ocr_path.read_text(encoding='utf-8'))['predictions']
        else:
            predictions=ocr.predict(crops)
            write_json(ocr_path,{'cache_key':key,'reference':sample['lines'],'predictions':predictions,'line_boxes':boxes})
        row={'sample_id':entry['sample_id'],'page_id':sample['page_id'],'split':split,'dataset':sample['dataset'],
             'kind':sample['kind'],'nominal_severity':sample['nominal_severity'],'method':entry['method'],
             **recognition_metrics(sample['lines'],predictions)}
        if sample['dataset']=='synthetic':
            row.update({k:v for k,v in image_metrics(read_image(sample['clean'],grayscale=True),image).items() if k!='exact_match'})
            row['registration_valid']=True
        elif sample['dataset']=='real':
            sid=sample['sample_id']
            if sid not in registrations:
                raw=read_image(sample['input'],grayscale=True)
                registrations[sid]=registration(raw,refs[sample['page_id']])
            transform,qc=registrations[sid]
            metrics=registered_metrics(image,refs[sample['page_id']],transform) if transform is not None else {'psnr_db':None,'ssim':None}
            row.update(psnr_db=metrics['psnr_db'],ssim=metrics['ssim'],registration_valid=qc['valid'])
        else:
            row.update(psnr_db=None,ssim=None,registration_valid=False)
        row['elapsed_ms']=json.loads(Path(entry['path']).with_suffix('.json').read_text(encoding='utf-8'))['elapsed_ms']
        rows.append(row)
        if entry['method']=='none':
            focuses=[float(ndimage.laplace(c[4:-4,4:-4]).var()/max(c[4:-4,4:-4].var(),1e-8)) for c in crops]
            quality.append({'sample_id':entry['sample_id'],'page_id':sample['page_id'],'dataset':sample['dataset'],
                            'split':split,'kind':sample['kind'],'nominal_severity':sample['nominal_severity'],
                            'median_line_focus':float(np.median(focuses)),'line_focus':focuses})
            raw=read_image(sample['input'],grayscale=True)
            estimates.append({'sample_id':entry['sample_id'],'dataset':sample['dataset'],'split':split,
                              'true_psf':sample.get('psf'), 'gaussian':estimate_gaussian_blur(raw),
                              'motion':estimate_motion_blur(raw)})
        if number%8==0 or number==len(entries):
            print(f"OCR {split} {number}/{len(entries)}",flush=True)
    save_csv(target/f'metrics_{split}.csv',rows)
    write_json(target/f'metrics_{split}.json',rows)
    write_json(target/f'registration_{split}.json',{sid:{**qc,'matrix':None if h is None else h.tolist()} for sid,(h,qc) in registrations.items()})
    write_json(target/f'quality_{split}.json',quality)
    write_json(target/f'estimates_{split}.json',estimates)
    return rows


def freeze_selection(output):
    target=Path(output).resolve()
    rows=json.loads((target/'metrics_tuning.json').read_text(encoding='utf-8'))
    if any(r['split']!='tuning' for r in rows):
        raise ValueError('Method selection input contains non-tuning metrics')
    selected=[r for r in rows if r['dataset']=='real']
    scores={}
    for method in METHODS:
        group=[r for r in selected if r['method']==method]
        if not group:
            raise ValueError(f'Missing tuning metrics for {method}')
        scores[method]=sum(r['char_errors'] for r in group)/sum(r['char_count'] for r in group)
    classical=[m for m in METHODS if m not in ['none','docres_tiled']]
    result={'selection_split':'tuning','tuning_real_cer':scores,
            'parameters_sha256':digest_file(target/'tuning/frozen_parameters.json'),
            'tuning_metrics_sha256':digest_file(target/'metrics_tuning.json'),
            'selected_classical':min(classical,key=lambda m:scores[m]),
            'selected_overall':min(METHODS,key=lambda m:scores[m]),
            'note':'Selection fixed before held-out metrics; all methods remain visible, including negative results'}
    write_json(target/'method_selection.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['samples','tune','restore','evaluate','select'])
    parser.add_argument('--output',default='outputs/deblur-study')
    parser.add_argument('--split',choices=['tuning','test'],default='tuning')
    args=parser.parse_args();root=Path(args.output).resolve()
    samples=root/'samples.json';params=root/'tuning/frozen_parameters.json'
    if args.phase=='samples':
        print(build_samples(root/'prepared/records.json',root))
    elif args.phase=='tune':
        print(tune(samples,root/'tuning'))
    elif args.phase=='restore':
        print(restore_split(samples,params,root,args.split))
    elif args.phase=='evaluate':
        evaluate_split(samples,root,args.split)
    else:
        print(freeze_selection(root))


if __name__=='__main__':
    main()
