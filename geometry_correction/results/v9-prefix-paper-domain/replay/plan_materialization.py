"""Plan exact storage aliases without reading cold study payloads or running code.

Read only ordinary metadata and pre-existing TMP caches. New extraction files use reviewed encoded SHA, or explicitly disclosed exact
RGB+shape storage aliases. This script neither copies nor regenerates outputs. The executor must rehash each selected source when copying.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image

BASE=Path('/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an')
SOURCE=BASE/'outputs/geometry-crosspage-v9-20261130'
CACHES=(Path('/private/tmp/ece253-v9-ordinary-study'),
        Path('/private/tmp/ece253-raw-prefix-inference-20261129-5p_vgtoe'),
        Path('/private/tmp/ece253-crosspage-v7-restoration-cache'))


def read(path):return json.loads(Path(path).read_text())
def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def relative(value):
    p=Path(value)
    if p.is_absolute() or '..' in p.parts:raise ValueError('Expected a study-relative path')
    return str(p)


def choose_alias(rel,digest,inverse,caches,hash_cache):
    """Only exact encoded file SHA qualifies; missing/mismatched candidates abstain."""
    names=[rel]+[name for name in inverse[digest] if name!=rel]
    for name in names:
        for root in caches:
            candidate=root/name
            if not candidate.is_file():continue
            actual=candidate.resolve()
            if actual not in hash_cache:hash_cache[actual]=(sha(actual),actual.stat().st_size)
            if hash_cache[actual][0]==digest:return candidate
    return None


def crop_key(path):
    with Image.open(path) as image:image.verify()
    with Image.open(path) as image:values=np.asarray(image.convert('RGB'))
    return hashlib.sha256(str(values.shape).encode()+values.tobytes()).hexdigest()


def choose_pixel_alias(rel,key,inverse,caches,hash_cache,pixel_cache):
    for name in [rel]+[n for n in inverse[key] if n!=rel]:
        for root in caches:
            path=root/name
            if not path.is_file():continue
            actual=path.resolve()
            try:
                if actual not in pixel_cache:pixel_cache[actual]=crop_key(actual)
            except (OSError,ValueError,SyntaxError):continue
            if pixel_cache[actual]==key:
                if actual not in hash_cache:hash_cache[actual]=(sha(actual),actual.stat().st_size)
                return path
    return None



def plan(metadata,inventory,output,source=SOURCE,caches=CACHES):
    metadata=Path(metadata).resolve();source=Path(source).resolve()
    rows=read(metadata/'manifest.json')['records'];records=read(metadata/'evaluation/plan.json')['records']
    historical=read(metadata/'historical-run.json')
    provenance=read(metadata/'baseline-provenance.json')
    metadata_proof=read(metadata/'metadata-proof.json');assert metadata_proof['status']=='completed'
    for item in metadata_proof['files']:
        assert sha(metadata/relative(item['path']))==item['sha256']
        assert (metadata/relative(item['path'])).stat().st_size==item['bytes']
    assert sha(metadata/'historical-run.json')==provenance['parent_run_sha256']
    assert sha(metadata/'historical-ocr-cache.json')==provenance['parent_cache_sha256']
    assert len(rows)==28 and len(records)==168
    indexed={r['sample_id']:r for r in rows};assert len(indexed)==28
    expected={};kinds={};rgb_expected={}
    for row in rows:
        rel=relative(row['input']);expected[rel]=row['input_sha256'];kinds[rel]='fixed_prepared_input'
    for r in records:
        assert r['reference']==indexed[r['sample_id']]['lines']
        assert r['restoration_reused'] and r['H_same']
        for field in ('final_image_path','float_image_path'):
            rel=relative(r[field]);digest=r['restoration_source_sha256'][field]
            assert digest==historical['artifact_sha256'][rel]
            expected[rel]=digest;kinds[rel]='fixed_restoration'
    # Fresh visual-audit digests bind encoded new PNG/record payloads when available.
    legacy=read(metadata/'main-legacy-visual-review.json')
    extension_review=read(metadata/'main-extension-visual-review.json')
    extension_path=metadata/'extension-inventory.json'
    if not extension_path.exists():extension_path=metadata/'main-extension-inventory.json'
    extension=read(extension_path)
    assert sha(extension_path)==extension_review['inventory']['sha256']
    assert extension['manifest_sha256']==sha(metadata/'manifest.json') and len(extension['records'])==84
    def bind(name,digest,kind):
        name=relative(name)
        if name in expected:assert expected[name]==digest
        expected[name]=digest;kinds[name]=kind
    for record in legacy['changed_records']:
        bind('evaluation/'+record['method']+'/'+record['sample_id']+'/record.json',record['record_sha256'],'reviewed_record')
        for rel,digest in record['actual_crop_png_sha256'].items():bind(rel,digest,'crop')
    for record in legacy['unchanged_record_sequences']:
        bind('evaluation/'+record['method']+'/'+record['sample_id']+'/record.json',record['record_sha256'],'reviewed_record')
    for record in extension['records']:
        folder='evaluation/'+record['method']+'/'+record['sample_id']+'/'
        bind(folder+'record.json',record['record_sha256'],'reviewed_record')
        bind(folder+'proposals.png',record['proposals_sha256'],'reviewed_proposals')
        for item in record['crop_proof']:
            rel=str(Path(item['path']).relative_to(source))
            bind(rel,item['png_sha256'],'crop')
    for record in records:
        for rel,key in zip(record['crop_paths'],record['crop_keys']):
            if rel is not None:
                rgb_expected[relative(rel)]=key
                kinds.setdefault(rel,'crop')
    inverse=defaultdict(list);pixel_inverse=defaultdict(list)
    for rel,digest in expected.items():inverse[digest].append(rel)
    for rel,key in rgb_expected.items():pixel_inverse[key].append(rel)
    values=read(inventory)
    if isinstance(values,dict):values=values['files']
    files=[relative(v if isinstance(v,str) else v['path']) for v in values]
    assert len(files)==len(set(files)) and set(expected)<=set(files)
    assert 'evaluation/run.json' not in files and 'freeze.json' not in files
    assert all(p in files for p in ['manifest.json','evaluation/plan.json','historical-run.json','historical-ocr-cache.json'])
    hash_cache={};pixel_cache={};entries=[]
    metadata_names=['manifest.json','evaluation/plan.json','historical-run.json','historical-ocr-cache.json','baseline-provenance.json']
    for rel in files:
        chosen=None;digest=expected.get(rel);original_digest=digest;identity='original_bytes';kind=kinds.get(rel,'current_extraction_or_metadata')
        if digest is not None:chosen=choose_alias(rel,digest,inverse,caches,hash_cache)
        if chosen is not None:identity='encoded_SHA_equal'
        if chosen is None and rel in rgb_expected:
            chosen=choose_pixel_alias(rel,rgb_expected[rel],pixel_inverse,caches,hash_cache,pixel_cache)
            if chosen is not None:
                digest=hash_cache[chosen.resolve()][0];identity='exact_RGB_shape_alias'
                kind='crop_pixel_alias'
        # These exact copies must be accompanied by the root's source→metadata
        # SHA proof; the final mirror verifier rebinds them to that same proof.
        if chosen is None and rel in metadata_names and (metadata/rel).is_file():
            chosen=metadata/rel;digest=sha(chosen);kind='provided_metadata_copy';identity='provided_source_SHA_copy'
        entries.append(dict(relative_path=rel,declared_study_source=str(source/rel),
            selected_source=str(chosen if chosen is not None else source/rel),
            source_kind=('verified_TMP_'+kind if chosen is not None else kind),
            expected_sha256=digest,reviewed_original_encoded_sha256=original_digest,expected_rgb_key=rgb_expected.get(rel),
            identity_level=identity,original_study_read_required=chosen is None))
    counts=Counter(e['source_kind'] for e in entries)
    proof=dict(status='planned_not_materialized',created_utc=datetime.now(timezone.utc).isoformat(),
        source_study=str(source),metadata_directory=str(metadata),metadata_sha256={p:sha(metadata/p) for p in metadata_names},
        inventory_sha256=sha(inventory),file_count=len(entries),
        aliases_selected=sum(not e['original_study_read_required'] for e in entries),
        original_study_reads=sum(e['original_study_read_required'] for e in entries),
        source_kind_counts=dict(counts),TMP_candidate_files_freshly_hashed=len(hash_cache),exact_RGB_shape_aliases=sum(e['identity_level']=='exact_RGB_shape_alias' for e in entries),
        original_encoded_payload_identity_not_claimed_for_RGB_aliases=True,
        TMP_candidate_bytes_read=sum(v[1] for v in hash_cache.values()),
        no_original_study_payloads_read=True,no_algorithms_or_OCR_called=True,
        executor_rule='Rehash actual selected bytes; require expected SHA for selected payload; RGB aliases were freshly decoded against plan key and must be verified again by finish; otherwise actual source is original study. Preserve PNG encoded differences in disclosure; no image regeneration',
        review_sha256={'legacy':sha(metadata/'main-legacy-visual-review.json'),'extension':sha(extension_path)},
        files=entries)
    write(output,proof)
    print(json.dumps({k:v for k,v in proof.items() if k!='files'},indent=2),flush=True)


def self_test():
    with tempfile.TemporaryDirectory(prefix='ece253-v9-alias-selftest-') as folder:
        root=Path(folder);(root/'a').write_bytes(b'fixed bytes')
        digest=sha(root/'a');cache={}
        assert choose_alias('missing',digest,{digest:['a']},[root],cache)==root/'a'
        assert choose_alias('a','0'*64,{'0'*64:['a']},[root],{}) is None
        try:relative('../outside')
        except ValueError:pass
        else:raise AssertionError('unsafe path accepted')
    print('materialization planner self-test PASS; no study or model read')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--metadata-dir',type=Path)
    p.add_argument('--inventory',type=Path)
    p.add_argument('--output',type=Path,default=BASE/'work/geometry-crosspage-v9/materialization-plan.json')
    p.add_argument('--self-test',action='store_true')
    a=p.parse_args()
    if a.self_test:self_test()
    else:
        assert a.metadata_dir and a.inventory
        plan(a.metadata_dir,a.inventory,a.output)
