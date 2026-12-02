"""Independent pixel handoff/count/text audit; never loads OCR or restoration models."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re

import numpy as np
from PIL import Image
from scipy import ndimage as ndi


BASE = Path(__file__).resolve().parents[3]
ROOT = BASE / 'outputs/pipeline-study-20261128'
OUT = ROOT / 'evaluation'
REPO = Path('/Users/charleszhng/Documents/Codex/Handwritten_Doc_OCR_253')
METHODS = ('raw', 'g', 'gs', 'gb', 'gsb', 'gbs')
DENOMINATORS = {'real_all11': (11, 4044, 726, 92), 'real_five_tilts': (5, 1838, 328, 42),
                'real_medium3': (3, 1103, 199, 25), 'synthetic_mixed3': (3, 1103, 199, 25)}


def read(path):
    return json.loads(path.read_text(), parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def pixels(path):
    with Image.open(path) as source:
        return np.asarray(source.convert('RGB'))


def array_sha(value):
    value = np.ascontiguousarray(value)
    return hashlib.sha256(str(value.shape).encode() + str(value.dtype).encode() + value.tobytes()).hexdigest()


def rgb_key(value):
    return hashlib.sha256(str(value.shape).encode() + value.tobytes()).hexdigest()


def distance(first, second):
    row = list(range(len(second) + 1))
    for i, a in enumerate(first, 1):
        next_row = [i]
        for j, b in enumerate(second, 1):
            next_row.append(min(next_row[-1] + 1, row[j] + 1, row[j - 1] + (a != b)))
        row = next_row
    return row[-1]


def page_metrics(refs, preds):
    normalize = lambda value: ' '.join(re.sub(r'[^a-z0-9\s]', '', value.lower()).split())
    reference, prediction = ' '.join(refs), ' '.join(preds)
    output = {}
    for raw in (False, True):
        first, second = (reference, prediction) if raw else (normalize(reference), normalize(prediction))
        chars, words = distance(first, second), distance(first.split(), second.split())
        prefix = 'raw_' if raw else ''
        output.update({prefix + 'cer': chars / len(first), prefix + 'wer': words / len(first.split())})
        if not raw:
            output.update(char_errors=chars, char_count=len(first), word_errors=words, word_count=len(first.split()))
    return output


def common_g(image, geometry):
    """Independent full-grid analytic inversion and cubic source-image replay."""
    height, width = geometry['output_shape'][:2]
    yy, xx = np.indices((height, width), dtype=np.float64)
    inverse = np.linalg.inv(np.asarray(geometry['H_input_to_output'], dtype=np.float64))
    denominator = inverse[2, 0] * xx + inverse[2, 1] * yy + inverse[2, 2]
    usable = np.isfinite(denominator) & (abs(denominator) > 1e-10)
    field = np.full((height, width, 2), np.nan, np.float32)
    with np.errstate(invalid='ignore', divide='ignore'):
        for channel in (0, 1):
            field[..., channel] = np.where(usable, (inverse[channel, 0] * xx + inverse[channel, 1] * yy
                                                    + inverse[channel, 2]) / denominator, np.nan)
    xy = field.astype(np.float64)
    valid = (np.isfinite(xy).all(axis=-1) & (xy[..., 0] >= 0) & (xy[..., 0] <= image.shape[1] - 1)
             & (xy[..., 1] >= 0) & (xy[..., 1] <= image.shape[0] - 1))
    safe = np.where(valid[..., None], xy, 0)
    output = np.empty((height, width, 3), np.float32)
    for channel in range(3):
        coefficients = ndi.spline_filter(image[..., channel], order=3, output=np.float64, mode='constant')
        sampled = ndi.map_coordinates(coefficients, [safe[..., 1], safe[..., 0]], order=3, mode='constant',
                                      cval=1., prefilter=False, output=np.float32)
        np.clip(sampled, 0, 1, out=sampled)
        sampled[~valid] = 1.
        output[..., channel] = sampled
    return output


def subset_records(records, subset, method):
    selected = [row for row in records if row['method'] == method]
    if subset == 'synthetic_mixed3':
        return [row for row in selected if row['group'] == 'synthetic_added_mixed']
    selected = [row for row in selected if row['group'] == 'real_existing']
    if subset == 'real_five_tilts':
        return [row for row in selected if row['capture_condition'] in {'tilt_medium', 'tilt_strong'}]
    if subset == 'real_medium3':
        return [row for row in selected if row['capture_condition'] == 'tilt_medium']
    assert subset == 'real_all11'
    return selected


def verify(pre_ocr):
    started = datetime.now(timezone.utc).isoformat()
    run = read(OUT / 'run.json')
    manifest = read(ROOT / 'manifest.json')
    rows = {row['sample_id']: row for row in manifest['records']}
    plan = read(OUT / 'plan.json')['records']
    assert len(rows) == 14 and len(plan) == 84
    expected = {(method, sid) for method in METHODS for sid in rows}
    records = {(row['method'], row['sample_id']): row for row in plan}
    assert len(records) == 84 and set(records) == expected
    assert Counter(row['group'] for row in rows.values()) == {'real_existing': 11, 'synthetic_added_mixed': 3}
    assert sha(ROOT / 'manifest.json') == run['manifest_sha256']
    assert not any(row['fresh_heldout'] or row['geometry_recomputed'] for row in rows.values())
    historical = read(ROOT / 'historical-run.json')
    parent = read(Path(manifest['parent_study']) / 'manifest.json')
    parent_rows = {row['sample_id']: row for row in parent['records']}
    assert sha(Path(manifest['parent_study']) / 'manifest.json') == manifest['parent_manifest_sha256']
    for relative, digest in run['source_sha256'].items():
        assert sha(REPO / relative) == sha(OUT / 'frozen-source' / relative) == digest, relative
    for relative, digest in run['config_sha256'].items():
        assert sha(ROOT / relative) == digest, relative
    provenance = read(ROOT / 'config-provenance.json')
    shadow_source = Path(provenance['shadow']['source'])
    assert sha(shadow_source) == provenance['shadow']['source_sha256']
    assert read(ROOT / 'configs/shadow.json') == read(shadow_source)['config']
    assert read(ROOT / 'configs/shadow.json')['stroke_multiplier'] == 6.
    for name, target in [('deblur', 'deblur.json'), ('iteration_table', 'iteration-table.json')]:
        assert sha(Path(provenance[name]['source'])) == provenance[name]['source_sha256']
        assert sha(ROOT / 'configs' / target) == provenance[name]['source_sha256']
    assert sha(ROOT / 'historical-run.json') == provenance['historical_run_sha256']
    assert sha(ROOT / 'historical-ocr-cache.json') == provenance['historical_cache_sha256']
    for relative, digest in run['artifact_sha256'].items():
        assert sha(ROOT / relative) == digest, relative
    pre = None
    if not pre_ocr:
        pre = read(ROOT / 'pre-ocr-verification.json')
        assert pre['status'] == 'passed' and pre['pre_OCR']
        assert run['artifact_sha256'] == pre['artifact_sha256']
    model_hashes = historical['model_files_sha256']
    assert len(model_hashes) == 8
    for name, digest in model_hashes.items():
        assert sha(REPO / 'weights/trocr' / name) == digest, name
    assert run['source_sha256']['framework/ocr.py'] == historical['source_sha256']['framework/ocr.py']
    counters = Counter() if pre_ocr else Counter(pre['counts'])
    post_crop_keys = 0
    for sid, row in rows.items():
        assert sha(ROOT / row['input']) == row['input_sha256']
        original = parent_rows[row['parent_sample_id']]
        assert row['lines'] == original['lines'] and row['geometry']['v2'] == original['geometry']['v2']
        image = pixels(ROOT / row['input']).astype(np.float32) / 255
        if row['group'] == 'real_existing':
            assert row['input_sha256'] == original['prepared_sha256']
        else:
            spec = row['synthetic_spec']
            assert spec['blur_spec']['sigma'] == 1.2 and not spec['blur_spec']['noise_added']
            for item in spec['arrays'].values():
                assert sha(ROOT / item['path']) == item['sha256']
            if pre_ocr:
                blurred = np.load(ROOT / spec['arrays']['blurred-float']['path'])
                np.testing.assert_array_equal(pixels(ROOT / row['input']), np.rint(blurred * 255).astype(np.uint8))
        floats = {}
        for method in METHODS:
            record = records[(method, sid)]
            assert record['reference'] == row['lines']
            assert record['expected_count_used'] is False and record['manual_guides_used_for_detection'] is False
            assert record['reference_line_count'] == len(row['lines'])
            assert len(record['crop_paths']) == len(record['crop_keys']) == len(record['guides_page_xy']) == record['detected_line_count']
            if not pre_ocr:
                for path, digest in zip(record['crop_paths'], record['crop_keys']):
                    if path is not None:
                        assert rgb_key(pixels(ROOT / path)) == digest
                        post_crop_keys += 1
            if pre_ocr and record.get('float_image_path'):
                value = np.load(ROOT / record['float_image_path'])
                assert value.dtype == np.float32 and np.isfinite(value).all() and 0 <= value.min() <= value.max() <= 1
                assert array_sha(value) == record['float_array_sha256']
                floats[method] = value
                final = pixels(ROOT / record['final_image_path'])
                np.testing.assert_array_equal(final, np.rint(value * 255).astype(np.uint8))
                assert rgb_key(final) == record['final_rgb_key']
                if method == 'raw':
                    np.testing.assert_array_equal(value, image)
                elif method == 'g':
                    np.testing.assert_array_equal(value, common_g(image, row['geometry']['v2']))
                    counters['independently_replayed_G_RGB_pixels'] += value.shape[0] * value.shape[1]
                else:
                    assert value.shape == floats['g'].shape
                for index, (path, digest) in enumerate(zip(record['crop_paths'], record['crop_keys'])):
                    if path is None:
                        assert digest is None and index in record['unavailable_detection_indices']
                        continue
                    crop = pixels(ROOT / path)
                    assert rgb_key(crop) == digest
                    if record['extraction_mode'] == 'frozen_v3_isolation':
                        details = read((ROOT / path).parent / 'isolation.json')['lines'][index]
                        x0, y0, x1, y1 = details['bbox_xyxy']
                        source = final[y0:y1, x0:x1]
                        assert source.shape == crop.shape
                        assert np.all(np.all(crop == source, axis=-1) | np.all(crop == 255, axis=-1))
                    else:
                        quad = np.asarray(record['guides_page_xy'][index])
                        x0, y0 = np.floor(quad.min(axis=0)).astype(int)
                        x1, y1 = np.ceil(quad.max(axis=0)).astype(int) + 1
                        np.testing.assert_array_equal(crop, final[y0:y1, x0:x1])
                    counters['crop_files_checked'] += 1
                    counters['crop_RGB_pixels_checked'] += crop.shape[0] * crop.shape[1]
            if pre_ocr and method != 'raw' and record['status'] in {'ok', 'no_lines'}:
                assert [stage['name'] for stage in record['stages']] == list(method)
                for i, stage in enumerate(record['stages']):
                    prefix = method[:i + 1]
                    before = image if i == 0 else floats[method[:i]]
                    assert stage['input_array_sha256'] == array_sha(before)
                    assert stage['output_array_sha256'] == array_sha(floats[prefix])
                    counters['exact_stage_handoffs_checked'] += 1
    before = read(Path(manifest['immutable_before']))
    assert sha(Path(manifest['immutable_before'])) == manifest['immutable_before_sha256']
    for name, digest in before['files'].items():
        assert sha(Path(name)) == digest, name
    result = {'status': 'passed', 'check_started_utc': started, 'checked_utc': datetime.now(timezone.utc).isoformat(),
              'no_restoration_or_OCR_models_loaded': True, 'pre_OCR': pre_ocr,
              'independent_verifier_sha256': sha(Path(__file__)),
              'TrOCR_metadata_present_at_check': 'ocr' in run,
              'TrOCR_results_present_at_check': (OUT / 'results.json').exists(),
              'records': len(plan), 'counts': dict(counters), 'project_sources_checked': len(run['source_sha256']),
              'record_status_counts': dict(Counter(row['status'] for row in plan)),
              'extraction_mode_counts': dict(Counter(row.get('extraction_mode', 'error') for row in plan)),
              'detected_slots_retained': sum(row['detected_line_count'] for row in plan),
              'usable_crops': sum(row['usable_crop_count'] for row in plan),
              'TrOCR_weight_files_checked': len(model_hashes),
              'old_archive_files_unchanged': before['output_file_count'], 'original_photos_unchanged': before['source_photo_count'],
              'reference_denominators_capture_char_word_physical_lines': DENOMINATORS,
              'limits': '3 seen pages, no new blind test; synthetic additions reported separately. Adaptive S/B parameters may depend on stage input. Same prepared-resolution protocol; V5 native G is historical.'}
    if pre_ocr:
        assert not result['TrOCR_metadata_present_at_check'] and not result['TrOCR_results_present_at_check']
        result['artifact_sha256'] = run['artifact_sha256']
        target = ROOT / 'pre-ocr-verification.json'
    else:
        value = read(OUT / 'results.json')
        actual = value['records']
        assert len(actual) == 84 and {(row['method'], row['sample_id']) for row in actual} == expected
        cache = read(OUT / 'ocr-cache.json')
        for digest, prediction in read(ROOT / 'historical-ocr-cache.json').items():
            assert cache[digest] == prediction
        for record in actual:
            frozen = records[(record['method'], record['sample_id'])]
            for name, item in frozen.items():
                assert record[name] == item, (record['method'], record['sample_id'], name)
            assert len(record['prediction']) == len(record['crop_keys'])
            for digest, prediction in zip(record['crop_keys'], record['prediction']):
                assert prediction == (cache[digest] if digest is not None else '')
            for name, metric in page_metrics(record['reference'], record['prediction']).items():
                assert math.isclose(record[name], metric, abs_tol=1e-12), (record['sample_id'], record['method'], name)
        summaries = value['summary']
        assert len(summaries) == len({(row['subset'], row['method']) for row in summaries}) == 24
        for summary in summaries:
            group = subset_records(actual, summary['subset'], summary['method'])
            assert len(group) == summary['captures']
            assert (summary['captures'], summary['char_count'], summary['word_count'], summary['reference_lines']) == DENOMINATORS[summary['subset']]
            for name in ('char_errors', 'char_count', 'word_errors', 'word_count'):
                assert summary[name] == sum(row[name] for row in group)
            for name, field in [('reference_lines', 'reference_line_count'), ('detected_lines', 'detected_line_count'),
                                ('usable_crops', 'usable_crop_count')]:
                assert summary[name] == sum(row[field] for row in group)
            assert summary['exact_count_captures'] == sum(row['reference_line_count'] == row['detected_line_count'] for row in group)
            assert summary['failures'] == sum(row['status'] in {'error', 'no_lines'} for row in group)
            assert summary['fallback_captures'] == sum(row.get('extraction_mode') == 'isolation_failed_bbox_all_rows' for row in group)
            assert summary['cer'] == summary['char_errors'] / summary['char_count']
            assert summary['wer'] == summary['word_errors'] / summary['word_count']
        assert run['ocr'] == historical['ocr'] and run['model_files_sha256'] == model_hashes
        pre = read(ROOT / 'pre-ocr-verification.json')
        start_freeze = read(ROOT / 'ocr-start-freeze.json')
        for relative, digest in start_freeze['hashes'].items():
            assert sha(ROOT / relative) == digest, relative
        assert pre['status'] == 'passed' and pre['pre_OCR']
        assert not pre['TrOCR_metadata_present_at_check'] and not pre['TrOCR_results_present_at_check']
        assert pre['checked_utc'] <= start_freeze['time_utc']
        qa = read(ROOT / 'image-qa.json')
        assert qa['review_utc'] <= start_freeze['time_utc']
        assert (qa['actual_cases'], qa['actual_detection_slots'], qa['actual_usable_crops']) == (84, 700, 699)
        assert qa['all_final_float_to_png_quantization_exact']
        assert qa['all_actual_crop_pixels_equal_final_processed_RGB_or_white']
        assert qa['all_final_RGB_and_crop_cache_keys_exact']
        for relative, digest in qa['contact_sheet_sha256'].items():
            assert sha(ROOT / relative) == digest, relative
        proof_index = read(ROOT / 'image-review/proof-index.json')
        for name, digest in qa['proof_sha256'].items():
            assert sha(BASE / 'work/pipeline-v1/image-qa' / name) == digest, name
            assert proof_index[name]['sha256'] == digest
            assert sha(ROOT / proof_index[name]['path']) == digest
        for relative, digest in pre['artifact_sha256'].items():
            assert sha(ROOT / relative) == digest
        assert post_crop_keys == pre['counts']['crop_files_checked'] == 699
        assert sum(len(row['prediction']) for row in actual) == 700
        result.update(summary=summaries, prediction_slots_retained=sum(len(row['prediction']) for row in actual),
                      pre_OCR_artifact_files_unchanged=len(pre['artifact_sha256']),
                      pre_OCR_verification_sha256=sha(ROOT / 'pre-ocr-verification.json'),
                      pre_OCR_image_QA_sha256=sha(ROOT / 'image-qa.json'),
                      self_contained_image_proof_index_sha256=sha(ROOT / 'image-review/proof-index.json'),
                      OCR_start_freeze_sha256=sha(ROOT / 'ocr-start-freeze.json'),
                      pre_OCR_full_RGB_and_stage_handoff_proof_reused_after_exact_artifact_byte_freeze_check=True,
                      post_OCR_crop_RGB_keys_recomputed=post_crop_keys,
                      counts_describe_reused_pre_OCR_pixel_proof=True)
        target = ROOT / 'verification.json'
    target.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k not in {'artifact_sha256', 'summary'}}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--pre-ocr', action='store_true')
    verify(parser.parse_args().pre_ocr)
