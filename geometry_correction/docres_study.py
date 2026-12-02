"""DocRes CPU geometry vs analytic controls under one common dense protocol."""

import argparse
import importlib.metadata
import json
from pathlib import Path
import resource
import shutil
import sys
import time

import numpy as np

from framework.io import read_image, write_image, write_json
from framework.ocr import FixedTrOCR
from .automatic_lines import propose_guides
from .dense_sampling import render_dense, sample_dense_body
from .docres_geometry import DocResGeometry
from .line_extraction import isolate_lines
from .line_matching import page_metrics
from .line_study import crop_key, sha256
from .study import mapped_line_crops

METHODS = ('raw', 'v1', 'v2', 'docres')


def inverse_field(matrix, output_shape):
    """Represent an analytic page map in the same prepared-source XY format."""
    h, w = output_shape[:2]
    yy, xx = np.indices((h, w), dtype=np.float64)
    inverse = np.linalg.inv(np.asarray(matrix, dtype=np.float64))
    denominator = inverse[2, 0] * xx + inverse[2, 1] * yy + inverse[2, 2]
    valid = np.isfinite(denominator) & (abs(denominator) > 1e-10)
    grid = np.full((h, w, 2), np.nan, np.float32)
    with np.errstate(divide='ignore', invalid='ignore'):
        for i in (0, 1):
            plane = (inverse[i, 0] * xx + inverse[i, 1] * yy + inverse[i, 2]) / denominator
            grid[..., i] = np.where(valid, plane, np.nan)
    return grid


def _freeze_sources(output):
    repository = Path(__file__).parent.parent
    names = ['docres_study.py', 'docres_geometry.py', 'dense_sampling.py', 'automatic_lines.py',
             'line_extraction.py', 'line_matching.py', 'line_sampling.py', 'line_study.py',
             'study.py', 'transforms.py', 'api.py', 'detection.py', 'regions.py']
    sources = [repository / 'geometry_correction' / name for name in names]
    sources += sorted((repository / 'framework').glob('*.py'))
    hashes = {}
    for source in sources:
        relative = source.relative_to(repository)
        target = output / 'frozen-source' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        hashes[str(relative)] = sha256(source)
    return hashes


def prepare(study, repo, main_weights, mbd_weights):
    study = Path(study).resolve()
    output = study / 'evaluation'
    output.mkdir(parents=True, exist_ok=False)
    sources = _freeze_sources(output)
    manifest = json.loads((study / 'manifest.json').read_text())
    rows = manifest['records']
    run = {'manifest_sha256': sha256(study / 'manifest.json'), 'source_sha256': sources,
           'methods': list(METHODS), 'evaluation_role': 'Existing3seen pages/11complete captures; exploratory, no freshheldout',
           'sampling_protocol': 'ALL4 use prepared backward XY fields, bilinear field lookup, common SciPy cubic B-spline/white source RGB renderer; native density with pixel-center lift and same limits',
           'proposal_protocol': 'FrozenV4 full-image detector on common prepared render, no count/GT ROI/corners/text/OCR inputs',
           'canonical_docres': 'Separate pinned CPUFP32 official linear/black preview for parity; not primary OCR pixels',
           'fold_policy': 'Preserve finite learned fields; Jacobian/folds diagnostic only, invalid/outdomain/source pixels white in common protocol',
           'failure_policy': 'Retain all proposals and reference denominators; joint isolation rejection uses bbox for ALL detected rows;0rows empty page;1row own bbox',
           'primary_metric': 'Join ALL reference lines and ALL predictions in reading order, same page CER/WER; no GT matching/reordering',
           'historical_v4': 'Context only; prior fast-H cubic and this common dense B-spline protocol are not numerically identical, so ALL4 controls rerun',
           'python': sys.version, 'dependencies': {n: importlib.metadata.version(n) for n in ('numpy','scipy','scikit-image','Pillow','torch','transformers','jiwer','opencv-python-headless','einops')}}
    write_json(output / 'run.json', run)
    model = DocResGeometry(repo, main_weights, mbd_weights)
    run['docres_models'] = model.metadata
    records = []
    for row in rows:
        for field, digest in (('input','prepared_sha256'), ('source_input','source_sha256')):
            if sha256(study / row[field]) != row[digest]:
                raise ValueError(f"Input changed: {row['sample_id']} / {field}")
        prepared = read_image(study / row['input'])
        native = read_image(study / row['source_input'])
        for method in METHODS:
            directory = output / method / row['sample_id']
            directory.mkdir(parents=True)
            record = {'sample_id': row['sample_id'], 'page_id': row['page_id'], 'capture_condition': row['capture_condition'],
                      'geometry': method, 'status': 'ok', 'reference': row['lines'], 'guides_page_xy': [],
                      'crop_paths': [], 'crop_keys': [], 'unavailable_detection_indices': [],
                      'expected_count_used': False, 'manual_guides_used_for_detection': False,
                      'common_image_path': None, 'canonical_image_path': None, 'proposal_path': None}
            started = time.perf_counter()
            try:
                if method == 'docres':
                    result, artifacts = model.run_with_artifacts(prepared)
                    grid = artifacts['backward_grid']
                    write_image(directory / 'canonical.png', result.image)
                    record['canonical_image_path'] = str((directory / 'canonical.png').relative_to(study))
                    record['model_diagnostics'] = result.diagnostics
                    write_json(directory / 'model.json', result.diagnostics)
                    np.savez_compressed(directory / 'neural-debug.npz', **{k:v for k,v in artifacts.items() if k != 'backward_grid'})
                    for name in ('document_mask','source_support','prompt_x','prompt_y','prompt_mask'):
                        write_image(directory / f'{name}.png', artifacts[name])
                    del artifacts, result
                else:
                    info = row['geometry'][method]
                    grid = inverse_field(info['H_input_to_output'], info['output_shape'])
                    record['analytic_page_diagnostics'] = info
                np.save(directory / 'backward_grid.npy', grid)
                record['grid_sha256'] = sha256(directory / 'backward_grid.npy')
                common, common_support, common_diagnostics = render_dense(prepared, grid)
                write_image(directory / 'common.png', common)
                write_image(directory / 'common-source-support.png', common_support)
                record['common_render'] = common_diagnostics
                record['common_image_path'] = str((directory / 'common.png').relative_to(study))
                # Quantization is shared across all detector inputs, as in V4.
                guide_image = read_image(directory / 'common.png')
                guides, detector, overlay = propose_guides(guide_image)
                guides = np.asarray(guides, dtype=float).reshape(-1,4,2)
                record.update(guides_page_xy=guides.tolist(), detector_diagnostics=detector,
                              crop_paths=[None]*len(guides), crop_keys=[None]*len(guides))
                overlay.save(directory / 'proposals.png')
                record['proposal_path'] = str((directory / 'proposals.png').relative_to(study))
                write_json(directory / 'proposals.json', detector)
                if not len(guides):
                    record.update(status='no_lines', extraction_mode='no_detected_rows')
                else:
                    body, local_guides, sampling, support = sample_dense_body(native, grid, row['prepared_size'], guides)
                    record['sampling'] = sampling
                    write_image(directory / 'body.png', body)
                    write_image(directory / 'native-source-support.png', support)
                    if len(guides) >= 2:
                        try:
                            crops, extraction, seams = isolate_lines(body, local_guides)
                            missing = extraction['missing_line_indices']
                            write_json(directory / 'isolation.json', extraction)
                            seams.save(directory / 'seams.png')
                            record['extraction_mode'] = 'frozen_v3_isolation'
                        except ValueError as exc:
                            crops, missing = mapped_line_crops(body, local_guides, np.eye(3))
                            record.update(extraction_mode='isolation_failed_bbox_all_rows', isolation_failure=str(exc))
                    else:
                        crops, missing = mapped_line_crops(body, local_guides, np.eye(3))
                        record['extraction_mode'] = 'single_detection_bbox'
                    if len(crops) != len(guides):
                        raise ValueError('Extraction changed the automatic proposal count')
                    record['unavailable_detection_indices'] = missing
                    for i, crop in enumerate(crops):
                        if crop is None or i in missing:
                            continue
                        path = directory / f'line-{i+1:02d}.png'
                        write_image(path, crop)
                        record['crop_paths'][i] = str(path.relative_to(study))
                        record['crop_keys'][i] = crop_key(crop)
                    del body, support, crops
                del common, common_support, guide_image, grid
            except (OSError, ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
                n = len(record['guides_page_xy'])
                record.update(status='error', error=str(exc), crop_paths=[None]*n, crop_keys=[None]*n,
                              unavailable_detection_indices=list(range(n)))
            record['preparation_elapsed_ms'] = (time.perf_counter()-started)*1000
            record['detected_line_count'] = len(record['guides_page_xy'])
            record['reference_line_count'] = len(row['lines'])
            record['usable_crop_count'] = sum(p is not None for p in record['crop_paths'])
            records.append(record)
            write_json(directory / 'record.json', record)
            print(f"prepared {row['sample_id']} / {method}: {record['detected_line_count']} detections / {record['status']}", flush=True)
        del native, prepared
    run['peak_rss'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    run['peak_rss_units'] = 'bytes' if sys.platform == 'darwin' else 'KiB'
    run['torch_threads'] = model.metadata['num_threads']
    # A different source file during preparation invalidates the freeze.
    repository = Path(__file__).parent.parent
    if any(sha256(repository / name) != digest for name,digest in sources.items()):
        raise ValueError('Numerical source changed during preparation; keep artifacts as invalid trial')
    write_json(output / 'run.json', run)
    write_json(output / 'plan.json', {'records': records})
    return records


def summarize(records):
    result = []
    for subset in ('all11','five_tilts'):
        for method in METHODS:
            group = [r for r in records if r['geometry']==method and (subset=='all11' or r['capture_condition'] in {'tilt_medium','tilt_strong'})]
            counts = {k:sum(r[k] for r in group) for k in ('char_errors','char_count','word_errors','word_count')}
            result.append({'subset':subset,'geometry':method,'captures':len(group),**counts,
                           'cer':counts['char_errors']/counts['char_count'], 'wer':counts['word_errors']/counts['word_count'],
                           'reference_lines':sum(r['reference_line_count'] for r in group),
                           'detected_lines':sum(r['detected_line_count'] for r in group),
                           'usable_crops':sum(r['usable_crop_count'] for r in group),
                           'exact_count_captures':sum(r['reference_line_count']==r['detected_line_count'] for r in group),
                           'failures':sum(r['status'] in {'error','no_lines'} for r in group),
                           'fallback_captures':sum(r.get('extraction_mode')=='isolation_failed_bbox_all_rows' for r in group)})
    return result


def recognize(study, model_path):
    study, model_path = Path(study).resolve(), Path(model_path).resolve()
    output = study / 'evaluation'
    run = json.loads((output/'run.json').read_text())
    root = Path(__file__).parent.parent
    if sha256(study/'manifest.json') != run['manifest_sha256']:
        raise ValueError('Manifest changed after freeze')
    for name,digest in run['source_sha256'].items():
        if sha256(root/name) != digest:
            raise ValueError(f'Numerical source changed after freeze: {name}')
    for item in run['docres_models']['weights'].values():
        if sha256(item['path']) != item['sha256']:
            raise ValueError('DocRes checkpoint changed after preparation')
    records = json.loads((output/'plan.json').read_text())['records']
    rows = {r['sample_id']:r for r in json.loads((study/'manifest.json').read_text())['records']}
    for record in records:
        if record['reference'] != rows[record['sample_id']]['lines']:
            raise ValueError('Reference changed in prepared records')
        for relative,key in zip(record['crop_paths'],record['crop_keys']):
            if relative is not None and crop_key(read_image(study/relative)) != key:
                raise ValueError('Prepared crop RGB changed')
    ocr = FixedTrOCR(str(model_path))
    hashes = {str(p.relative_to(model_path)):sha256(p) for p in sorted(model_path.rglob('*')) if p.is_file()}
    previous = json.loads((study/'v4-historical-run.json').read_text())
    if hashes != previous['model_files_sha256'] or ocr.metadata != previous['ocr'] or run['source_sha256']['framework/ocr.py'] != previous['source_sha256']['framework/ocr.py']:
        raise ValueError('OCR model/code/settings differ from fixed previous recognizer')
    if run.get('model_files_sha256',hashes) != hashes:
        raise ValueError('OCR files changed during resume')
    cache_path = output/'ocr-cache.json'
    cache = json.loads((cache_path if cache_path.exists() else study/'historical-ocr-cache.json').read_text())
    pending = {}
    for record in records:
        for key,relative in zip(record['crop_keys'],record['crop_paths']):
            if key is not None and key not in cache:
                pending.setdefault(key,relative)
    run.update(ocr=ocr.metadata,model_files_sha256=hashes,cache_source_sha256=sha256(study/'historical-ocr-cache.json'))
    write_json(output/'run.json',run)
    items = list(pending.items())
    for start in range(0,len(items),ocr.batch_size):
        batch = items[start:start+ocr.batch_size]
        predictions = ocr.predict([read_image(study/path) for _,path in batch])
        if len(predictions) != len(batch):
            raise RuntimeError('OCR changed the detected row count')
        cache.update({key:p for (key,_),p in zip(batch,predictions)})
        write_json(cache_path,cache)
        print(f'recognized {min(start+len(batch),len(items))}/{len(items)} unique common-protocol crops',flush=True)
    for record in records:
        record['prediction'] = [cache[key] if key is not None else '' for key in record['crop_keys']]
        record.update(page_metrics(record['reference'],record['prediction']))
    write_json(output/'results.json',{'records':records,'summary':summarize(records),
                                     'unique_new_ocr_crops_this_invocation':len(items),'unique_cache_crops':len(cache)})
    return records


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study',type=Path,required=True)
    parser.add_argument('--repo',type=Path,default=Path('external/DocRes'))
    parser.add_argument('--weights',type=Path,default=Path('weights/docres/docres.pkl'))
    parser.add_argument('--mbd-weights',type=Path,default=Path('weights/mbd/mbd.pkl'))
    parser.add_argument('--ocr-model',type=Path,default=Path('weights/trocr'))
    parser.add_argument('--prepare-only',action='store_true')
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    import torch
    torch.set_num_threads(4)
    if not args.resume:
        prepare(args.study,args.repo,args.weights,args.mbd_weights)
    if not args.prepare_only:
        recognize(args.study,args.ocr_model)


if __name__=='__main__':main()
