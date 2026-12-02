"""Frozen V2 / selected S/B order study; OCR uses actual final processed pixels."""

import argparse
from dataclasses import replace
import hashlib
import importlib.metadata
import json
from pathlib import Path
import resource
import shutil
import sys
import time

import numpy as np

from deblurring import DeblurConfig, DeblurModule
from shadow_removal import ShadowConfig, ShadowModule
from geometry_correction.automatic_lines_v3 import propose_guides, POLICY_NAME
from geometry_correction.dense_sampling import render_dense
from geometry_correction.docres_study import inverse_field
from geometry_correction.connected_lines import isolate_lines, POLICY_NAME as ISOLATION_POLICY
from geometry_correction.row_cleanup import clean_crops, POLICY_NAME as CLEANUP_POLICY
from geometry_correction.line_matching import page_metrics
from geometry_correction.line_study import crop_key, sha256
from geometry_correction.study import mapped_line_crops
from .contracts import validate_image
from .io import read_image, write_image, write_json
from .ocr import FixedTrOCR


METHODS = ('raw', 'g', 'gs', 'gb', 'gsb', 'gbs')
FAILURES = (OSError, ValueError, RuntimeError, FloatingPointError, OverflowError,
            np.linalg.LinAlgError)


def array_sha256(image):
    array = np.ascontiguousarray(image)
    return hashlib.sha256(str(array.shape).encode() + str(array.dtype).encode()
                          + array.tobytes()).hexdigest()


def restoration_graph(image, geometry_info, shadow, deblur):
    """Cache exact prefixes, preserving float outputs and independent failures."""
    image = validate_image(image)
    original = array_sha256(image)
    nodes = {'raw': {'status': 'ok', 'image': image.copy(), 'stages': []}}
    started = time.perf_counter()
    try:
        grid = inverse_field(geometry_info['H_input_to_output'], geometry_info['output_shape'])
        restored, support, diagnostics = render_dense(image, grid)
        del support, grid
        stage = {'name': 'g', 'input_array_sha256': original,
                 'output_array_sha256': array_sha256(restored),
                 'elapsed_ms': (time.perf_counter() - started) * 1000,
                 'diagnostics': {'frozen_v2_geometry': geometry_info, 'render': diagnostics,
                                 'timing_scope': 'Frozen H field construction/render only; no page redetection'}}
        nodes['g'] = {'status': 'ok', 'image': restored, 'stages': [stage]}
    except FAILURES as exc:
        nodes['g'] = {'status': 'error', 'image': None, 'stages': [], 'error': str(exc)}
    for name, parent, stage_name, module in (
            ('gs', 'g', 's', shadow), ('gb', 'g', 'b', deblur),
            ('gsb', 'gs', 'b', deblur), ('gbs', 'gb', 's', shadow)):
        before = nodes[parent]
        if before['status'] != 'ok':
            nodes[name] = {'status': 'error', 'image': None, 'stages': before['stages'],
                           'error': f"Upstream {parent} failed: {before['error']}"}
            continue
        current = before['image']
        digest = array_sha256(current)
        try:
            # A broken module must not corrupt a cached prefix used by its sibling.
            supplied = current.copy()
            result = module.run(supplied)
            if array_sha256(supplied) != digest:
                raise ValueError(f'{stage_name} mutated its input')
            restored = validate_image(result.image)
            if restored.shape != current.shape:
                raise ValueError(f'{stage_name} changed the spatial/color shape')
            stage = {'name': stage_name, 'input_array_sha256': digest,
                     'output_array_sha256': array_sha256(restored), 'elapsed_ms': result.elapsed_ms,
                     'diagnostics': result.diagnostics, 'method': result.method}
            nodes[name] = {'status': 'ok', 'image': restored, 'stages': before['stages'] + [stage]}
        except FAILURES as exc:
            nodes[name] = {'status': 'error', 'image': None, 'stages': before['stages'],
                           'error': f'{stage_name}: {exc}'}
    if array_sha256(image) != original:
        raise ValueError('Restoration graph mutated the original input')
    return nodes


def extract_final(image):
    """Find/isolate all rows directly in the supplied final processed canvas."""
    image = validate_image(image)
    guides, detector, overlay = propose_guides(image)
    guides = np.asarray(guides, dtype=float).reshape(-1, 4, 2)
    out = {'guides': guides.tolist(), 'detector': detector, 'overlay': overlay,
           'crops': [], 'missing': [], 'status': 'ok'}
    if not len(guides):
        out.update(status='no_lines', extraction_mode='no_rows')
    elif len(guides) >= 2:
        try:
            crops, isolation, seams = isolate_lines(image, guides)
            out.update(crops=crops, missing=isolation['missing_line_indices'], isolation=isolation,
                       seams=seams, extraction_mode=ISOLATION_POLICY)
        except ValueError as exc:
            crops, missing = mapped_line_crops(image, guides, np.eye(3))
            out.update(crops=crops, missing=missing, extraction_mode='isolation_failed_bbox_all_rows',
                       isolation_failure=str(exc))
    else:
        crops, missing = mapped_line_crops(image, guides, np.eye(3))
        out.update(crops=crops, missing=missing, extraction_mode='single_detection_bbox')
    if len(out['crops']) != len(guides):
        raise ValueError('Extraction changed the proposal count')
    crops, cleanup, cleanup_overlay = clean_crops(
        image, guides, out['crops'], out.get('isolation'), detector)
    if len(crops) != len(guides):
        raise ValueError('Cleanup changed the proposal count')
    out.update(crops=crops, cleanup=cleanup, cleanup_overlay=cleanup_overlay)
    return out


def summarize(records):
    summaries = []
    for subset in ('real_all11', 'real_five_tilts', 'real_medium3', 'synthetic_mixed3'):
        for method in METHODS:
            group = [r for r in records if r['method'] == method and (
                (subset == 'real_all11' and r['group'] == 'real_existing') or
                (subset == 'real_five_tilts' and r['group'] == 'real_existing'
                 and r['capture_condition'] in {'tilt_medium', 'tilt_strong'}) or
                (subset == 'real_medium3' and r['group'] == 'real_existing'
                 and r['capture_condition'] == 'tilt_medium') or
                (subset == 'synthetic_mixed3' and r['group'] == 'synthetic_added_mixed'))]
            counts = {k: sum(r[k] for r in group) for k in
                      ('char_errors', 'char_count', 'word_errors', 'word_count')}
            summaries.append({'subset': subset, 'method': method, 'captures': len(group), **counts,
                              'cer': counts['char_errors'] / counts['char_count'] if counts['char_count'] else None,
                              'wer': counts['word_errors'] / counts['word_count'] if counts['word_count'] else None,
                              'reference_lines': sum(r['reference_line_count'] for r in group),
                              'detected_lines': sum(r['detected_line_count'] for r in group),
                              'usable_crops': sum(r['usable_crop_count'] for r in group),
                              'exact_count_captures': sum(r['reference_line_count'] == r['detected_line_count'] for r in group),
                              'failures': sum(r['status'] in {'error', 'no_lines'} for r in group),
                              'fallback_captures': sum(r.get('extraction_mode') == 'isolation_failed_bbox_all_rows' for r in group)})
    return summaries


def _source_files():
    root = Path(__file__).resolve().parent.parent
    sources = [root / 'framework' / n for n in
               ('combination_study.py', 'contracts.py', 'io.py', 'ocr.py', 'pipeline.py')]
    for folder in ('deblurring', 'shadow_removal', 'geometry_correction'):
        sources += [p for p in sorted((root / folder).glob('*.py'))
                    if 'report' not in p.stem and p.stem != 'automatic_study']
    return root, sources


def _check_freeze(study, run):
    root = Path(__file__).resolve().parent.parent
    if sha256(study / 'manifest.json') != run['manifest_sha256']:
        raise ValueError('Manifest changed after preparation')
    for name, digest in run['source_sha256'].items():
        if sha256(root / name) != digest:
            raise ValueError(f'Numerical source changed: {name}')
    for name, digest in run['config_sha256'].items():
        if sha256(study / name) != digest:
            raise ValueError(f'Configuration changed: {name}')
    for relative, digest in run.get('artifact_sha256', {}).items():
        if sha256(study / relative) != digest:
            raise ValueError(f'Prepared artifact changed: {relative}')


def _restoration_cache(study, parent):
    """Validate an immutable prepared study; old extraction failures are retried."""
    parent = Path(parent).resolve()
    if parent == study:
        raise ValueError('Re-extraction requires a new study directory')
    previous = json.loads((parent / 'evaluation/run.json').read_text())
    for name in ('manifest.json',):
        if sha256(study / name) != sha256(parent / name) or sha256(parent / name) != previous['manifest_sha256']:
            raise ValueError('Parent/new input manifest differs')
    configs = {str(p.relative_to(study)): sha256(p) for p in sorted((study / 'configs').glob('*.json'))}
    if configs != previous['config_sha256']:
        raise ValueError('Restoration configurations differ from parent')
    for name, digest in configs.items():
        if sha256(parent / name) != digest:
            raise ValueError(f'Parent configuration changed: {name}')
    root = Path(__file__).resolve().parent.parent
    for name, digest in previous['source_sha256'].items():
        if sha256(parent / 'evaluation/frozen-source' / name) != digest:
            raise ValueError(f'Parent source snapshot changed: {name}')
        if name != 'framework/combination_study.py' and sha256(root / name) != digest:
            raise ValueError(f'Inherited numerical dependency changed: {name}')
    rows = json.loads((study / 'manifest.json').read_text())['records']
    for row in rows:
        if sha256(study / row['input']) != row['input_sha256']:
            raise ValueError(f"New input changed: {row['sample_id']}")
    plan_path = parent / 'evaluation/plan.json'
    if sha256(plan_path) != previous['artifact_sha256']['evaluation/plan.json']:
        raise ValueError('Parent prepared artifact changed: evaluation/plan.json')
    records = json.loads(plan_path.read_text())['records']
    indexed = {(r['sample_id'], r['method']): r for r in records}
    expected = {(r['sample_id'], m) for r in rows for m in METHODS}
    if len(indexed) != len(records) or set(indexed) != expected:
        raise ValueError('Parent does not contain every sample and branch exactly once')
    for row in rows:
        for method in METHODS:
            record = indexed[(row['sample_id'], method)]
            if record['reference'] != row['lines']:
                raise ValueError('Parent full reference differs')
            for field in ('final_image_path', 'float_image_path'):
                name = record.get(field)
                if not name or name not in previous['artifact_sha256']:
                    raise ValueError('Parent restoration is unavailable; cannot re-extract')
                if sha256(parent / name) != previous['artifact_sha256'][name]:
                    raise ValueError(f'Parent prepared artifact changed: {name}')
            digest = record['float_array_sha256']
            if record['stages'] and digest != record['stages'][-1]['output_array_sha256']:
                raise ValueError('Parent float restoration digest differs')
    return indexed, {'parent_study': str(parent), 'parent_run_sha256': sha256(parent / 'evaluation/run.json'),
                     'parent_plan_sha256': sha256(parent / 'evaluation/plan.json'),
                     'inherited_source_sha256': previous['source_sha256'],
                     'verification_scope': 'Fresh hashes of consumed plan, final float/PNG, archived sources and configs; old crops are not consumed or revalidated',
                     'policy': 'Copy exact processed float/PNG and stages; rerun extraction for ALL branches, including old no_lines',
                     'timing_scope': 'Stage timings inherited from parent run; extraction_elapsed_ms measured in this run'}


def build(study, reuse_restoration_from=None):
    study = Path(study).resolve()
    inherited, reuse = _restoration_cache(study, reuse_restoration_from) if reuse_restoration_from else (None, None)
    output = study / 'evaluation'
    output.mkdir(parents=True, exist_ok=False)
    root, sources = _source_files()
    source_hashes = {}
    for source in sources:
        relative = source.relative_to(root)
        target = output / 'frozen-source' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        source_hashes[str(relative)] = sha256(source)
    rows = json.loads((study / 'manifest.json').read_text())['records']
    shadow_config = json.loads((study / 'configs/shadow.json').read_text())
    deblur_config = json.loads((study / 'configs/deblur.json').read_text())
    if inherited is None:
        shadow = ShadowModule(ShadowConfig(**shadow_config))
        deblur = DeblurModule(replace(DeblurConfig(**deblur_config),
                                      iteration_table=str(study / 'configs/iteration-table.json')))
    run = {'manifest_sha256': sha256(study / 'manifest.json'), 'source_sha256': source_hashes,
           'config_sha256': {str(p.relative_to(study)): sha256(p) for p in sorted((study / 'configs').glob('*.json'))},
           'methods': list(METHODS), 'shadow_config': shadow_config, 'deblur_config': deblur_config,
           'python': sys.version, 'dependencies': {n: importlib.metadata.version(n) for n in
                 ('numpy', 'scipy', 'scikit-image', 'Pillow', 'torch', 'transformers', 'jiwer')},
           'evaluation_role': '3 previously seen pages;11 existing captures +3 addedmixed semi-synthetics, reported separately',
           'pixel_protocol': 'Prepared whole-frame1280 RGB -> frozenV2 H common dense cubic/white G; actual float32 S/B prefixes; final rounded8bit PNG -> automatic proposals and isolation DIRECTLY on final grid',
           'sampling_warning': 'No original native-image resampling after S/B; V5 native G score2.00% is historical, not this Gcontrol',
           'adaptive_order': 'Same configs, adaptive PSF/window/stopping may differ because stage inputs differ; complete algorithm order effect',
           'failures': 'Dependent branch failures retain full refs;0rows empty;1bbox; joint isolation rejection uses bboxes forALL detections',
           'timing_scope': 'Sum of actual cached-prefix stage times; frozenG field/render only, no detector time forH; excludes IO/extraction/OCR',
           'cache_policy': 'Exact RGB shape/bytes only under identical8-file TrOCR/recognizer source/settings'}
    run.update(detector_policy=POLICY_NAME, isolation_policy=ISOLATION_POLICY,
               cleanup_policy=CLEANUP_POLICY,
               restoration_reuse=reuse)
    if reuse:
        run['timing_scope'] = ('Restoration stage_elapsed_ms inherited from the parent execution, not rerun; '
                               'extraction_elapsed_ms jointly measures detection, base isolation, whitening, source slicing and overlay generation; '
                               'excludes copying/IO/OCR and is not end-to-end latency')
    run['cleanup_timing_scope'] = ('extraction_elapsed_ms is one combined detection + base isolation + whitening + source slicing + overlay timer; '
                                   'no separately measured cleanup or framing duration')
    write_json(output / 'run.json', run)
    records = []
    for row in rows:
        path = study / row['input']
        if sha256(path) != row['input_sha256']:
            raise ValueError(f"Input changed: {row['sample_id']}")
        image = read_image(path)
        if inherited is None:
            graph = restoration_graph(image, row['geometry']['v2'], shadow, deblur)
        else:
            graph = {m: {'status': 'ok', 'stages': inherited[(row['sample_id'], m)]['stages']}
                     for m in METHODS}
        for method in METHODS:
            node = graph[method]
            directory = output / method / row['sample_id']
            directory.mkdir(parents=True)
            record = {k: row[k] for k in ('sample_id', 'page_id', 'parent_sample_id', 'group', 'capture_condition')}
            record.update(method=method, status=node['status'], reference=row['lines'], stages=node['stages'],
                          guides_page_xy=[], crop_paths=[], crop_keys=[], unavailable_detection_indices=[],
                          expected_count_used=False, manual_guides_used_for_detection=False,
                          reference_line_count=len(row['lines']), final_image_path=None, proposal_path=None,
                          stage_elapsed_ms=sum(s['elapsed_ms'] for s in node['stages']))
            if node['status'] == 'error':
                record['error'] = node['error']
            else:
                try:
                    # Float files prove the actual chain. PNG is only final extraction/preview input.
                    float_path = directory / 'processed-float.npy'
                    final_path = directory / 'processed.png'
                    if inherited is None:
                        np.save(float_path, node['image'])
                        write_image(final_path, node['image'])
                        digest = array_sha256(node['image'])
                    else:
                        prior = inherited[(row['sample_id'], method)]
                        parent = Path(reuse['parent_study'])
                        shutil.copyfile(parent / prior['float_image_path'], float_path)
                        shutil.copyfile(parent / prior['final_image_path'], final_path)
                        digest = prior['float_array_sha256']
                        record['restoration_parent'] = {
                            'sample_id': prior['sample_id'], 'method': method,
                            'float_file_sha256': sha256(float_path), 'png_sha256': sha256(final_path),
                            'record_sha256': sha256(parent / 'evaluation' / method / row['sample_id'] / 'record.json'),
                            'old_extraction_status': prior['status']}
                    record['float_image_path'] = str(float_path.relative_to(study))
                    record['float_array_sha256'] = digest
                    record['final_image_path'] = str(final_path.relative_to(study))
                    final = read_image(final_path)
                    record['final_rgb_key'] = crop_key(final)
                    if inherited is not None and record['final_rgb_key'] != prior['final_rgb_key']:
                        raise ValueError('Copied final RGB differs from parent')
                    started = time.perf_counter()
                    extraction = extract_final(final)
                    record['extraction_elapsed_ms'] = (time.perf_counter() - started) * 1000
                    record.update(status=extraction['status'], guides_page_xy=extraction['guides'],
                                  detector_diagnostics=extraction['detector'], extraction_mode=extraction['extraction_mode'])
                    n = len(extraction['guides'])
                    record.update(crop_paths=[None] * n, crop_keys=[None] * n,
                                  unavailable_detection_indices=extraction['missing'])
                    extraction['overlay'].save(directory / 'proposals.png')
                    record['proposal_path'] = str((directory / 'proposals.png').relative_to(study))
                    write_json(directory / 'proposals.json', extraction['detector'])
                    if 'isolation' in extraction:
                        write_json(directory / 'isolation.json', extraction['isolation'])
                        extraction['seams'].save(directory / 'seams.png')
                    if 'isolation_failure' in extraction:
                        record['isolation_failure'] = extraction['isolation_failure']
                    write_json(directory / 'cleanup.json', extraction['cleanup'])
                    extraction['cleanup_overlay'].save(directory / 'cleanup.png')
                    record['cleanup_path'] = str((directory / 'cleanup.json').relative_to(study))
                    record['cleanup_policy'] = CLEANUP_POLICY
                    for i, crop in enumerate(extraction['crops']):
                        if crop is None or i in extraction['missing']:
                            continue
                        target = directory / f'line-{i+1:02d}.png'
                        write_image(target, crop)
                        record['crop_paths'][i] = str(target.relative_to(study))
                        record['crop_keys'][i] = crop_key(crop)
                except FAILURES as exc:
                    count = len(record['guides_page_xy'])
                    record.update(status='error', error=str(exc), crop_paths=[None]*count, crop_keys=[None]*count,
                                  unavailable_detection_indices=list(range(count)))
            record['detected_line_count'] = len(record['guides_page_xy'])
            record['usable_crop_count'] = sum(p is not None for p in record['crop_paths'])
            records.append(record)
            write_json(directory / 'record.json', record)
            print(f"prepared {row['sample_id']} / {method}: {record['detected_line_count']} rows / {record['status']}", flush=True)
        del graph, image
    run.update(peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               peak_rss_units='bytes' if sys.platform == 'darwin' else 'KiB')
    _check_freeze(study, run)
    write_json(output / 'plan.json', {'records': records})
    # Freeze every numerical input/output used by the pending OCR, including float prefixes.
    artifacts = [study / row['input'] for row in rows]
    artifacts += [p for p in output.rglob('*') if p.is_file() and p.name != 'run.json']
    run['artifact_sha256'] = {str(p.relative_to(study)): sha256(p) for p in artifacts}
    write_json(output / 'run.json', run)
    return records


def recognize(study, model_path):
    study, model_path = Path(study).resolve(), Path(model_path).resolve()
    output = study / 'evaluation'
    run = json.loads((output / 'run.json').read_text())
    _check_freeze(study, run)
    records = json.loads((output / 'plan.json').read_text())['records']
    by_id = {r['sample_id']: r for r in json.loads((study / 'manifest.json').read_text())['records']}
    for record in records:
        if record['reference'] != by_id[record['sample_id']]['lines']:
            raise ValueError('Full reference changed')
        for path, key in zip(record['crop_paths'], record['crop_keys']):
            if path is not None and crop_key(read_image(study / path)) != key:
                raise ValueError('Crop pixels changed')
    ocr = FixedTrOCR(str(model_path))
    hashes = {str(p.relative_to(model_path)): sha256(p) for p in sorted(model_path.rglob('*')) if p.is_file()}
    previous = json.loads((study / 'historical-run.json').read_text())
    if hashes != previous['model_files_sha256'] or ocr.metadata != previous['ocr'] or run['source_sha256']['framework/ocr.py'] != previous['source_sha256']['framework/ocr.py']:
        raise ValueError('Fixed OCR model/code/settings differ from compatible historical cache')
    if run.get('model_files_sha256', hashes) != hashes:
        raise ValueError('OCR model changed while resuming')
    cache_path = output / 'ocr-cache.json'
    historical = study / 'historical-ocr-cache.json'
    cache = json.loads((cache_path if cache_path.exists() else historical).read_text())
    if run.get('cache_source_sha256', sha256(historical)) != sha256(historical):
        raise ValueError('Historical cache changed')
    pending = {}
    for record in records:
        for key, path in zip(record['crop_keys'], record['crop_paths']):
            if key is not None and key not in cache:
                pending.setdefault(key, path)
    run.update(ocr=ocr.metadata, model_files_sha256=hashes, cache_source_sha256=sha256(historical),
               torch_threads=4)
    write_json(output / 'run.json', run)
    started = time.perf_counter()
    items = list(pending.items())
    for start in range(0, len(items), ocr.batch_size):
        batch = items[start:start + ocr.batch_size]
        predictions = ocr.predict([read_image(study / path) for _, path in batch])
        if len(predictions) != len(batch):
            raise RuntimeError('Recognizer changed proposal count')
        cache.update({key: prediction for (key, _), prediction in zip(batch, predictions)})
        write_json(cache_path, cache)
        print(f'recognized {min(start+len(batch),len(items))}/{len(items)} unique combination crops', flush=True)
    for record in records:
        record['prediction'] = [cache[key] if key is not None else '' for key in record['crop_keys']]
        record.update(page_metrics(record['reference'], record['prediction']))
    write_json(output / 'results.json', {'records': records, 'summary': summarize(records),
                                       'unique_new_ocr_crops_this_invocation': len(items),
                                       'ocr_elapsed_seconds_this_invocation': time.perf_counter()-started,
                                       'unique_cache_crops': len(cache)})
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--model', type=Path, default=Path('weights/trocr'))
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--reuse-restoration-from', type=Path,
                        help='Copy verified float/PNG stages from a prior identical-input study; rerun all extraction')
    args = parser.parse_args()
    if not args.resume:
        build(args.study, reuse_restoration_from=args.reuse_restoration_from)
    if not args.prepare_only:
        import torch
        torch.set_num_threads(4)
        recognize(args.study, args.model)


if __name__ == '__main__':
    main()
