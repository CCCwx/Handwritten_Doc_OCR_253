"""Independent read-only numerical/input audit, with no project/OCR imports.

Call only after the final result is written. This checker uses its own edit
distance and grouping code; it does not call the runner, jiwer or detectors.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import time

import numpy as np
from PIL import Image

BASE = Path('/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an')
REPO = Path('/Users/charleszhng/Documents/Codex/Handwritten_Doc_OCR_253')
WORK = BASE / 'work/geometry-crosspage-v9'
DEFAULT_STUDY = BASE / 'outputs/geometry-crosspage-v9-20261130'
BASELINE = BASE / 'outputs/geometry-crosspage-v8-20261130'
PARENTS = {name:BASELINE for name in ('legacy_real11','extension_real14','mixed3')}
METHODS = ('raw','g','gs','gb','gsb','gbs')
MAIN = {'legacy_real11': (11,4044,726,92), 'extension_real14': (14,6449,1147,127),
        'mixed3': (3,1103,199,25)}
SCORES = ('cer','wer','char_errors','char_count','word_errors','word_count','raw_cer','raw_wer')
PARENT_RESULT_SHA = 'cfb541f059be15275111c278e81c9e417c19da2ea7f22c578bc76116874850b5'
PARENT_POST_SHA = '3b3273e4f1ebf797db5c7aaad833c5a00bfbde5bdfc1f283e234a3a15da18d6b'
PARENT_DELIVERY_SHA = '4575782f98f31ab512d0e4971dea99a6453957c9b8cbe5c31f64d096eeddf0b3'



def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def normalized(text):
    return ' '.join(re.sub(r'[^a-z0-9\s]','',text.lower()).split())


def raw_words(text):
    # Jiwer4's raw word default collapses repeated whitespace, strips ends and
    # splits literal spaces. A single internal tab is deliberately not split.
    return [word for word in re.sub(r'\s\s+',' ',text).strip().split(' ') if word]


def distance(a,b):
    previous=list(range(len(b)+1))
    for i,left in enumerate(a,1):
        current=[i]
        for j,right in enumerate(b,1):
            current.append(min(previous[j]+1,current[-1]+1,previous[j-1]+(left!=right)))
        previous=current
    return previous[-1]


def independent_scores(reference,prediction):
    raw_ref=' '.join(reference);raw_pred=' '.join(prediction)
    ref=normalized(raw_ref);pred=normalized(raw_pred)
    words_ref=ref.split(' ');words_pred=pred.split(' ') if pred else []
    assert ref and words_ref
    chars=distance(ref,pred);words=distance(words_ref,words_pred)
    raw_ref=raw_ref.strip();raw_pred=raw_pred.strip()
    rw=raw_words(raw_ref);pw=raw_words(raw_pred)
    return dict(cer=chars/len(ref),wer=words/len(words_ref),char_errors=chars,char_count=len(ref),
                word_errors=words,word_count=len(words_ref),raw_cer=distance(raw_ref,raw_pred)/len(raw_ref),
                raw_wer=distance(rw,pw)/len(rw))


def equal_scores(actual,expected):
    for name,value in expected.items():
        assert name in actual and math.isclose(actual[name],value,rel_tol=0,abs_tol=1e-12), (name,actual.get(name),value)


def rgb(path):
    with Image.open(path) as im:
        im.verify()
    with Image.open(path) as im:
        return np.asarray(im.convert('RGB')).copy()


def rgb_key(values):
    return hashlib.sha256(str(values.shape).encode()+values.tobytes()).hexdigest()


def array_key(values):
    values=np.ascontiguousarray(values)
    return hashlib.sha256(str(values.shape).encode()+str(values.dtype).encode()+values.tobytes()).hexdigest()


def same_mapping(first,second):
    return first['H_input_to_output']==second['H_input_to_output'] and first['output_shape']==second['output_shape']


def baseline_data():
    review_path=WORK/'baseline-review.json';review=read(review_path)
    assert review['status']=='passed' and review['parent']==str(BASELINE)
    assert sha(BASELINE/'evaluation/results.json')==PARENT_RESULT_SHA==review['full_results_sha256']
    assert sha(BASELINE/'audit/postflight-review.json')==PARENT_POST_SHA==review['independent_post_sha256']
    assert sha(BASELINE/'delivery-verification.json')==PARENT_DELIVERY_SHA==review['delivery_sha256']
    for item in review['explicit_hash_anchors']:assert sha(item['path'])==item['file_sha256']
    delivery=read(BASELINE/'delivery-verification.json');post=read(BASELINE/'audit/postflight-review.json')
    receipt=read(BASELINE/'recognition-attempt-001.json')
    assert post['status']=='passed' and receipt['status']=='completed'
    assert delivery['results_sha256']==post['results_sha256']==receipt['results_sha256']==PARENT_RESULT_SHA
    assert delivery['independent_POST_sha256']==PARENT_POST_SHA
    run=read(BASELINE/'evaluation/run.json')
    frozen=read(BASELINE/'freeze.json')
    assert {k:v for k,v in run.items() if k not in {'ocr','model_files_sha256','cache_source_sha256','torch_threads'}}==frozen['run_before_ocr']
    assert sha(BASELINE/'freeze.json')==post['freeze_sha256']==review['freeze_sha256']
    assert sha(BASELINE/'evaluation/run.json')==review['run_sha256']
    assert sha(BASELINE/'manifest.json')==run['manifest_sha256']==review['manifest_sha256']
    assert sha(BASELINE/'evaluation/plan.json')==run['artifact_sha256']['evaluation/plan.json']==review['plan_sha256']
    assert sha(BASELINE/'evaluation/ocr-cache.json')==review['cache_sha256']
    for name,digest in run['source_sha256'].items():assert sha(BASELINE/'evaluation/frozen-source'/name)==digest
    return {BASELINE:dict(run=run,manifest={r['sample_id']:r for r in read(BASELINE/'manifest.json')['records']},
        records={(r['sample_id'],r['method']):r for r in read(BASELINE/'evaluation/results.json')['records']})},sha(review_path)


def independently_grouped(records,rows):
    by_id={r['sample_id']:r for r in rows}
    selection={name:{r['sample_id'] for r in rows if r['cohort']==name} for name in MAIN}
    selection.update(legacy_five_tilts={sid for sid,r in by_id.items() if r['cohort']=='legacy_real11'
                                       and r['capture_condition'] in ('tilt_medium','tilt_strong')},
        legacy_medium3={sid for sid,r in by_id.items() if r['cohort']=='legacy_real11' and r['capture_condition']=='tilt_medium'},
        extension_clear4={sid for sid,r in by_id.items() if r['cohort']=='extension_real14' and r['capture_condition']=='clear'},
        extension_shadow10={sid for sid,r in by_id.items() if r['cohort']=='extension_real14' and r['capture_condition']!='clear'})
    calculated={}
    for name,ids in selection.items():
        for method in METHODS:
            group=[r for r in records if r['sample_id'] in ids and r['method']==method]
            assert len(group)==len(ids)
            numbers={key:sum(r[key] for r in group) for key in ('char_errors','char_count','word_errors','word_count')}
            calculated[name,method]=dict(subset=name,method=method,captures=len(group),
                physical_pages=len({r['page_id'] for r in group}),**numbers,
                cer=numbers['char_errors']/numbers['char_count'] if numbers['char_count'] else None,
                wer=numbers['word_errors']/numbers['word_count'] if numbers['word_count'] else None,
                reference_lines=sum(len(r['reference']) for r in group),
                detected_lines=sum(len(r['guides_page_xy']) for r in group),
                usable_crops=sum(sum(p is not None for p in r['crop_paths']) for r in group),
                exact_count_captures=sum(len(r['guides_page_xy'])==len(r['reference']) for r in group),
                failures=sum(r['status'] in ('error','no_lines') for r in group),
                better_than_v8=sum(r['char_errors']<r['baseline_metrics']['char_errors'] for r in group),
                same_as_v8=sum(r['char_errors']==r['baseline_metrics']['char_errors'] for r in group),
                worse_than_v8=sum(r['char_errors']>r['baseline_metrics']['char_errors'] for r in group))
    return calculated


def verify(study,output_path):
    started=time.perf_counter()
    parents,anchor_sha=baseline_data()
    freeze=read(study/'freeze.json');run=read(study/'evaluation/run.json')
    assert sha(WORK/'run_study.py')==freeze['runner_sha256']
    assert {k:v for k,v in run.items() if k not in ('ocr','model_files_sha256','cache_source_sha256','torch_threads')}==freeze['run_before_ocr']
    assert sha(study/'manifest.json')==run['manifest_sha256']
    for relative,digest in run['source_sha256'].items():
        assert sha(REPO/relative)==digest and sha(study/'evaluation/frozen-source'/relative)==digest
    for relative,digest in run['config_sha256'].items():assert sha(study/relative)==digest
    for relative,digest in run['artifact_sha256'].items():assert sha(study/relative)==digest,relative
    for parent,data in parents.items():
        previous=data['run']
        locked={name for name in previous['source_sha256'] if name.startswith(('shadow_removal/','deblurring/','framework/'))}
        locked.update(('framework/combination_study.py','framework/contracts.py','framework/io.py',
                       'geometry_correction/api.py','geometry_correction/detection.py','geometry_correction/regions.py',
            'geometry_correction/dense_sampling.py','geometry_correction/docres_study.py',
            'geometry_correction/transforms.py','geometry_correction/line_sampling.py'))
        assert all(run['source_sha256'][name]==previous['source_sha256'][name] for name in locked)
        for name in ('configs/geometry.json','configs/shadow.json','configs/deblur.json','configs/iteration-table.json'):
            assert run['config_sha256'][name]==previous['config_sha256'][name]
    rows=read(study/'manifest.json')['records'];value=read(study/'evaluation/results.json');records=value['records']
    assert len(rows)==28 and len(records)==168 and len({r['sample_id'] for r in rows})==28
    assert len({r['page_id'] for r in rows})==7
    by_id={r['sample_id']:r for r in rows};index={(r['sample_id'],r['method']):r for r in records}
    assert len(index)==168 and set(index)=={(sid,m) for sid in by_id for m in METHODS}
    seed=read(study/'historical-ocr-cache.json');latest_seed=read(PARENTS['extension_real14']/'evaluation/ocr-cache.json')
    old_seed=read(BASELINE/'historical-ocr-cache.json');cache=read(study/'evaluation/ocr-cache.json')
    assert seed==latest_seed and len(seed)==4096 and len(old_seed)==3579
    assert all(seed[k]==v for k,v in old_seed.items()) and all(cache[k]==v for k,v in seed.items())
    crop_keys=set();seen_pages=set();floats={};png_count=0;crop_count=0
    reuse_count=0;failed_records=[]
    for row in rows:
        sid=row['sample_id'];parent=PARENTS[row['cohort']];old=parents[parent]['manifest'][sid]
        assert row['lines']==old['lines'] and row['page_id']==old['page_id']
        assert row['split']=='development' and row['geometry_unseen'] is False
        assert row['fresh_heldout'] is False and row['all_modules_blind_holdout'] is False
        assert row['baseline_geometry']==old['geometry']['v2'] and row['geometry']==old['geometry']
        assert row['input_sha256']==old['input_sha256']==sha(study/row['input'])
        assert sha(row['actual_prepared_input_read_path'])==old['input_sha256']
        pixels=rgb(study/row['input']);input_float=pixels.astype(np.float32)/255.
        baseline_raw=parents[parent]['records'][sid,'raw']
        assert rgb_key(pixels)==baseline_raw['final_rgb_key']
        assert array_key(input_float)==baseline_raw['float_array_sha256']
        baseline_g=parents[parent]['records'][sid,'g']
        assert same_mapping(old['geometry']['v2'],baseline_g['stages'][0]['diagnostics']['frozen_v2_geometry'])
        current_geometry=row['geometry']['v2'];unchanged=same_mapping(current_geometry,old['geometry']['v2'])
        assert unchanged and row['H_same'] is True and row['geometry_reused'] is True
        assert row['geometry_elapsed_ms']==0 and row['geometry_status']==current_geometry['status']
        assert np.asarray(current_geometry['H_input_to_output']).shape==(3,3)
        if row['cohort']=='mixed3':
            source=by_id[row['parent_sample_id']]
            assert source['cohort']=='legacy_real11' and source['capture_condition']=='tilt_medium'
            assert same_mapping(current_geometry,source['geometry']['v2'])
            assert row['geometry_elapsed_ms']==0 and row['geometry_estimation_source']==source['sample_id']
        else:assert row['geometry_estimation_source']==sid and row['geometry_elapsed_ms']>=0
        seen_pages.add(row['page_id'])
        for method in METHODS:
            r=index[sid,method];before=parents[parent]['records'][sid,method]
            assert r['reference']==row['lines'] and r['cohort']==row['cohort'] and r['page_id']==row['page_id']
            assert r['reference_line_count']==len(row['lines'])
            assert r['baseline_study']==str(parent) and r['baseline_method']==method and r['baseline_sample_id']==sid
            assert r['baseline_metrics']=={k:before[k] for k in SCORES} and r['baseline_status']==before['status']
            assert r['expected_count_used'] is False and r['manual_guides_used_for_detection'] is False
            assert r['H_same'] is True and r['restoration_reused'] is True and r['geometry_reused'] is True
            assert r['geometry_elapsed_ms']==0
            n=len(r['guides_page_xy'])
            assert n==r['detected_line_count']==len(r['crop_paths'])==len(r['crop_keys'])==len(r['prediction'])
            assert r['usable_crop_count']==sum(p is not None for p in r['crop_paths'])
            assert all((p is None)==(k is None) for p,k in zip(r['crop_paths'],r['crop_keys']))
            for p,k,pred in zip(r['crop_paths'],r['crop_keys'],r['prediction']):
                if p is None:assert pred=='';continue
                actual=rgb(study/p);assert rgb_key(actual)==k and pred==cache[k]
                crop_keys.add(k);crop_count+=1
            if r['status']=='no_lines':assert n==0 and r['prediction']==[]
            if r['status'] in ('error','no_lines'):failed_records.append(dict(sample_id=sid,method=method,status=r['status'],reference_lines=len(row['lines'])))
            equal_scores(r,independent_scores(row['lines'],r['prediction']))
            if not r.get('final_image_path'):
                assert r['status']=='error';continue
            final=rgb(study/r['final_image_path']);png_count+=1
            assert rgb_key(final)==r['final_rgb_key']
            array=np.load(study/r['float_image_path'],allow_pickle=False)
            assert np.issubdtype(array.dtype,np.floating) and np.isfinite(array).all()
            assert array.min()>=0 and array.max()<=1 and array.shape==final.shape
            assert array_key(array)==r['float_array_sha256']
            np.testing.assert_array_equal(np.rint(array*255).astype(np.uint8),final)
            floats[sid,method]=r['float_array_sha256']
            if method=='raw':
                np.testing.assert_array_equal(final,pixels)
                assert r['stages']==[] and r['float_array_sha256']==array_key(input_float)
            else:
                expected_names={'g':['g'],'gs':['g','s'],'gb':['g','b'],'gsb':['g','s','b'],'gbs':['g','b','s']}[method]
                assert [stage['name'] for stage in r['stages']]==expected_names
                chain=[array_key(input_float)]+[stage['output_array_sha256'] for stage in r['stages']]
                assert [stage['input_array_sha256'] for stage in r['stages']]==chain[:-1]
                assert chain[-1]==r['float_array_sha256']
            if r['restoration_reused']:
                reuse_count+=1;old_run=parents[parent]['run']
                assert r['stages']==before['stages']
                for field in ('final_image_path','float_image_path'):
                    expected=old_run['artifact_sha256'][before[field]]
                    assert sha(study/r[field])==expected
                    assert sha(r['actual_restoration_source_paths'][field])==expected
                    assert r['restoration_source_sha256'][field]==expected
            del array,final
    for sid in by_id:
        for method in ('gs','gb','gsb','gbs'):
            r=index[sid,method]
            if (sid,method) not in floats:continue
            for stage,source in zip(r['stages'],['raw','g','gs' if method=='gsb' else 'gb']):
                assert stage['input_array_sha256']==floats[sid,source]
    assert set(cache)==set(seed)|crop_keys
    assert value['unique_new_ocr_crops_this_invocation']==len(crop_keys-set(seed))
    assert value['unique_cache_crops']==len(cache)
    summaries=independently_grouped(records,rows)
    observed={(r['subset'],r['method']):r for r in value['summary']}
    assert len(observed)==len(value['summary'])==len(summaries)==42 and set(observed)==set(summaries)
    for key,expected in summaries.items():assert observed[key]==expected,(key,observed[key],expected)
    for cohort,counts in MAIN.items():
        for method in METHODS:
            r=observed[cohort,method]
            assert (r['captures'],r['char_count'],r['word_count'],r['reference_lines'])==counts
    expected_changes={sid for sid,row in by_id.items() if not row['H_same']}
    assert set(run['geometry_changed_sample_ids'])==expected_changes
    assert run['restoration_reused_records']==reuse_count==168
    assert run['fresh_restoration_records']==0 and run['geometry_reused_samples']==28
    previous_sources=parents[BASELINE]['run']['source_sha256']
    assert set(previous_sources)<=set(run['source_sha256'])
    changed=sorted(n for n,d in run['source_sha256'].items() if previous_sources.get(n)!=d)
    added=sorted(set(run['source_sha256'])-set(previous_sources))
    assert run['numeric_changed_sources']==changed and run['numeric_added_sources']==added
    latest_run=parents[PARENTS['extension_real14']]['run']
    old_ocr=latest_run['ocr'];expected_ocr=dict(old_ocr,path=freeze['model_path'])
    assert run['ocr']==freeze['expected_ocr']==expected_ocr and run['torch_threads']==4
    assert sha(REPO/'framework/ocr.py')==latest_run['source_sha256']['framework/ocr.py']
    historical=read(study/'historical-run.json');expected_history=json.loads(json.dumps(latest_run));expected_history['ocr']=expected_ocr
    assert historical==expected_history
    model=Path(freeze['model_path'])
    actual_model={str(p.relative_to(model)):sha(p) for p in sorted(model.rglob('*')) if p.is_file()}
    assert len(actual_model)==8 and actual_model==freeze['expected_model_sha256']==latest_run['model_files_sha256']==run['model_files_sha256']
    receipts=list(study.glob('recognition-attempt-*.json'));assert len(receipts)==1
    receipt=read(receipts[0]);assert receipt['status']=='completed'
    assert receipt['actual_model_path']==freeze['model_path'] and receipt['freeze_sha256']==sha(study/'freeze.json')
    assert receipt['results_sha256']==sha(study/'evaluation/results.json') and receipt['new_unique_ocr_crops']==len(crop_keys-set(seed))
    utc_span=(datetime.fromisoformat(receipt['ended_utc'])-datetime.fromisoformat(receipt['started_utc'])).total_seconds()
    assert math.isclose(receipt['utc_span_seconds'],utc_span,rel_tol=0,abs_tol=1e-6)
    assert Path(receipt['actual_torch_path']).is_relative_to('/private/tmp/ece253-crosspage-v7-torch')
    assert Path(receipt['actual_transformers_path']).is_relative_to('/private/tmp/ece253-transformers-identical-y02hocnv/site-packages')
    forbidden=('torch','transformers','jiwer','framework','geometry_correction','deblurring','shadow_removal')
    assert not any(n==prefix or n.startswith(prefix+'.') for n in sys.modules for prefix in forbidden)
    proof=dict(status='passed',checked_utc=datetime.now(timezone.utc).isoformat(),
        independent_verifier_sha256=sha(__file__),scope='Own normalized/raw joined-page Levenshtein DP/grouping, RGB/float/chain/freeze/source/config/model/cache and baseline proof checks; no project numerical/scoring module, jiwer or model imports',
        baseline_review_sha256=anchor_sha,results_sha256=sha(study/'evaluation/results.json'),freeze_sha256=sha(study/'freeze.json'),
        records=168,summary_rows=42,physical_pages=len(seen_pages),all_seven_pages_development=True,
        normalized_and_raw_page_metrics_recomputed=168,frozen_files_fresh_SHA=len(run['artifact_sha256']),
        numerical_sources_fresh_SHA=len(run['source_sha256']),model_files_fresh_SHA=8,
        actual_final_png_float_pairs_checked=png_count,crop_RGB_keys_checked=crop_count,restoration_reused_records=reuse_count,
        geometry_changed_sample_ids=sorted(expected_changes),numeric_changed_sources=changed,numeric_added_sources=added,historical_keys_unchanged=4096,
        new_unique_keys=len(crop_keys-set(seed)),cache_keys=len(cache),failures_retained=failed_records,
        main_summaries=[observed[name,method] for name in MAIN for method in METHODS],
        actual_completed_runner_model_receipts=1,no_new_OCR_or_detection_executed_by_checker=True,
        timing_observation={'recognize_body_perf_seconds':receipt['recognize_body_perf_seconds'],
            'utc_span_seconds':receipt['utc_span_seconds'],
            'internal_loop_perf_seconds':receipt['internal_ocr_loop_and_scoring_seconds'],
            'utc_and_perf_agree':abs(receipt['utc_span_seconds']-receipt['recognize_body_perf_seconds'])<1,
            'discrepancy_cause':'not established','end_to_end_latency_claim':False,'scope':receipt['body_timer_scope']},
        elapsed_seconds=time.perf_counter()-started,
        interpretation='Integrity PASS is not a claim of successful Geometry, complete ink retention or fresh heldout generalization.')
    output_path.parent.mkdir(parents=True,exist_ok=True);output_path.write_text(json.dumps(proof,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({k:v for k,v in proof.items() if k not in ('main_summaries','failures_retained')},indent=2),flush=True)


def self_test():
    assert distance('kitten','sitting')==3 and distance('abc','')==3
    assert distance('abc','XXXXXX')==6
    zero=independent_scores(['Ab c.'],[])
    assert zero['char_errors']==4 and zero['word_errors']==2 and zero['cer']==1
    extra=independent_scores(['a'],['xxxx'])
    assert extra['cer']==4 and extra['char_errors']==4
    assert normalized('  A: 24.60\tI! ')== 'a 2460 i'
    assert raw_words(' a\tb  c ')==['a\tb','c']
    shape=np.array([[[255,0,1]]],np.uint8);assert rgb_key(shape)!=rgb_key(shape[:,:,:2])
    print('Independent self-test passed: DP, empty/extra uncapped scores, normalization and exact raw whitespace; no model loaded')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study',type=Path,default=DEFAULT_STUDY)
    parser.add_argument('--output',type=Path,default=WORK/'postflight-review.json')
    parser.add_argument('--self-test',action='store_true')
    args=parser.parse_args()
    if args.self_test:self_test()
    else:verify(args.study.resolve(),args.output.resolve())
