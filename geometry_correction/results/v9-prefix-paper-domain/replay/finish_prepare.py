"""Finish the interrupted V9 artifact freeze from verified existing files only.

No restoration, detection, extraction, inference or prediction is executed.
Original processing clocks were not committed and remain unknown. Exact-RGB
PNG storage aliases are disclosed separately from encoded-byte identities.
"""
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import time

import numpy as np
from PIL import Image

BASE=Path('/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an')
WORK=BASE/'work/geometry-crosspage-v9'
REPO=Path('/Users/charleszhng/Documents/Codex/Handwritten_Doc_OCR_253')
RUNNER_SHA='1d3717d98ecfea3c3b48a971a72021718e223a305e38aa78cd7d7c25b5a8f0b3'
MODEL=Path('/private/tmp/ece253-crosspage-v7-local-model')
METHODS=('raw','g','gs','gb','gsb','gbs')
EXPECTED={'legacy_real11':(11,4044,726,92),'extension_real14':(14,6449,1147,127),'mixed3':(3,1103,199,25)}


def read(p):return json.loads(Path(p).read_text())
def write(p,v):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def utc():return datetime.now(timezone.utc).isoformat()
def rel(name):
    p=Path(name)
    if p.is_absolute() or '..' in p.parts:raise ValueError('Unsafe artifact path')
    return str(p)
def rgb(p):
    with Image.open(p) as image:image.verify()
    with Image.open(p) as image:return np.asarray(image.convert('RGB')).copy()
def rgb_key(values):return hashlib.sha256(str(values.shape).encode()+values.tobytes()).hexdigest()
def array_key(values):
    values=np.ascontiguousarray(values)
    return hashlib.sha256(str(values.shape).encode()+str(values.dtype).encode()+values.tobytes()).hexdigest()
def policy(path):
    for node in ast.parse(Path(path).read_text()).body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='POLICY_NAME' for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError('POLICY_NAME not found')
def normalized(lines):return ' '.join(re.sub(r'[^a-z0-9\s]','', ' '.join(lines).lower()).split())
def unknown_clocks():
    return dict(prepare_before_freeze_perf_seconds=None,prepare_body_perf_seconds=None,prepare_utc_span_seconds=None,
        reason='Original preparation completed all168 extraction records, then was stopped in artifact hashing before committing its clocks. Recovery timing is separate and is not a replacement.')


def finish(study,copy_proof_path,plan_path,metadata,original_pid):
    study=Path(study).resolve();metadata=Path(metadata).resolve()
    try:os.kill(original_pid,0)
    except ProcessLookupError:pass
    else:raise RuntimeError('Original preparation PID is still present; do not freeze concurrently')
    assert not (study/'evaluation/run.json').exists() and not (study/'freeze.json').exists()
    assert not list(study.glob('recognition-attempt-*.json')) and not (study/'evaluation/results.json').exists()
    started=time.perf_counter();started_utc=utc()
    plan=read(plan_path);proof=read(copy_proof_path);plan_hash=sha(plan_path)
    assert proof['status']=='completed' and proof['destination_study']==str(study)
    assert proof['materialization_plan_sha256']==plan_hash
    inventory=read(metadata/'prepared-inventory.json')
    expected_paths={rel(v['path']) for v in inventory};assert len(expected_paths)==len(inventory)==3091
    planned={rel(v['relative_path']):v for v in plan['files']}
    copied={rel(v['path']):v for v in proof['files']}
    assert len(planned)==len(plan['files'])==len(copied)==len(proof['files'])==3091
    assert set(planned)==set(copied)==expected_paths
    actual_paths={str(p.relative_to(study)) for p in study.rglob('*') if p.is_file()}
    assert actual_paths==expected_paths, 'Unexpected missing/extra files before recovery freeze'
    digests={};pixel_aliases=[]
    for name in sorted(expected_paths):
        item=copied[name];declared=planned[name];p=study/name
        digest=sha(p);assert digest==item['sha256'] and p.stat().st_size==item['bytes'],name
        assert item['materialization_plan_sha256']==plan_hash
        assert item['actual_source'] in (declared['selected_source'],declared['declared_study_source'])
        if declared['expected_sha256'] is not None:assert digest==declared['expected_sha256'],name
        else:assert item['actual_source']==declared['declared_study_source'],name
        if declared['identity_level']=='exact_RGB_shape_alias':
            assert rgb_key(rgb(p))==declared['expected_rgb_key'],name
            pixel_aliases.append(dict(path=name,actual_encoded_sha256=digest,
                reviewed_original_encoded_sha256=declared['reviewed_original_encoded_sha256'],
                expected_rgb_key=declared['expected_rgb_key'],actual_source=item['actual_source']))
        digests[name]=digest
    metadata_proof=read(metadata/'metadata-proof.json')
    assert metadata_proof['status']=='completed'
    for item in metadata_proof['files']:assert digests[rel(item['path'])]==item['sha256']
    historical=read(study/'historical-run.json');provenance=read(study/'baseline-provenance.json')
    assert digests['historical-run.json']==provenance['parent_run_sha256']=='886afabd7a7802b0fcccc021aaec156f7631de0dddd4893b36b3dd3c372d7cf8'
    assert digests['historical-ocr-cache.json']==provenance['parent_cache_sha256']=='af73259361f94630b2e170444cdba53a0ec3eef04b318e450a8b1d9ff8314a61'
    seed=read(study/'historical-ocr-cache.json');assert len(seed)==4096 and all(isinstance(v,str) for v in seed.values())
    parent=Path('/private/tmp/ece253-v9-parent-v8')
    assert sha(parent/'evaluation/run.json')==provenance['parent_run_sha256']
    assert sha(parent/'manifest.json')==provenance['parent_manifest_sha256']
    assert sha(parent/'evaluation/results.json')==provenance['anchored_files_sha256']['evaluation/results.json']
    assert sha(parent/'evaluation/ocr-cache.json')==provenance['parent_cache_sha256']
    assert read(parent/'evaluation/ocr-cache.json')==seed
    old_rows={r['sample_id']:r for r in read(parent/'manifest.json')['records']}
    old_records={(r['sample_id'],r['method']):r for r in read(parent/'evaluation/results.json')['records']}
    assert len(old_rows)==28 and len(old_records)==168
    candidate=read(study/'audit/candidate-source-final.json');sources=candidate['all_source_sha256']
    assert len(sources)==candidate['numerical_source_count']==55
    for name,digest in sources.items():
        assert digests['evaluation/frozen-source/'+name]==digest and sha(REPO/name)==digest,name
    assert set(historical['source_sha256'])<=set(sources)
    changed=sorted(n for n,d in sources.items() if historical['source_sha256'].get(n)!=d)
    added=sorted(set(sources)-set(historical['source_sha256']))
    assert changed==sorted(candidate['changed_or_added_source_sha256']) and added==candidate['added_sources']
    assert all(sources[n]==d==historical['source_sha256'][n] for n,d in provenance['fixed_restoration_dependencies_sha256'].items())
    configs={str(p.relative_to(study)):sha(p) for p in (study/'configs').glob('*.json')}
    assert configs==historical['config_sha256']
    assert {n:importlib.metadata.version(n) for n in historical['dependencies']}==historical['dependencies']
    assert sha(WORK/'run_study.py')==digests['replay/run_study.py']==RUNNER_SHA
    spec=importlib.util.spec_from_file_location('v9_original_runner',WORK/'run_study.py')
    runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
    rows=read(study/'manifest.json')['records'];records=read(study/'evaluation/plan.json')['records']
    runner.check_records(records,rows)
    assert len({r['page_id'] for r in rows})==7 and all('prediction' not in r for r in records)
    by_id={r['sample_id']:r for r in rows};indexed={(r['sample_id'],r['method']):r for r in records}
    for cohort,counts in EXPECTED.items():
        group=[r for r in rows if r['cohort']==cohort]
        assert (len(group),sum(len(normalized(r['lines'])) for r in group),sum(len(normalized(r['lines']).split()) for r in group),sum(len(r['lines']) for r in group))==counts
    arrays={};crop_count=0
    for row in rows:
        sid=row['sample_id'];before_row=old_rows[sid]
        assert row['lines']==before_row['lines'] and row['page_id']==before_row['page_id']
        assert row['input_sha256']==before_row['input_sha256'] and row['geometry']==before_row['geometry']
        pixels=rgb(study/row['input']);input_array=pixels.astype(np.float32)/255.
        assert digests[row['input']]==row['input_sha256'] and row['geometry_reused'] and row['H_same']
        assert runner.same_mapping(row['geometry']['v2'],row['baseline_geometry']) and row['geometry_elapsed_ms']==0
        assert row['geometry']['v2']['config']==read(study/'configs/geometry.json')
        if row['cohort']=='mixed3':assert runner.same_mapping(row['geometry']['v2'],by_id[row['parent_sample_id']]['geometry']['v2'])
        for method in METHODS:
            r=indexed[sid,method];before_record=old_records[sid,method]
            assert r['reference']==before_record['reference']
            assert r['baseline_metrics']=={k:before_record[k] for k in runner.SCORES}
            assert r['stages']==before_record['stages'] and r['stage_elapsed_ms']==before_record['stage_elapsed_ms']
            assert r['float_array_sha256']==before_record['float_array_sha256'] and r['final_rgb_key']==before_record['final_rgb_key']
            directory=Path(r['final_image_path']).parent
            assert read(study/directory/'record.json')==r
            assert r['restoration_reused'] and r['geometry_reused'] and r['H_same']
            for field in ('final_image_path','float_image_path'):
                name=r[field];assert digests[name]==r['restoration_source_sha256'][field]==historical['artifact_sha256'][name]
            values=np.load(study/r['float_image_path'],allow_pickle=False);final=rgb(study/r['final_image_path'])
            assert np.issubdtype(values.dtype,np.floating) and np.isfinite(values).all() and 0<=values.min()<=values.max()<=1
            assert values.shape==final.shape and array_key(values)==r['float_array_sha256']
            np.testing.assert_array_equal(np.rint(values*255).astype(np.uint8),final)
            assert rgb_key(final)==r['final_rgb_key'];arrays[sid,method]=r['float_array_sha256']
            if method=='raw':
                np.testing.assert_array_equal(final,pixels);assert r['stages']==[] and array_key(input_array)==r['float_array_sha256']
            else:
                names={'g':['g'],'gs':['g','s'],'gb':['g','b'],'gsb':['g','s','b'],'gbs':['g','b','s']}[method]
                assert [v['name'] for v in r['stages']]==names
                chain=[array_key(input_array)]+[v['output_array_sha256'] for v in r['stages']]
                assert [v['input_array_sha256'] for v in r['stages']]==chain[:-1] and chain[-1]==r['float_array_sha256']
                assert runner.same_mapping(r['stages'][0]['diagnostics']['frozen_v2_geometry'],row['geometry']['v2'])
            ref=normalized(r['reference']);before=r['baseline_metrics']
            assert before['char_count']==len(ref) and before['word_count']==len(ref.split())
            assert math.isclose(before['cer'],before['char_errors']/before['char_count'],abs_tol=1e-12)
            assert math.isclose(before['wer'],before['word_errors']/before['word_count'],abs_tol=1e-12)
            for name,key in zip(r['crop_paths'],r['crop_keys']):
                if name is not None:assert rgb_key(rgb(study/name))==key;crop_count+=1
            del values,final
    for sid in by_id:
        for method in ('gs','gb','gsb','gbs'):
            r=indexed[sid,method]
            for stage,parent_method in zip(r['stages'],['raw','g','gs' if method=='gsb' else 'gb']):assert stage['input_array_sha256']==arrays[sid,parent_method]
    expected_ocr=provenance['actual_ocr'];assert historical['ocr']==expected_ocr
    model=Path(expected_ocr['path']);assert model.resolve()==MODEL.resolve()
    model_hashes={str(p.relative_to(model)):sha(p) for p in model.rglob('*') if p.is_file()}
    assert len(model_hashes)==8 and model_hashes==historical['model_files_sha256']
    recovery=dict(entrypoint_sha256=sha(__file__),materialization_plan_sha256=sha(plan_path),
        completed_copy_proof_sha256=sha(copy_proof_path),original_pid=original_pid,
        original_prepare_clocks=unknown_clocks(),original_files_verified=3091,records=168,before_records_and_references_exactly_compared=168,
        parent_metadata_storage_alias=str(parent),parent_results_sha256=sha(parent/'evaluation/results.json'),
        actual_crop_RGB_keys_checked=crop_count,fixed_PNG_float_pairs_checked=168,current_and_frozen_source_count=55,
        model_files_freshly_hashed=8,cache_keys=4096,RGB_storage_aliases=pixel_aliases,
        encoding_identity_limit='RGB storage aliases preserve exact decoded RGB shape/bytes. Their compressed PNG payloads are not claimed freshly equal to original S when no original encoded digest was available.',
        no_algorithms_or_OCR_called=True,started_utc=started_utc)
    write(study/'audit/prepare-recovery.json',recovery)
    shutil.copyfile(copy_proof_path,study/'audit/materialization-proof.json')
    shutil.copyfile(plan_path,study/'audit/materialization-plan.json')
    shutil.copyfile(__file__,study/'replay/finish_prepare.py')
    run=dict(manifest_sha256=sha(study/'manifest.json'),source_sha256=sources,config_sha256=configs,
        methods=list(METHODS),dependencies=historical['dependencies'],python=sys.version,
        evaluation_role='All seven pages are seen development data; no fresh heldout claim',
        detector_policy=policy(study/'evaluation/frozen-source/geometry_correction/automatic_lines_v3.py'),
        isolation_policy=policy(study/'evaluation/frozen-source/geometry_correction/connected_lines.py'),
        cleanup_policy=policy(study/'evaluation/frozen-source/geometry_correction/row_cleanup.py'),
        numeric_changed_sources=changed,numeric_added_sources=added,
        pixel_protocol='Exact V8 whole-frame RGB8/H/output/canvas and G/S/B float/PNG controls; ALL168 extraction fresh on actual final pixels',
        timing_scope='All H/restoration timings inherited or zero current work; joint extraction fresh; interrupted original processing total unknown; only recovery validation timed separately; no end-to-end claim',
        prepare_before_freeze_perf_seconds=None,restoration_reused_records=168,fresh_restoration_records=0,
        geometry_changed_sample_ids=[],geometry_reused_samples=28,preparation_recovery=recovery)
    run['artifact_sha256']={}
    for p in study.rglob('*'):
        if p.is_file() and p!=study/'evaluation/run.json':
            name=str(p.relative_to(study));run['artifact_sha256'][name]=digests[name] if name in digests else sha(p)
    write(study/'evaluation/run.json',run)
    freeze=dict(created_utc=utc(),runner_sha256=RUNNER_SHA,model_path=str(model.resolve()),
        expected_model_sha256=model_hashes,expected_ocr=expected_ocr,run_before_ocr=run,
        recovery_entrypoint_sha256=sha(__file__))
    write(study/'freeze.json',freeze)
    runner.verify_frozen(study)
    ended=utc();completion=dict(status='prepared_and_frozen_no_OCR',records=168,crops=crop_count,
        prepare_body_perf_seconds=None,prepare_utc_span_seconds=None,original_prepare_timing=unknown_clocks(),
        recovery_validation_perf_seconds=time.perf_counter()-started,
        recovery_validation_utc_seconds=(datetime.fromisoformat(ended)-datetime.fromisoformat(started_utc)).total_seconds(),
        recovery_started_utc=started_utc,recovery_ended_utc=ended,freeze_sha256=sha(study/'freeze.json'),
        no_algorithms_or_OCR_called=True)
    write(study/'preparation-completion.json',completion);print(json.dumps(completion,indent=2),flush=True)


def self_test():
    assert all(unknown_clocks()[n] is None for n in ['prepare_before_freeze_perf_seconds','prepare_body_perf_seconds','prepare_utc_span_seconds'])
    assert normalized(['A: 24.60','I!'])=='a 2460 i'
    values=np.array([[[2,3,4]]],np.uint8);assert rgb_key(values)!=rgb_key(values[:,:,:2])
    try:rel('../escape')
    except ValueError:pass
    else:raise AssertionError('unsafe path allowed')
    print('Recovery self-test PASS; no study, model or numerical algorithm read/called')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--study',type=Path,default=Path('/private/tmp/ece253-v9-final-study'))
    p.add_argument('--copy-proof',type=Path,default=Path('/private/tmp/ece253-v9-final-materialization-proof.json'))
    p.add_argument('--materialization-plan',type=Path,default=Path('/private/tmp/ece253-v9-materialization-plan.json'))
    p.add_argument('--metadata-dir',type=Path,default=Path('/private/tmp/ece253-v9-recovery-meta'))
    p.add_argument('--original-pid',type=int,default=77109)
    p.add_argument('--self-test',action='store_true')
    a=p.parse_args()
    if a.self_test:self_test()
    else:finish(a.study,a.copy_proof,a.materialization_plan,a.metadata_dir,a.original_pid)
