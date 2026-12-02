"""Re-extraction changes row proposals, never already processed image pixels."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from framework.io import read_image, write_image, write_json


def _study():
    from framework import combination_study
    return combination_study


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _fixture(tmp_path, monkeypatch):
    study = _study()
    parent, target = tmp_path / 'parent', tmp_path / 'new'
    for directory in (parent, target):
        (directory / 'configs').mkdir(parents=True)
        for name in ('shadow', 'deblur', 'iteration-table'):
            # Deliberately not executable restoration configurations: the
            # re-extraction path must only copy them and their processed pixels.
            write_json(directory / 'configs' / f'{name}.json', {'fixture': name})
    yy, xx = np.mgrid[:24, :40]
    image = np.stack((.2 + xx * .003, .3 + yy * .004,
                      .25 + (xx + yy) * .002), axis=-1).astype(np.float32)
    for directory in (parent, target):
        write_image(directory / 'input.png', image)
    image = read_image(parent / 'input.png')
    row = {'sample_id': 'fixture', 'page_id': 'page', 'parent_sample_id': 'fixture',
           'group': 'real_existing', 'capture_condition': 'tilt_medium',
           'input': 'input.png', 'input_sha256': _sha(parent / 'input.png'),
           'lines': ['first row', 'second row'],
           'geometry': {'v2': {'H_input_to_output': np.eye(3).tolist(),
                               'output_shape': list(image.shape)}}}
    for directory in (parent, target):
        write_json(directory / 'manifest.json', {'records': [row]})
    repo = Path(study.__file__).resolve().parent.parent
    sources = [repo / 'framework' / name for name in ('combination_study.py', 'io.py', 'ocr.py')]
    monkeypatch.setattr(study, '_source_files', lambda: (repo, sources))
    source_sha = {}
    for source in sources:
        relative = source.relative_to(repo)
        frozen = parent / 'evaluation/frozen-source' / relative
        frozen.parent.mkdir(parents=True, exist_ok=True)
        frozen.write_bytes(b'earlier runner version\n' if source.name == 'combination_study.py'
                           else source.read_bytes())
        source_sha[str(relative)] = _sha(frozen)
    records = []
    operations = {'g': lambda values: values * .9 + .02,
                  's': lambda values: values * .8 + .03,
                  'b': lambda values: values * .7 + .07}
    for method in study.METHODS:
        value, stages = image.copy(), []
        for name in ([] if method == 'raw' else method):
            before = study.array_sha256(value)
            value = operations[name](value).astype(np.float32)
            stages.append({'name': name, 'input_array_sha256': before,
                           'output_array_sha256': study.array_sha256(value),
                           'elapsed_ms': 7., 'diagnostics': {'inherited': True}})
        directory = parent / 'evaluation' / method / 'fixture'
        directory.mkdir(parents=True)
        np.save(directory / 'processed-float.npy', value)
        write_image(directory / 'processed.png', value)
        record = {'sample_id': 'fixture', 'method': method, 'reference': row['lines'],
                  'status': 'no_lines' if method == 'raw' else 'ok',
                  'stages': stages, 'stage_elapsed_ms': sum(stage['elapsed_ms'] for stage in stages),
                  'float_image_path': str((directory / 'processed-float.npy').relative_to(parent)),
                  'final_image_path': str((directory / 'processed.png').relative_to(parent)),
                  'float_array_sha256': study.array_sha256(value),
                  'final_rgb_key': study.crop_key(read_image(directory / 'processed.png')),
                  'guides_page_xy': [], 'crop_paths': [], 'crop_keys': []}
        write_json(directory / 'record.json', record)
        records.append(record)
    write_json(parent / 'evaluation/plan.json', {'records': records})
    artifacts = [parent / 'input.png'] + [path for path in (parent / 'evaluation').rglob('*') if path.is_file()]
    run = {'manifest_sha256': _sha(parent / 'manifest.json'),
           'source_sha256': source_sha,
           'config_sha256': {str(path.relative_to(parent)): _sha(path) for path in (parent / 'configs').glob('*.json')},
           'artifact_sha256': {str(path.relative_to(parent)): _sha(path) for path in artifacts}}
    write_json(parent / 'evaluation/run.json', run)
    return study, parent, target, row, records


def _forbid_execution(monkeypatch, study):
    def forbidden(*args, **kwargs):
        pytest.fail('Re-extraction must not restore images, construct restoration modules, or load OCR')
    for name in ('restoration_graph', 'ShadowModule', 'DeblurModule', 'FixedTrOCR'):
        monkeypatch.setattr(study, name, forbidden)


def test_reextract_retries_old_no_rows_and_keeps_all_new_rows_from_identical_processed_pixels(tmp_path, monkeypatch):
    study, parent, target, row, prior = _fixture(tmp_path, monkeypatch)
    _forbid_execution(monkeypatch, study)
    before = {str(path.relative_to(parent)): _sha(path) for path in parent.rglob('*') if path.is_file()}
    seen = []
    guides = [[[1, y], [38, y], [38, y + 3], [1, y + 3]] for y in (1, 10, 18)]

    def image_only_proposals(image):
        seen.append(study.crop_key(image))
        return guides, {'detected_line_count': 3, 'manual_inputs_used': False,
                        'policy': study.POLICY_NAME}, Image.new('RGB', (40, 24), 'white')

    def reject_joint(image, proposed):
        raise ValueError('fixture joint seam rejection')

    monkeypatch.setattr(study, 'propose_guides', image_only_proposals)
    monkeypatch.setattr(study, 'isolate_lines', reject_joint)
    records = study.build(target, reuse_restoration_from=parent)

    assert len(records) == len(seen) == 6
    assert seen == [record['final_rgb_key'] for record in prior]
    assert {record['method'] for record in records} == set(study.METHODS)
    for record, old in zip(records, prior):
        assert record['status'] == 'ok'  # Includes the parent's no_lines case.
        assert record['reference'] == row['lines'] and record['reference_line_count'] == 2
        assert record['detected_line_count'] == record['usable_crop_count'] == 3
        assert len(record['crop_paths']) == len(record['crop_keys']) == 3
        assert record['expected_count_used'] is record['manual_guides_used_for_detection'] is False
        assert record['extraction_mode'] == 'isolation_failed_bbox_all_rows'
        assert 'fixture joint seam rejection' in record['isolation_failure']
        assert record['stages'] == old['stages']
        assert record['stage_elapsed_ms'] == old['stage_elapsed_ms']
        assert record['extraction_elapsed_ms'] >= 0
        for field in ('float_image_path', 'final_image_path'):
            assert (target / record[field]).read_bytes() == (parent / old[field]).read_bytes()
        assert record['restoration_parent']['old_extraction_status'] == old['status']
    run = json.loads((target / 'evaluation/run.json').read_text())
    assert run['restoration_reuse']['parent_plan_sha256'] == _sha(parent / 'evaluation/plan.json')
    assert 'inherited' in run['restoration_reuse']['timing_scope'].lower()
    assert before == {str(path.relative_to(parent)): _sha(path) for path in parent.rglob('*') if path.is_file()}


@pytest.mark.parametrize('tamper', ['parent_pixels', 'new_input', 'configuration'])
def test_reextract_rejects_changed_inputs_before_creating_results(tmp_path, monkeypatch, tamper):
    study, parent, target, _, prior = _fixture(tmp_path, monkeypatch)
    _forbid_execution(monkeypatch, study)
    if tamper == 'parent_pixels':
        (parent / prior[0]['final_image_path']).write_bytes(b'changed parent pixels')
    elif tamper == 'new_input':
        (target / 'input.png').write_bytes(b'changed input')
    else:
        write_json(target / 'configs/deblur.json', {'fixture': 'different'})
    with pytest.raises(ValueError):
        study.build(target, reuse_restoration_from=parent)
    assert not (target / 'evaluation').exists()


def test_reextract_rejects_a_parent_missing_one_branch_even_with_consistent_file_hashes(tmp_path, monkeypatch):
    study, parent, target, _, prior = _fixture(tmp_path, monkeypatch)
    _forbid_execution(monkeypatch, study)
    write_json(parent / 'evaluation/plan.json', {'records': prior[:-1]})
    run_path = parent / 'evaluation/run.json'
    run = json.loads(run_path.read_text())
    run['artifact_sha256']['evaluation/plan.json'] = _sha(parent / 'evaluation/plan.json')
    write_json(run_path, run)
    with pytest.raises(ValueError, match='every sample and branch'):
        study.build(target, reuse_restoration_from=parent)
    assert not (target / 'evaluation').exists()
