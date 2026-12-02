"""Seven-page V9 re-extraction regression against the fixed V8 restoration inputs.

No OCR is run by preparation. Every final canvas is re-extracted; processed
pixels are reused only under exact input/H/shape/restoration-code/config checks.
"""
import argparse
import copy
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import shutil
import sys
import time

BASE = Path('/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an')
REPO = Path('/Users/charleszhng/Documents/Codex/Handwritten_Doc_OCR_253')
BASELINE = BASE / 'outputs/geometry-crosspage-v8-20261130'
DEFAULT_STUDY = BASE / 'outputs/geometry-crosspage-v9-20261130'
MODEL = Path('/private/tmp/ece253-crosspage-v7-local-model')
BASELINE_SHA = {
    'evaluation/results.json': 'cfb541f059be15275111c278e81c9e417c19da2ea7f22c578bc76116874850b5',
    'audit/postflight-review.json': '3b3273e4f1ebf797db5c7aaad833c5a00bfbde5bdfc1f283e234a3a15da18d6b',
    'delivery-verification.json': '4575782f98f31ab512d0e4971dea99a6453957c9b8cbe5c31f64d096eeddf0b3'}
METHODS = ('raw', 'g', 'gs', 'gb', 'gsb', 'gbs')
COHORTS = ('legacy_real11', 'extension_real14', 'mixed3')
EXPECTED = {'legacy_real11': (11, 4044, 726, 92),
            'extension_real14': (14, 6449, 1147, 127), 'mixed3': (3, 1103, 199, 25)}
SCORES = ('cer', 'wer', 'char_errors', 'char_count', 'word_errors', 'word_count', 'raw_cer', 'raw_wer')


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    path = Path(path);path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def copy_exact(source, target, expected=None):
    digest = sha(source)
    if expected is not None:assert digest == expected, str(source)
    target = Path(target);target.parent.mkdir(parents=True, exist_ok=True)
    assert not target.exists(), str(target)
    shutil.copyfile(source, target)
    assert sha(target) == digest, str(target)
    return digest


def same_mapping(first, second):
    return (first['H_input_to_output'] == second['H_input_to_output']
            and first['output_shape'] == second['output_shape'])


def storage_metadata(original, model):
    rebound = copy.deepcopy(original)
    rebound['ocr']['path'] = str(model.resolve())
    return rebound


def baseline_data():
    """Validate the immutable V8 result against its completed delivery anchors."""
    for name,digest in BASELINE_SHA.items():assert sha(BASELINE/name)==digest, name
    delivery=read(BASELINE/'delivery-verification.json')
    post=read(BASELINE/'audit/postflight-review.json')
    receipt=read(BASELINE/'recognition-attempt-001.json')
    assert delivery['results_sha256']==post['results_sha256']==receipt['results_sha256']==BASELINE_SHA['evaluation/results.json']
    assert delivery['independent_POST_sha256']==BASELINE_SHA['audit/postflight-review.json']
    assert post['status']=='passed' and receipt['status']=='completed'
    assert post['freeze_sha256']==sha(BASELINE/'freeze.json')
    run=read(BASELINE/'evaluation/run.json')
    frozen=read(BASELINE/'freeze.json')['run_before_ocr']
    assert {k:v for k,v in run.items() if k not in {'ocr','model_files_sha256','cache_source_sha256','torch_threads'}}==frozen
    assert sha(BASELINE/'manifest.json')==run['manifest_sha256']
    assert sha(BASELINE/'evaluation/plan.json')==run['artifact_sha256']['evaluation/plan.json']
    for name,digest in run['source_sha256'].items():assert sha(BASELINE/'evaluation/frozen-source'/name)==digest
    rows=read(BASELINE/'manifest.json')['records']
    records=read(BASELINE/'evaluation/results.json')['records']
    index={(r['sample_id'],r['method']):r for r in records}
    assert len(rows)==28 and len(records)==len(index)==168
    assert len({r['page_id'] for r in rows})==7
    return run,rows,index


def subsets(rows):
    result = [(name, {r['sample_id'] for r in rows if r['cohort'] == name}) for name in COHORTS]
    result += [('legacy_five_tilts', {r['sample_id'] for r in rows if r['cohort'] == 'legacy_real11'
                                   and r['capture_condition'] in {'tilt_medium', 'tilt_strong'}}),
               ('legacy_medium3', {r['sample_id'] for r in rows if r['cohort'] == 'legacy_real11'
                                  and r['capture_condition'] == 'tilt_medium'}),
               ('extension_clear4', {r['sample_id'] for r in rows if r['cohort'] == 'extension_real14'
                                     and r['capture_condition'] == 'clear'}),
               ('extension_shadow10', {r['sample_id'] for r in rows if r['cohort'] == 'extension_real14'
                                       and r['capture_condition'] != 'clear'})]
    return result


def summarize(records, rows):
    output = []
    for name, ids in subsets(rows):
        for method in METHODS:
            group = [r for r in records if r['sample_id'] in ids and r['method'] == method]
            assert len(group) == len(ids)
            counts = {k: sum(r[k] for r in group) for k in ('char_errors', 'char_count', 'word_errors', 'word_count')}
            output.append(dict(subset=name, method=method, captures=len(group),
                physical_pages=len({r['page_id'] for r in group}), **counts,
                cer=counts['char_errors']/counts['char_count'] if counts['char_count'] else None,
                wer=counts['word_errors']/counts['word_count'] if counts['word_count'] else None,
                reference_lines=sum(r['reference_line_count'] for r in group),
                detected_lines=sum(r['detected_line_count'] for r in group),
                usable_crops=sum(r['usable_crop_count'] for r in group),
                exact_count_captures=sum(r['detected_line_count'] == r['reference_line_count'] for r in group),
                failures=sum(r['status'] in {'error', 'no_lines'} for r in group),
                better_than_v8=sum(r['char_errors'] < r['baseline_metrics']['char_errors'] for r in group),
                same_as_v8=sum(r['char_errors'] == r['baseline_metrics']['char_errors'] for r in group),
                worse_than_v8=sum(r['char_errors'] > r['baseline_metrics']['char_errors'] for r in group)))
    return output


def check_records(records, rows):
    by_id = {r['sample_id']: r for r in rows}
    assert len(by_id) == len(rows) == 28
    assert len(records) == 168 and {(r['sample_id'], r['method']) for r in records} == {
        (sid, method) for sid in by_id for method in METHODS}
    for r in records:
        original = by_id[r['sample_id']]
        assert original['split'] == 'development' and original['geometry_unseen'] is False
        assert original['fresh_heldout'] is False and original['all_modules_blind_holdout'] is False
        assert r['page_id'] == original['page_id'] and r['cohort'] == original['cohort']
        assert r['reference'] == original['lines'] and r['reference_line_count'] == len(original['lines'])
        assert r['expected_count_used'] is False and r['manual_guides_used_for_detection'] is False
        n = r['detected_line_count']
        assert n == len(r['guides_page_xy']) == len(r['crop_paths']) == len(r['crop_keys'])
        assert r['usable_crop_count'] == sum(p is not None for p in r['crop_paths'])
        assert all((p is None) == (k is None) for p,k in zip(r['crop_paths'],r['crop_keys']))
        if 'prediction' in r:assert len(r['prediction']) == n


def fixed_ocr(study, model, check_models=True):
    original = read(BASELINE / 'evaluation/run.json')
    expected = storage_metadata(original, model)['ocr']
    assert sha(REPO / 'framework/ocr.py') == original['source_sha256']['framework/ocr.py']
    assert {n: importlib.metadata.version(n) for n in original['dependencies']} == original['dependencies']
    if check_models:
        actual = {str(p.relative_to(model)): sha(p) for p in sorted(model.rglob('*')) if p.is_file()}
        assert actual == original['model_files_sha256'] and len(actual) == 8
    if (study / 'historical-run.json').exists():
        historical = read(study / 'historical-run.json')
        comparison = storage_metadata(original, model)
        assert historical == comparison
    return original, expected


def prepare(study, model):
    assert not (study / 'manifest.json').exists() and not (study / 'evaluation').exists()
    study.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(REPO))
    from framework import combination_study as combo
    from framework.io import read_image, write_image
    started=time.perf_counter();started_utc=utc()
    baseline,old_rows,index=baseline_data()
    _,expected_ocr=fixed_ocr(study,model)
    _,sources=combo._source_files()
    source_hashes={str(p.relative_to(REPO)):sha(p) for p in sources}
    runner_hash=sha(__file__)
    assert set(baseline['source_sha256'])<=set(source_hashes), 'Unexpected numerical source deletion'
    changed_sources=sorted(name for name,digest in source_hashes.items() if baseline['source_sha256'].get(name)!=digest)
    added_sources=sorted(set(source_hashes)-set(baseline['source_sha256']))
    # Restoration is a fixed control; only row/extraction policies may change.
    fixed=[n for n in baseline['source_sha256'] if n.startswith(('shadow_removal/','deblurring/','framework/'))]
    fixed+=['geometry_correction/api.py','geometry_correction/detection.py','geometry_correction/regions.py',
            'geometry_correction/dense_sampling.py','geometry_correction/docres_study.py',
            'geometry_correction/transforms.py','geometry_correction/line_sampling.py']
    for name in set(fixed):assert sha(REPO/name)==baseline['source_sha256'][name],name
    seed=read(BASELINE/'evaluation/ocr-cache.json')
    older=read(BASELINE/'historical-ocr-cache.json')
    assert len(seed)==4096 and len(older)==3579 and all(seed[k]==v for k,v in older.items())
    copy_exact(BASELINE/'evaluation/ocr-cache.json',study/'historical-ocr-cache.json')
    write(study/'historical-run.json',storage_metadata(baseline,model))
    for relative,digest in baseline['config_sha256'].items():copy_exact(BASELINE/relative,study/relative,digest)
    rows=[]
    for old in old_rows:
        sid=old['sample_id'];row=copy.deepcopy(old)
        source=BASELINE/old['input'];target=study/'inputs'/(sid+'.png')
        copy_exact(source,target,old['input_sha256'])
        row.update(input=str(target.relative_to(study)),baseline_study=str(BASELINE),
            baseline_geometry=copy.deepcopy(old['geometry']['v2']),historical_v8_H_same=old['H_same'],
            H_same=True,geometry_reused=True,geometry_elapsed_ms=0,
            baseline_geometry_elapsed_ms=old['geometry_elapsed_ms'],
            geometry_timing_scope='Fixed V8 H/output shape inherited; no new detection/warp preview or detector clock',
            actual_prepared_input_read_path=str(source),preparation_reused=True,
            evaluation_role='seen_development_regression',split='development',geometry_unseen=False,
            fresh_heldout=False,all_modules_blind_holdout=False)
        assert same_mapping(row['geometry']['v2'],old['geometry']['v2'])
        assert row['geometry']['v2']['config']==read(study/'configs/geometry.json')
        rows.append(row)
    write(study/'manifest.json',dict(evaluation_role='Seven seen pages; V9 row/background development regression against fixed V8 restoration',
        methods=list(METHODS),semi_geometry_policy='All V8 H retained; semi-synthetics retain their V8 real-medium-parent mapping; no new geometry estimation',records=rows))
    write(study/'baseline-provenance.json',dict(parent_study=str(BASELINE),
        anchored_files_sha256=BASELINE_SHA,parent_run_sha256=sha(BASELINE/'evaluation/run.json'),
        parent_manifest_sha256=sha(BASELINE/'manifest.json'),parent_plan_sha256=sha(BASELINE/'evaluation/plan.json'),
        parent_cache_sha256=sha(BASELINE/'evaluation/ocr-cache.json'),seed_entries=4096,
        fixed_restoration_dependencies_sha256={name:baseline['source_sha256'][name] for name in sorted(set(fixed))},
        original_ocr=baseline['ocr'],actual_ocr=expected_ocr))
    out=study/'evaluation';out.mkdir()
    for source in sources:copy_exact(source,out/'frozen-source'/source.relative_to(REPO),source_hashes[str(source.relative_to(REPO))])
    copy_exact(__file__,study/'replay/run_study.py',runner_hash)
    records=[]
    for row in rows:
        sid=row['sample_id']
        for method in METHODS:
            prior=index[sid,method];assert prior['reference']==row['lines']
            directory=out/method/sid;directory.mkdir(parents=True)
            r={k:row[k] for k in ('sample_id','page_id','parent_sample_id','group','capture_condition','cohort')}
            r.update(method=method,reference=row['lines'],reference_line_count=len(row['lines']),
                baseline_study=str(BASELINE),baseline_method=method,baseline_sample_id=sid,
                baseline_metrics={k:prior[k] for k in SCORES},baseline_status=prior['status'],
                H_same=True,restoration_reused=True,geometry_reused=True,geometry_status=row['geometry_status'],
                geometry_elapsed_ms=0,geometry_estimation_source=row['geometry_estimation_source'],
                expected_count_used=False,manual_guides_used_for_detection=False,
                guides_page_xy=[],crop_paths=[],crop_keys=[],unavailable_detection_indices=[],
                final_image_path=None,proposal_path=None,status='ok')
            try:
                float_path=directory/'processed-float.npy';final_path=directory/'processed.png';actual_paths={}
                for field,target in (('float_image_path',float_path),('final_image_path',final_path)):
                    relative=prior[field];assert relative in baseline['artifact_sha256']
                    source=BASELINE/relative
                    copy_exact(source,target,baseline['artifact_sha256'][relative]);actual_paths[field]=str(source)
                r.update(stages=copy.deepcopy(prior['stages']),float_array_sha256=prior['float_array_sha256'],
                    restoration_timing_scope='All G/S/B pixels and stage clocks inherited exactly from V8; no current restoration or geometry timing',
                    restoration_source_sha256={field:baseline['artifact_sha256'][prior[field]] for field in ('float_image_path','final_image_path')},
                    actual_restoration_source_paths=actual_paths,float_image_path=str(float_path.relative_to(study)),
                    final_image_path=str(final_path.relative_to(study)),stage_elapsed_ms=prior['stage_elapsed_ms'])
                final=read_image(final_path);r['final_rgb_key']=combo.crop_key(final)
                assert r['final_rgb_key']==prior['final_rgb_key']
                tick=time.perf_counter();extraction=combo.extract_final(final)
                r.update(extraction_elapsed_ms=(time.perf_counter()-tick)*1000,status=extraction['status'],
                    guides_page_xy=extraction['guides'],detector_diagnostics=extraction['detector'],extraction_mode=extraction['extraction_mode'])
                n=len(extraction['guides']);r.update(crop_paths=[None]*n,crop_keys=[None]*n,unavailable_detection_indices=extraction['missing'])
                extraction['overlay'].save(directory/'proposals.png');write(directory/'proposals.json',extraction['detector'])
                r['proposal_path']=str((directory/'proposals.png').relative_to(study))
                if 'isolation' in extraction:
                    write(directory/'isolation.json',extraction['isolation']);extraction['seams'].save(directory/'seams.png')
                if 'isolation_failure' in extraction:r['isolation_failure']=extraction['isolation_failure']
                write(directory/'cleanup.json',extraction['cleanup']);extraction['cleanup_overlay'].save(directory/'cleanup.png')
                r.update(cleanup_path=str((directory/'cleanup.json').relative_to(study)),cleanup_policy=combo.CLEANUP_POLICY)
                for i,crop in enumerate(extraction['crops']):
                    if crop is None or i in extraction['missing']:continue
                    target=directory/f'line-{i+1:02d}.png';write_image(target,crop)
                    r['crop_paths'][i]=str(target.relative_to(study));r['crop_keys'][i]=combo.crop_key(crop)
            except OSError:
                raise
            except combo.FAILURES as exc:
                n=len(r['guides_page_xy']);r.update(status='error',error=str(exc),crop_paths=[None]*n,crop_keys=[None]*n,unavailable_detection_indices=list(range(n)))
            r.update(detected_line_count=len(r['guides_page_xy']),usable_crop_count=sum(p is not None for p in r['crop_paths']))
            records.append(r);write(directory/'record.json',r)
            print(f"prepared {sid} / {method}: {r['detected_line_count']} rows / {r['status']} / reuse=True",flush=True)
    check_records(records,rows);write(out/'plan.json',dict(records=records))
    assert {n:sha(REPO/n) for n in source_hashes}==source_hashes and sha(__file__)==runner_hash
    run=dict(manifest_sha256=sha(study/'manifest.json'),source_sha256=source_hashes,
        config_sha256={str(p.relative_to(study)):sha(p) for p in (study/'configs').glob('*.json')},
        methods=list(METHODS),dependencies=baseline['dependencies'],python=sys.version,
        evaluation_role='All seven pages are seen development data; no fresh heldout claim',
        detector_policy=combo.POLICY_NAME,isolation_policy=combo.ISOLATION_POLICY,cleanup_policy=combo.CLEANUP_POLICY,
        numeric_changed_sources=changed_sources,numeric_added_sources=added_sources,
        pixel_protocol='Exact V8 whole-frame RGB8/H/output/canvas and G/S/B float/PNG controls; ALL168 extraction fresh on actual final pixels',
        timing_scope='All H/restoration timings inherited or zero current work; joint extraction fresh; no end-to-end latency claim',
        prepare_before_freeze_perf_seconds=time.perf_counter()-started,
        restoration_reused_records=168,fresh_restoration_records=0,geometry_changed_sample_ids=[],geometry_reused_samples=28)
    artifacts=[p for p in study.rglob('*') if p.is_file() and p!=out/'run.json']
    run['artifact_sha256']={str(p.relative_to(study)):sha(p) for p in artifacts};write(out/'run.json',run)
    freeze=dict(created_utc=utc(),runner_sha256=runner_hash,model_path=str(model.resolve()),
        expected_model_sha256=baseline['model_files_sha256'],expected_ocr=expected_ocr,run_before_ocr=run)
    write(study/'freeze.json',freeze);verify_frozen(study)
    completed=utc()
    proof=dict(status='prepared_and_frozen_no_OCR',started_utc=started_utc,ended_utc=completed,
        prepare_body_perf_seconds=time.perf_counter()-started,
        utc_span_seconds=(datetime.fromisoformat(completed)-datetime.fromisoformat(started_utc)).total_seconds(),
        timer_scope='After numeric-module imports, through baseline checks, copies, fresh extraction, freeze hashes and freeze verification; excludes process startup/imports',
        records=168,crops=sum(r['usable_crop_count'] for r in records),H_changed=[],
        freeze_sha256=sha(study/'freeze.json'))
    write(study/'preparation-completion.json',proof);print(json.dumps(proof,indent=2),flush=True)


def verify_frozen(study):
    sys.path.insert(0,str(REPO))
    from framework import combination_study as combo
    freeze=read(study/'freeze.json');assert sha(__file__)==freeze['runner_sha256']
    run=read(study/'evaluation/run.json')
    assert {k:v for k,v in run.items() if k not in {'ocr','model_files_sha256','cache_source_sha256','torch_threads'}} == freeze['run_before_ocr']
    combo._check_freeze(study,run)
    rows=read(study/'manifest.json')['records'];check_records(read(study/'evaluation/plan.json')['records'],rows)
    return freeze,rows


def verify_results(study):
    freeze,rows=verify_frozen(study)
    sys.path.insert(0,str(REPO))
    from geometry_correction.line_matching import page_metrics
    value=read(study/'evaluation/results.json');records=value['records'];check_records(records,rows)
    seed=read(study/'historical-ocr-cache.json');cache=read(study/'evaluation/ocr-cache.json')
    keys={k for r in records for k in r['crop_keys'] if k is not None}
    assert len(seed)==4096 and all(cache[k]==v for k,v in seed.items()) and set(cache)==set(seed)|keys
    for r in records:
        assert r['prediction']==[cache[k] if k is not None else '' for k in r['crop_keys']]
        for k,v in page_metrics(r['reference'],r['prediction']).items():assert math.isclose(r[k],v,rel_tol=0,abs_tol=1e-12)
    assert value['summary']==summarize(records,rows) and len(value['summary'])==42
    for cohort,(captures,chars,words,lines) in EXPECTED.items():
        for summary in [r for r in value['summary'] if r['subset']==cohort]:
            assert (summary['captures'],summary['char_count'],summary['word_count'],summary['reference_lines'])==(captures,chars,words,lines)
    baseline,expected=fixed_ocr(study,Path(freeze['model_path']),check_models=True)
    run=read(study/'evaluation/run.json');assert run['ocr']==expected==freeze['expected_ocr']
    assert run['model_files_sha256']==baseline['model_files_sha256']==freeze['expected_model_sha256'] and run['torch_threads']==4
    proof=dict(passed=True,checked_utc=utc(),records=168,summary_rows=42,physical_pages=7,
        all_development_pages=True,new_photos=0,fresh_holdout=False,seed_keys=4096,new_unique_crop_keys=len(keys-set(seed)),
        final_cache_keys=len(cache),failures_retained=sum(r['status'] in {'error','no_lines'} for r in records),
        freeze_sha256=sha(study/'freeze.json'),results_sha256=sha(study/'evaluation/results.json'))
    write(study/'verification.json',proof)
    return proof


def recognize(study,model):
    assert not (study/'evaluation/results.json').exists(), 'Do not overwrite completed results'
    freeze,rows=verify_frozen(study)
    fixed_ocr(study,model,check_models=True);assert str(model.resolve())==freeze['model_path']
    sys.path.insert(0,str(REPO))
    import torch
    import transformers
    from framework import combination_study as combo
    torch.set_num_threads(4)
    assert Path(torch.__file__).resolve().is_relative_to('/private/tmp/ece253-crosspage-v7-torch')
    assert Path(transformers.__file__).resolve().is_relative_to('/private/tmp/ece253-transformers-identical-y02hocnv/site-packages')
    attempts=list(study.glob('recognition-attempt-*.json'));assert not attempts, 'Single final inference launch; inspect failure before any restart'
    receipt=dict(started_utc=utc(),pid=os.getpid(),status='running',runner_sha256=sha(__file__),freeze_sha256=sha(study/'freeze.json'),
        actual_model_path=str(model.resolve()),actual_torch_path=torch.__file__,actual_transformers_path=transformers.__file__,
        execution_env={k:os.environ.get(k) for k in ('PYTHONPATH','PYTHONPYCACHEPREFIX','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS')})
    receipt_path=study/'recognition-attempt-001.json';write(receipt_path,receipt)
    started=time.perf_counter()
    try:
        combo.recognize(study,model)
        value=read(study/'evaluation/results.json')
        if not (study/'evaluation/ocr-cache.json').exists():
            assert value['unique_new_ocr_crops_this_invocation']==0
            write(study/'evaluation/ocr-cache.json',read(study/'historical-ocr-cache.json'))
        value['summary']=summarize(value['records'],rows)
        value['summary_scope']='Three separate main development cohorts; no pooled168 score or fresh holdout claim'
        write(study/'evaluation/results.json',value)
        proof=verify_results(study)
        ended=utc()
        receipt.update(status='completed',ended_utc=ended,recognize_body_perf_seconds=time.perf_counter()-started,
            utc_span_seconds=(datetime.fromisoformat(ended)-datetime.fromisoformat(receipt['started_utc'])).total_seconds(),
            body_timer_scope='After initial freeze/model-file checks and Torch import; includes combo model construction, OCR loop and final verification; excludes process startup/preflight',
            internal_ocr_loop_and_scoring_seconds=value['ocr_elapsed_seconds_this_invocation'],
            internal_timer_scope='Original crop-read/predict/cache-write/page-score loop, excluding model load and initial checks',
            new_unique_ocr_crops=value['unique_new_ocr_crops_this_invocation'],results_sha256=sha(study/'evaluation/results.json'))
        write(receipt_path,receipt);print(json.dumps(proof,indent=2),flush=True)
    except BaseException as exc:
        receipt.update(status='failed',ended_utc=utc(),error=repr(exc));write(receipt_path,receipt);raise


def self_test():
    rows=[dict(sample_id='a',page_id='p1',cohort='legacy_real11',capture_condition='tilt_medium'),
          dict(sample_id='b',page_id='p2',cohort='extension_real14',capture_condition='shadow_hard')]
    records=[dict(sample_id=row['sample_id'],page_id=row['page_id'],cohort=row['cohort'],method=m,
        char_errors=12 if row['sample_id']=='b' else 0,char_count=10,word_errors=3,word_count=2,
        reference_line_count=1,detected_line_count=0 if row['sample_id']=='b' else 1,
        usable_crop_count=0 if row['sample_id']=='b' else 1,status='no_lines' if row['sample_id']=='b' else 'ok',baseline_metrics={'char_errors':0})
        for row in rows for m in METHODS]
    summaries=summarize(records,rows)
    ext=next(r for r in summaries if r['subset']=='extension_real14' and r['method']=='raw')
    assert ext['char_count']==10 and ext['cer']==1.2 and ext['failures']==1 and ext['worse_than_v8']==1
    a={'H_input_to_output':[[1,0,0],[0,1,0],[0,0,1]],'output_shape':[5,6,3]}
    assert same_mapping(a,copy.deepcopy(a))
    b=copy.deepcopy(a);b['output_shape'][0]=6;assert not same_mapping(a,b)
    original={'ocr':{'path':'/old','num_beams':1},'model_files_sha256':{'weight':'fixed'}}
    rebound=storage_metadata(original,Path('/local'))
    assert original['ocr']['path']=='/old' and rebound['ocr']['path']=='/local'
    rebound['ocr']['path']='/old';assert rebound==original
    rebound['ocr']['num_beams']=2;assert original['ocr']['num_beams']==1
    print('self-test passed: cohorts, full failures/uncapped CER, paired counts, exact H/shape reuse, metadata-only storage rebinding; no model loaded')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('prepare','recognize','verify','self-test'))
    parser.add_argument('--study',type=Path,default=DEFAULT_STUDY)
    parser.add_argument('--model',type=Path,default=MODEL)
    args=parser.parse_args();study=args.study.resolve();model=args.model.resolve()
    if args.phase=='prepare':prepare(study,model)
    elif args.phase=='recognize':recognize(study,model)
    elif args.phase=='verify':print(json.dumps(verify_results(study),indent=2))
    else:self_test()


if __name__=='__main__':main()
