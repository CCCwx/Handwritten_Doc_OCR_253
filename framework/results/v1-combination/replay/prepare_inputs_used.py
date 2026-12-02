"""Freeze existing study bytes and prepare declared inputs; no restoration/OCR."""
from pathlib import Path
import copy
from dataclasses import asdict
import hashlib
import json
import shutil
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

CHAT=Path('/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an')
REPO=Path('/Users/charleszhng/Documents/Codex/Handwritten_Doc_OCR_253')
OLD=CHAT/'outputs/geometry-docres-study-20261128'
OUT=CHAT/'outputs/pipeline-study-20261128'
WORK=CHAT/'work/pipeline-v1'
sys.path.insert(0,str(REPO))
from shadow_removal.synthetic import ShadowSpec, synthesize
from deblurring.psf import gaussian_psf, blur_image

def sha(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            digest.update(block)
    return digest.hexdigest()

def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n')

def copy_exact(source,target):
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(source,target)
    assert sha(source)==sha(target)

def main():
    if OUT.exists():
        raise SystemExit('Refusing to overwrite the new study; inspect existing data first.')
    WORK.mkdir(parents=True,exist_ok=True)
    inventory=WORK/'immutable-before.json'
    if inventory.exists():
        raise SystemExit('Refusing to overwrite an existing pre-experiment inventory.')
    old_roots=sorted(p for p in (CHAT/'outputs').iterdir() if p.is_dir() and p!=OUT)
    photo_root=REPO/'data/geometry_capture_pilot'
    photos=sorted(p for p in photo_root.rglob('*') if p.is_file() and p.suffix.lower() in {'.jpg','.jpeg','.png'})
    assert len(photos)==22
    old_files=sorted(p for root in old_roots for p in root.rglob('*') if p.is_file())
    files={str(p):sha(p) for p in old_files+photos}
    write(inventory,{'created_unix':time.time(),'scope':'All existing chat outputs plus all22 original geometry photos, before new pipeline data preparation',
        'output_roots':[str(p) for p in old_roots],'output_file_count':len(old_files),'source_photo_count':len(photos),
        'file_count':len(files),'files':files})
    print('Immutable baseline:',len(old_files),'old output files and',len(photos),'photos',flush=True)

    parent_manifest=json.loads((OLD/'manifest.json').read_text())
    bases=parent_manifest['records']
    assert len(bases)==11
    records=[]
    for base in bases:
        sid=base['sample_id']
        original=OLD/base['input']
        target=OUT/'inputs'/f'{sid}.png'
        assert sha(original)==base['prepared_sha256']
        copy_exact(original,target)
        row=copy.deepcopy(base)
        row.update(input=str(target.relative_to(OUT)),input_sha256=sha(target),group='real_existing',
            capture_id=sid,parent_sample_id=sid,parent_input_sha256=sha(original),
            parent_manifest_sha256=sha(OLD/'manifest.json'),evaluation_role='seen_development_pipeline_v1',
            fresh_heldout=False,geometry_recomputed=False)
        row['source_input']=str(OLD/base['source_input'])
        row['source_parent_metadata']={'study':str(OLD),'manifest_sha256':sha(OLD/'manifest.json'),
            'sample_id':sid,'input':base['input'],'input_sha256':sha(original),
            'source_input':base['source_input'],'source_sha256':base['source_sha256'],
            'original_source_path':base['original_source_path'],'split_label_retained':base['split'],
            'previous_evaluation_role':base.get('evaluation_role')}
        assert row['geometry']==base['geometry'] and row['lines']==base['lines']
        records.append(row)

    selected=[f'charles-g0{i}-tilt-medium' for i in (1,2,3)]
    for parent_sid in selected:
        parent=next(r for r in records if r['sample_id']==parent_sid)
        sid=parent_sid+'-added-mixed'
        image=np.asarray(Image.open(OUT/parent['input']).convert('RGB'),dtype=np.float32)/255.0
        spec=ShadowSpec()
        shadowed,mask,illumination=synthesize(image,spec)
        psf=gaussian_psf(1.2)
        blurred=blur_image(shadowed,psf)
        final=np.rint(blurred*255).astype(np.uint8)
        target=OUT/'inputs'/f'{sid}.png'
        Image.fromarray(final).save(target)
        folder=OUT/'synthetic'/sid
        folder.mkdir(parents=True)
        arrays={'shadow-mask':mask,'illumination':illumination,'shadowed-float':shadowed,'blurred-float':blurred,'gaussian-psf':psf}
        for key,array in arrays.items():
            np.save(folder/(key+'.npy'),array,allow_pickle=False)
        Image.fromarray(np.rint(mask*255).astype(np.uint8)).save(folder/'shadow-mask-preview.png')
        Image.fromarray(np.rint(illumination*255).astype(np.uint8)).save(folder/'illumination-preview.png')
        generation={'policy':'prepared_rgb_multiplicative_shadow_then_gaussian_blur_v1',
            'selection':'Exactly g01/g02/g03 tilt-medium, selected before any new pipeline restoration/OCR',
            'parent_sample_id':parent_sid,'parent_input':parent['input'],'parent_input_sha256':parent['input_sha256'],
            'source_sha256':parent['source_sha256'],'shadow_spec':asdict(spec),
            'blur_spec':{'kernel':'deblurring.psf.gaussian_psf','sigma':1.2,'truncate':3.0,
                'forward':'deblurring.psf.blur_image','boundary':'reflect','noise_added':False,'kernel_shape':list(psf.shape)},
            'operator_order':['shadow_removal.synthetic.synthesize','deblurring.psf.blur_image'],
            'quantization':'Input existing RGB8 divided by255; both generation operators in float; final np.rint(blurred*255).astype(uint8) PNG once; preview PNGs are never pipeline inputs',
            'coordinate_frame':'Parent prepared full-frame pixel grid; no geometric change in generation',
            'reference_policy':'Unchanged parent physical-line text; no text used in pixel generation',
            'ground_truth_limit':'Parent is a real photo with pre-existing imperfections, not clean ground truth; no clean-GT PSNR/SSIM claim',
            'input':str(target.relative_to(OUT)),'input_sha256':sha(target),
            'arrays':{key:{'path':str((folder/(key+'.npy')).relative_to(OUT)),'sha256':sha(folder/(key+'.npy')),
                'shape':list(array.shape),'dtype':str(array.dtype)} for key,array in arrays.items()},
            'generator_source_sha256':{str(p.relative_to(REPO)):sha(p) for p in [REPO/'shadow_removal/synthetic.py',REPO/'deblurring/psf.py']}}
        write(folder/'generation.json',generation)
        row=copy.deepcopy(parent)
        row.update(sample_id=sid,input=str(target.relative_to(OUT)),input_sha256=sha(target),
            group='synthetic_added_mixed',kind='synthetic_added_mixed',parent_sample_id=parent_sid,
            prepared_sha256=sha(target),parent_input_sha256=parent['input_sha256'],
            parent_prepared_sha256=parent['prepared_sha256'],synthetic_generation=str((folder/'generation.json').relative_to(OUT)),
            synthetic_spec=generation,clean_ground_truth=False)
        assert row['geometry']==parent['geometry'] and row['lines']==parent['lines']
        assert np.array_equal(np.asarray(Image.open(target)),final)
        records.append(row)

    config_s_source=REPO/'shadow_removal/results/data/extension-frozen.json'
    config_s=json.loads(config_s_source.read_text())['config']
    write(OUT/'configs/shadow.json',config_s)
    copy_exact(REPO/'deblurring/configs/pilot_selected.json',OUT/'configs/deblur.json')
    copy_exact(REPO/'deblurring/configs/pilot_iteration_tv.json',OUT/'configs/iteration-table.json')
    copy_exact(OLD/'evaluation/run.json',OUT/'historical-run.json')
    copy_exact(OLD/'evaluation/ocr-cache.json',OUT/'historical-ocr-cache.json')
    assert json.loads((OUT/'configs/shadow.json').read_text())==config_s
    assert json.loads((OUT/'configs/deblur.json').read_text())['iteration_table']=='deblurring/configs/pilot_iteration_tv.json'
    manifest={'schema':1,'status':'inputs_prepared_before_new_pipeline_restoration_and_ocr','evaluation_role':'seen_development_pipeline_v1',
        'scope':'11 existing prepared RGB pages plus3 separately grouped synthetic-added-mixed variants;3 physical pages; no new blind holdout',
        'parent_study':str(OLD),'parent_manifest_sha256':sha(OLD/'manifest.json'),
        'immutable_before':str(inventory),'immutable_before_sha256':sha(inventory),'records':records}
    write(OUT/'manifest.json',manifest)
    write(OUT/'config-provenance.json',{'shadow':{'source':str(config_s_source),'source_sha256':sha(config_s_source),'extracted_key':'config','copied_config_sha256':sha(OUT/'configs/shadow.json')},
        'deblur':{'source':str(REPO/'deblurring/configs/pilot_selected.json'),'source_sha256':sha(REPO/'deblurring/configs/pilot_selected.json'),'copied_bytes_exact':True,'iteration_table_original_string_retained':True},
        'iteration_table':{'source':str(REPO/'deblurring/configs/pilot_iteration_tv.json'),'source_sha256':sha(REPO/'deblurring/configs/pilot_iteration_tv.json'),'copied_bytes_exact':True},
        'historical_run_sha256':sha(OUT/'historical-run.json'),'historical_cache_sha256':sha(OUT/'historical-ocr-cache.json'),
        'cache_policy':'Root runner must verify all8 TrOCR model hashes, OCR code/settings and exact crop RGB keys before compatible reuse; historical scores are not new results'})
    write(OUT/'protocol.json',{'status':'Data preparation complete; numerical runner owned by parent',
        'requested_order_comparison':['G→S→B','G→B→S'],'groups_reported_separately':['real_existing','synthetic_added_mixed'],
        'input_frame':'Existing full-frame RGB prepared PNG, maximum side1280; no source-native image resampling in this new direct-output protocol',
        'geometry':'Frozen V2 image-only H_input_to_output and output_shape copied unchanged from V5 parent row.geometry.v2; shared before the S/B order comparison; no redetection on synthetic additions',
        'shadow_config':'configs/shadow.json','deblur_config':'configs/deblur.json',
        'iteration_table_resolution':'Original relative string remains in copied B config; runner resolves its runtime value to this study/configs/iteration-table.json',
        'processing_frame':'S and B operate directly on the common prepared-resolution G output, maximum side1280; this is a new protocol and not the V5 native-crop numerical baseline',
        'reference_use':'Original fixed text is used only for evaluation; manual polygons/corners are inherited diagnostic annotations and must not drive automatic detection or synthesis',
        'synthetic_generation':'Only the3 declared medium captures: default ShadowSpec then gaussian_psf(1.2) reflected blur; no added noise; float composition then one finalRGB8 quantization',
        'primary_metric':'Full-page CER/WER from all predicted detections in reading order against all unchanged reference lines; no dropped false/missing slots or count-based repair',
        'no_clean_ground_truth':True,'fresh_heldout':False,'new_photos':0,'restoration_or_ocr_run_by_preparation':False})
    preview(records)
    # No old artifacts may change while preparing the new study.
    changed=[name for name,digest in files.items() if sha(name)!=digest]
    assert not changed,changed
    write(WORK/'preparation-verification.json',{'record_count':len(records),'real_existing':sum(r['group']=='real_existing' for r in records),
        'synthetic_added_mixed':sum(r['group']=='synthetic_added_mixed' for r in records),'old_inventory_files_unchanged':len(files),
        'manifest_sha256':sha(OUT/'manifest.json'),'immutable_before_sha256':sha(inventory),'no_restoration_or_ocr':True})
    print('Prepared',len(records),'inputs; manifest SHA',sha(OUT/'manifest.json'),flush=True)

def preview(records):
    font_path=Path('/System/Library/Fonts/Supplemental/Arial.ttf')
    font=ImageFont.truetype(str(font_path),18) if font_path.is_file() else ImageFont.load_default(size=18)
    canvas=Image.new('RGB',(1280,1780),'#edf0f4');draw=ImageDraw.Draw(canvas)
    draw.text((15,12),'14 fixed inputs | real11 + synthetic-added-mixed3 | no restoration / OCR',font=font,fill='#203047')
    for i,row in enumerate(records):
        left=(i%4)*320+12;top=(i//4)*430+55
        text=row['sample_id'].replace('charles-','').replace('-added-mixed','\nadded mixed')
        draw.text((left,top),text,font=font,fill='#203047')
        im=Image.open(OUT/row['input']).convert('RGB');im.thumbnail((292,350),Image.Resampling.LANCZOS)
        canvas.paste(im,(left,top+58))
    canvas.save(OUT/'input-preview.png')

if __name__=='__main__':
    main()
