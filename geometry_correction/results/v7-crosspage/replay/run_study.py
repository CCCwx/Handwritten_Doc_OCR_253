"""Frozen V7 six-branch cross-page runner; never tunes algorithms or uses GT ROIs.

Run from the repository with its existing Python/environment:
  .venv/bin/python /absolute/path/run_study.py prepare
  .venv/bin/python /absolute/path/run_study.py recognize
  .venv/bin/python /absolute/path/run_study.py verify
The self-test uses only standard-library synthetic records and loads no models.
"""
import argparse
import copy
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import sys
import shutil
import time

BASE = Path('/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an')
REPO = Path('/Users/charleszhng/Documents/Codex/Handwritten_Doc_OCR_253')
V7 = BASE / 'outputs/pipeline-v7-raw-prefix-20261129'
DEFAULT_STUDY = BASE / 'outputs/geometry-crosspage-v7-20261129'
MODEL = REPO / 'weights/trocr'
METHODS = ('raw', 'g', 'gs', 'gb', 'gsb', 'gbs')
PAGES = {'writer1-p06', 'writer1-p07', 'writer1-p08', 'writer1-p09'}
GEOMETRY_CONFIG = dict(method='confidence_guided', aspect_ratio=None, output_long_side=1280,
                       detection_max_side=800, confidence_threshold=.78,
                       min_edge_support=.65, min_area_fraction=.12, fallback=True, on_failure='skip')


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def reference_digest(rows):
    value = [(r['sample_id'], r['page_id'], r['lines']) for r in rows]
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def bucket(row):
    value = row['capture_condition']
    if value == 'clear':
        return 'clear'
    if value.startswith('shadow'):
        return 'shadow'
    raise ValueError(f'Unsupported capture condition: {value}')


def metadata_at_storage_path(original, model):
    rebound = copy.deepcopy(original)
    rebound['ocr']['path'] = str(model)
    return rebound


def load_rows(study):
    rows = read(study / 'manifest.json')['records']
    assert len(rows) == 14 and len({r['sample_id'] for r in rows}) == 14
    assert {r['page_id'] for r in rows} == PAGES
    assert Counter(r['page_id'] for r in rows) == {'writer1-p06': 3, 'writer1-p07': 3, 'writer1-p08': 4, 'writer1-p09': 4}
    assert Counter(bucket(r) for r in rows) == {'clear': 4, 'shadow': 10}
    assert len({r['input'] for r in rows}) == len({r['input_sha256'] for r in rows}) == 14
    for page in PAGES:
        captures = [r for r in rows if r['page_id'] == page]
        assert sum(bucket(r) == 'clear' for r in captures) == 1
        assert all(r['lines'] == captures[0]['lines'] for r in captures)
    for r in rows:
        assert isinstance(r['lines'], list) and r['lines'] and all(isinstance(s, str) and s.strip() for s in r['lines'])
        assert r['historical_shadow_split'] == ('tuning' if r['page_id'] in {'writer1-p06', 'writer1-p07'} else 'test')
        assert r['geometry_unseen'] is True and r['all_modules_blind_holdout'] is False
        assert r['legacy_source_crop_used'] is False and r['manual_guides_used'] is False and r['expected_count_used'] is False
        assert r['transcript_verified'] is True
        assert sha(study / r['input']) == r['input_sha256']
        geometry = r['geometry']['v2']
        assert geometry['config'] == GEOMETRY_CONFIG
        assert geometry['status'] in {'rectified', 'skipped'}
        assert len(geometry['H_input_to_output']) == 3
        assert all(len(a) == 3 and all(math.isfinite(float(v)) for v in a) for a in geometry['H_input_to_output'])
        elapsed = r['v2_map_estimation_elapsed_ms']
        assert isinstance(elapsed, (int, float)) and math.isfinite(elapsed) and elapsed >= 0
        assert 'parent_sample_id' in r and 'group' in r
    return rows


def fixed_identity(study, model, check_models=False):
    baseline = read(V7 / 'evaluation/run.json')
    for name, digest in baseline['source_sha256'].items():
        assert sha(REPO / name) == digest, f'V7 numerical source changed: {name}'
    assert len(baseline['source_sha256']) == 54
    assert {name: importlib.metadata.version(name) for name in baseline['dependencies']} == baseline['dependencies']
    for name, digest in baseline['config_sha256'].items():
        assert sha(study / name) == digest, f'V7 S/B config changed: {name}'
    expected_ocr = dict(baseline['ocr'], path=str(model.resolve()))
    assert read(study / 'historical-run.json')['ocr'] == expected_ocr
    assert read(study / 'historical-run.json')['model_files_sha256'] == baseline['model_files_sha256']
    if model.resolve() != MODEL.resolve():
        original_path = study / 'historical-run.original-v7.json'
        original = read(original_path)
        assert sha(original_path) == sha(V7 / 'evaluation/run.json')
        expected = metadata_at_storage_path(original, model.resolve())
        assert read(study / 'historical-run.json') == expected
        binding = read(study / 'model-storage-rebinding.json')
        assert binding['changed_fields'] == ['ocr.path']
        assert binding['original_historical_run_sha256'] == sha(original_path)
        assert binding['rebound_historical_run_sha256'] == sha(study / 'historical-run.json')
        assert binding['actual_model_path'] == str(model.resolve())
        assert binding['model_files_sha256'] == baseline['model_files_sha256']
    assert sha(study / 'historical-ocr-cache.json') == sha(V7 / 'evaluation/ocr-cache.json')
    assert len(read(study / 'historical-ocr-cache.json')) == 3078
    if check_models:
        actual = {str(p.relative_to(model)): sha(p) for p in sorted(model.rglob('*')) if p.is_file()}
        assert actual == baseline['model_files_sha256'] and len(actual) == 8
    return baseline


def rebind_model_storage(study, model):
    """Expose actual storage in metadata; compatible cache still requires all8 bytes."""
    if model.resolve() == MODEL.resolve():
        return
    assert not (study / 'crosspage-freeze.json').exists()
    baseline = read(V7 / 'evaluation/run.json')
    recovery = read(study / 'model-storage-recovery.json')
    assert Path(recovery['actual_local_model_path']).resolve() == model.resolve()
    actual = {str(p.relative_to(model)): sha(p) for p in sorted(model.rglob('*')) if p.is_file()}
    assert actual == baseline['model_files_sha256'] and len(actual) == 8
    original_path = study / 'historical-run.original-v7.json'
    if not original_path.exists():
        assert sha(study / 'historical-run.json') == sha(V7 / 'evaluation/run.json')
        shutil.copyfile(study / 'historical-run.json', original_path)
    assert sha(original_path) == sha(V7 / 'evaluation/run.json')
    original = read(original_path);rebound = metadata_at_storage_path(original, model.resolve())
    current = read(study / 'historical-run.json')
    assert current == original or current == rebound
    write(study / 'historical-run.json', rebound)
    write(study / 'model-storage-rebinding.json', dict(created_utc=utc(),
          original_model_path=baseline['ocr']['path'], actual_model_path=str(model.resolve()),
          changed_fields=['ocr.path'], original_historical_run_sha256=sha(original_path),
          rebound_historical_run_sha256=sha(study / 'historical-run.json'),
          model_files_sha256=actual,
          actual_file_read_paths={str(p.relative_to(model)): str(p.resolve()) for p in sorted(model.rglob('*')) if p.is_file()},
          historical_cache_sha256=sha(study / 'historical-ocr-cache.json'),
          reason='Byte-identical local storage replaces an I/O-blocked dataless read; no weight/code/decoder/GT/crop change. Actual model path is reported, not disguised.',
          recovery_receipt_sha256=sha(study / 'model-storage-recovery.json')))


def check_records(records, rows):
    by_id = {r['sample_id']: r for r in rows}
    expected = {(m, sid) for m in METHODS for sid in by_id}
    assert len(records) == len(expected) == 84
    assert {(r['method'], r['sample_id']) for r in records} == expected
    for r in records:
        truth = by_id[r['sample_id']]
        assert r['page_id'] == truth['page_id'] and r['reference'] == truth['lines']
        assert r['reference_line_count'] == len(truth['lines'])
        assert r['expected_count_used'] is False and r['manual_guides_used_for_detection'] is False
        n = r['detected_line_count']
        assert n == len(r['guides_page_xy']) == len(r['crop_paths']) == len(r['crop_keys'])
        assert r['usable_crop_count'] == sum(p is not None for p in r['crop_paths'])
        assert all((p is None) == (k is None) for p, k in zip(r['crop_paths'], r['crop_keys']))
        if 'prediction' in r:
            assert len(r['prediction']) == n
            assert all(r['prediction'][i] == '' for i, key in enumerate(r['crop_keys']) if key is None)


def summaries(records, rows):
    """Nine declared subsets x six methods; captures never count as new pages."""
    by_id = {r['sample_id']: r for r in rows}
    subsets = [('all14', lambda r: True), ('clear4', lambda r: bucket(r) == 'clear'),
               ('shadow10', lambda r: bucket(r) == 'shadow')]
    subsets += [(f'page:{p}', lambda r, p=p: r['page_id'] == p) for p in sorted({r['page_id'] for r in rows})]
    subsets += [(f'historical_shadow_split:{s}', lambda r, s=s: r['historical_shadow_split'] == s) for s in ('tuning', 'test')]
    output = []
    for name, select in subsets:
        ids = {sid for sid, r in by_id.items() if select(r)}
        for method in METHODS:
            group = [r for r in records if r['method'] == method and r['sample_id'] in ids]
            assert len(group) == len(ids)
            totals = {k: sum(r[k] for r in group) for k in ('char_errors', 'char_count', 'word_errors', 'word_count')}
            output.append(dict(subset=name, method=method, captures=len(group), independent_pages=len({r['page_id'] for r in group}),
                               **totals, cer=totals['char_errors']/totals['char_count'] if totals['char_count'] else None,
                               wer=totals['word_errors']/totals['word_count'] if totals['word_count'] else None,
                               reference_lines=sum(r['reference_line_count'] for r in group),
                               detected_lines=sum(r['detected_line_count'] for r in group),
                               usable_crops=sum(r['usable_crop_count'] for r in group),
                               failures=sum(r['status'] in {'error', 'no_lines'} for r in group),
                               geometry_rectified=sum(by_id[r['sample_id']]['geometry']['v2']['status'] == 'rectified' for r in group),
                               geometry_skipped=sum(by_id[r['sample_id']]['geometry']['v2']['status'] == 'skipped' for r in group)))
    return output


def paired_raw_g(records):
    by_id = {}
    for r in records:
        by_id.setdefault(r['sample_id'], {})[r['method']] = r
    pairs = [dict(sample_id=sid, page_id=arms['raw']['page_id'], raw_char_errors=arms['raw']['char_errors'],
                  g_char_errors=arms['g']['char_errors'], delta_char_errors=arms['g']['char_errors']-arms['raw']['char_errors'])
             for sid, arms in sorted(by_id.items())]
    return dict(primary_comparison='raw versus G, both using exactly frozen V7 row extraction/OCR', captures=len(pairs),
                better=sum(r['delta_char_errors'] < 0 for r in pairs), same=sum(r['delta_char_errors'] == 0 for r in pairs),
                worse=sum(r['delta_char_errors'] > 0 for r in pairs), records=pairs)


def verify_frozen(study):
    freeze = read(study / 'crosspage-freeze.json')
    assert sha(Path(__file__)) == freeze['runner_sha256']
    for name, digest in freeze['files_sha256'].items():
        assert sha(study / name) == digest, f'Frozen file changed: {name}'
    rows = load_rows(study)
    assert reference_digest(rows) == freeze['reference_sha256']
    fixed_identity(study, Path(freeze['model_path']))
    run = read(study / 'evaluation/run.json')
    original = freeze['pre_ocr_run']
    assert {k: v for k, v in run.items() if k not in {'ocr', 'model_files_sha256', 'cache_source_sha256', 'torch_threads'}} == original
    check_records(read(study / 'evaluation/plan.json')['records'], rows)
    return freeze, rows


def prepare(study, model):
    rows = load_rows(study)
    rebind_model_storage(study, model)
    fixed_identity(study, model)
    sys.path.insert(0, str(REPO))
    from framework import combination_study as combo
    started = time.perf_counter()
    records = combo.build(study)  # New full-frame H in manifest; no restoration reuse.
    prepare_seconds = time.perf_counter()-started
    complete_preparation(study, model, rows, records, prepare_seconds)


def finish_prepare(study, model):
    """Verify/reuse the completed build; no call to build/restoration/extraction."""
    assert not (study / 'crosspage-freeze.json').exists()
    assert not (study / 'evaluation/results.json').exists() and not (study / 'evaluation/ocr-cache.json').exists()
    assert not list(study.glob('recognition-attempt-*.json'))
    recovery = read(study / 'model-storage-recovery.json')
    run_path = study / 'evaluation/run.json';plan_path = study / 'evaluation/plan.json'
    assert sha(run_path) == recovery['preserved_pre_recovery_run_sha256']
    assert sha(plan_path) == recovery['preserved_pre_recovery_plan_sha256']
    rows = load_rows(study);run = read(run_path)
    sys.path.insert(0, str(REPO))
    from framework import combination_study as combo
    combo._check_freeze(study, run)
    records = read(plan_path)['records'];check_records(records, rows)
    assert sum(r['usable_crop_count'] for r in records) == 594
    preserved = study / 'pre-recovery-run.json'
    if preserved.exists():assert sha(preserved) == sha(run_path)
    else:shutil.copyfile(run_path, preserved)
    write(study / 'preparation-storage-continuation.json', dict(created_utc=utc(),
          original_run_sha256=sha(run_path), original_plan_sha256=sha(plan_path),
          artifact_sha256=run['artifact_sha256'], records=84, saved_crops=594,
          restoration_or_extraction_rerun=False, new_OCR_started=False,
          prior_attempt='Original b02 prepare completed build and blocked during original model identity hashing; terminated by root with exit143',
          build_wall_time_recovered=False))
    rebind_model_storage(study, model)
    complete_preparation(study, model, rows, records, None)


def complete_preparation(study, model, rows, records, prepare_seconds):
    check_records(records, rows)
    baseline = fixed_identity(study, model, check_models=True)
    run_path = study / 'evaluation/run.json'
    run = read(run_path)
    assert run['source_sha256'] == baseline['source_sha256']
    old_run_sha = sha(run_path)
    run.update(evaluation_role='Fixed V7 cross-page Geometry validation:4 existing pages not used for Geometry development; p06/p07 were historical S tuning and p08/p09 historical S test, not all-module holdout',
               pixel_protocol='EXIF RGB whole-frame maxside1280 bicubic; new frozen automatic V2 H; original common dense cubic/white render; fresh six-branch S/B; final PNG -> exact V7 extraction. No GT corners/ROI/count or native body sampler.',
               sampling_warning='No native ROI or native-density resampling; V7 source slicing may narrow OCR inputs and change relative text scale.',
               timing_scope='Fresh cached-prefix restoration stage clocks. G common-field/render excludes prior map estimation. Extraction combines automatic detection/isolation/cleanup/framing/overlays. No end-to-end or isolated-cleanup latency claim.',
               crosspage_summary_policy='all14, clear4, shadow10, each physical page, historical_shadow_split; primary raw versus G; all six branches retained',
               new_geometry_used_for_tuning=False, restoration_reuse=None)
    write(run_path, run)
    by_key = {(r['method'], r['sample_id']): r for r in records}
    timing = []
    for row in rows:
        stages = by_key['g', row['sample_id']]['stages']
        render_ms = stages[0]['elapsed_ms'] if stages else None
        timing.append(dict(sample_id=row['sample_id'], geometry_status=row['geometry']['v2']['status'],
                           map_estimation_ms=row['v2_map_estimation_elapsed_ms'],
                           map_estimation_scope='GeometryModule detection, transform estimation and its discarded skimage preview warp; preview pixels never enter actual branches',
                           common_g_field_render_ms=render_ms,
                           map_estimation_plus_common_render_ms=row['v2_map_estimation_elapsed_ms']+render_ms if render_ms is not None else None,
                           extraction_ms={m: by_key[m, row['sample_id']].get('extraction_elapsed_ms') for m in METHODS}))
    write(study / 'prepare-timing.json', dict(prepare_wall_seconds_excluding_root_map_estimation=prepare_seconds, records=timing,
                                             missing_build_wall_reason='Original build wall was not persisted before the storage-read interruption; no build was repeated' if prepare_seconds is None else None,
                                             warning='Cached G/S/B prefix clocks repeat in descendants; never sum all six branch clocks as actual total work.'))
    write(study / 'prepare-metadata-clarification.json', dict(old_run_sha256=old_run_sha, new_run_sha256=sha(run_path),
          reason='Replace legacy g01–03 dataset/group/timing prose before recognition; no algorithm/output/reference change.'))
    files = dict(run['artifact_sha256'])
    for name in ('manifest.json', 'historical-run.json', 'historical-ocr-cache.json', 'prepare-timing.json', 'prepare-metadata-clarification.json'):
        files[name] = sha(study / name)
    for name in ('historical-run.original-v7.json', 'model-storage-rebinding.json', 'model-storage-recovery.json',
                 'pre-recovery-run.json', 'preparation-storage-continuation.json'):
        if (study / name).exists():files[name] = sha(study / name)
    for folder in ('configs', 'geometry'):
        files.update({str(p.relative_to(study)): sha(p) for p in (study / folder).rglob('*') if p.is_file()})
    if (study / 'protocol.json').exists():files['protocol.json'] = sha(study / 'protocol.json')
    freeze = dict(created_utc=utc(), runner_sha256=sha(Path(__file__)), v7_run_sha256=sha(V7 / 'evaluation/run.json'),
                  model_path=str(model.resolve()), original_model_path=baseline['ocr']['path'],
                  expected_model_sha256=baseline['model_files_sha256'], expected_ocr=dict(baseline['ocr'], path=str(model.resolve())),
                  reference_sha256=reference_digest(rows), pre_ocr_run=run, files_sha256=files,
                  role='Inputs/GT/automatic outputs frozen before cross-page OCR; existing V7 was OCR-informed on different physical Geometry pages. No tuning on these results.',
                  independent_pages=4, captures=14, records=84, manual_hints_used_for_inference=False)
    assert not (study / 'crosspage-freeze.json').exists()
    assert not (study / 'evaluation/results.json').exists() and not (study / 'evaluation/ocr-cache.json').exists()
    write(study / 'crosspage-freeze.json', freeze)
    verify_frozen(study)
    print(json.dumps(dict(status='prepared_and_frozen_no_OCR', records=84, crops=sum(r['usable_crop_count'] for r in records),
                          freeze_sha256=sha(study / 'crosspage-freeze.json')), indent=2))


def verify_results(study):
    freeze, rows = verify_frozen(study)
    sys.path.insert(0, str(REPO))
    from geometry_correction.line_matching import page_metrics
    value = read(study / 'evaluation/results.json')
    records = value['records'];check_records(records, rows)
    historical = read(study / 'historical-ocr-cache.json');cache = read(study / 'evaluation/ocr-cache.json')
    keys = {k for r in records for k in r['crop_keys'] if k is not None}
    assert set(cache) == set(historical) | keys
    assert all(cache[k] == prediction for k, prediction in historical.items())
    for r in records:
        assert r['prediction'] == [cache[k] if k is not None else '' for k in r['crop_keys']]
        for k, number in page_metrics(r['reference'], r['prediction']).items():
            assert math.isclose(r[k], number, rel_tol=0, abs_tol=1e-12), (r['sample_id'], r['method'], k)
    assert value['summary'] == summaries(records, rows)
    assert len(value['summary']) == 54
    run = read(study / 'evaluation/run.json')
    assert run['ocr'] == freeze['expected_ocr'] and run['model_files_sha256'] == freeze['expected_model_sha256'] and run['torch_threads'] == 4
    result = dict(status='passed', checked_utc=utc(), runner_sha256=sha(Path(__file__)), freeze_sha256=sha(study / 'crosspage-freeze.json'),
                  records=84, summary_rows=54, independent_pages=4, captures=14,
                  historical_cache_entries=len(historical), new_unique_crop_keys=len(keys-set(historical)),
                  cache_entries=len(cache), complete_reference_sha256=reference_digest(rows), primary_raw_g=paired_raw_g(records),
                  no_all_module_holdout_claim=True)
    write(study / 'crosspage-verification.json', result)
    return result


def recognize(study, model):
    assert not (study / 'evaluation/results.json').exists(), 'Completed results already exist; verify instead of overwriting'
    verify_frozen(study)
    fixed_identity(study, model, check_models=True)
    sys.path.insert(0, str(REPO))
    import torch
    from framework import combination_study as combo
    torch.set_num_threads(4)
    attempts = sorted(study.glob('recognition-attempt-*.json'))
    receipt_path = study / f'recognition-attempt-{len(attempts)+1:03d}.json'
    receipt = dict(started_utc=utc(), pid=os.getpid(), runner_sha256=sha(Path(__file__)),
                   freeze_sha256=sha(study / 'crosspage-freeze.json'), model_path=str(model.resolve()),
                   execution_env={k: os.environ.get(k) for k in ('PYTHONPATH','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS')},
                   status='running', previous_attempts=len(attempts))
    write(receipt_path, receipt)
    started = time.perf_counter()
    try:
        combo.recognize(study, model)
        value = read(study / 'evaluation/results.json')
        if not (study / 'evaluation/ocr-cache.json').exists():
            assert value['unique_new_ocr_crops_this_invocation'] == 0
            write(study / 'evaluation/ocr-cache.json', read(study / 'historical-ocr-cache.json'))
        value['legacy_dataset_summary_replaced_before_reporting'] = True
        value['summary'] = summaries(value['records'], load_rows(study))
        value['primary_raw_g'] = paired_raw_g(value['records'])
        value['summary_scope'] = 'Fixed-V7 Geometry cross-page evaluation; p06/p07 historical S tuning, p08/p09 historical S test; all records/failures retained'
        write(study / 'evaluation/results.json', value)
        result = verify_results(study)
        receipt.update(status='completed', ended_utc=utc(), recognize_wall_seconds=time.perf_counter()-started,
                       internal_ocr_loop_and_scoring_seconds=value['ocr_elapsed_seconds_this_invocation'],
                       internal_clock_scope='Original recognize loop includes crop reads, generation, cache writes and joined-page scoring; excludes model loading and initial artifact checks',
                       new_unique_crops_this_invocation=value['unique_new_ocr_crops_this_invocation'],
                       results_sha256=sha(study / 'evaluation/results.json'))
        write(receipt_path, receipt)
        print(json.dumps(result, indent=2))
    except BaseException as exc:
        receipt.update(status='failed', ended_utc=utc(), wall_seconds=time.perf_counter()-started, error=repr(exc))
        write(receipt_path, receipt)
        raise


def self_test():
    """Check summary denominators/failed slots without importing project code."""
    rows = [dict(sample_id='a', page_id='p1', capture_condition='clear', historical_shadow_split='tuning', geometry={'v2': {'status':'skipped'}}),
            dict(sample_id='b', page_id='p2', capture_condition='shadow_hard', historical_shadow_split='test', geometry={'v2': {'status':'rectified'}})]
    records = [dict(method=m, sample_id=r['sample_id'], page_id=r['page_id'], char_errors=12 if r['sample_id']=='b' else 0,
                    char_count=10, word_errors=3 if r['sample_id']=='b' else 0, word_count=2,
                    reference_line_count=1, detected_line_count=0 if r['sample_id']=='b' else 1,
                    usable_crop_count=0 if r['sample_id']=='b' else 1, status='no_lines' if r['sample_id']=='b' else 'ok')
               for r in rows for m in METHODS]
    output = summaries(records, rows)
    all_raw = next(r for r in output if r['subset']=='all14' and r['method']=='raw')
    assert all_raw['char_errors']==12 and all_raw['char_count']==20 and all_raw['failures']==1
    assert next(r for r in output if r['subset']=='shadow10' and r['method']=='raw')['cer']==1.2
    paired = paired_raw_g(records);assert paired['captures']==2 and paired['same']==2
    records[1]['char_errors']=1
    assert paired_raw_g(records)['worse']==1
    history = {'ocr': {'path': '/original', 'num_beams': 1}, 'model_files_sha256': {'a':'same'}, 'source_sha256': {'b':'fixed'}}
    rebound = metadata_at_storage_path(history, Path('/local'))
    assert history['ocr']['path']=='/original' and rebound['ocr']['path']=='/local'
    rebound['ocr']['path']='/original'
    assert rebound==history
    print('self-test passed: complete failure denominators, uncapped CER, groups and raw/G pairing; no model loaded')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('prepare','finish-prepare','recognize','verify','self-test'))
    parser.add_argument('--study', type=Path, default=DEFAULT_STUDY)
    parser.add_argument('--model', type=Path, default=MODEL)
    args = parser.parse_args()
    if args.phase=='self-test':self_test()
    elif args.phase=='prepare':prepare(args.study.resolve(), args.model.resolve())
    elif args.phase=='finish-prepare':finish_prepare(args.study.resolve(), args.model.resolve())
    elif args.phase=='recognize':recognize(args.study.resolve(), args.model.resolve())
    else:print(json.dumps(verify_results(args.study.resolve()), indent=2))


if __name__ == '__main__':
    main()
