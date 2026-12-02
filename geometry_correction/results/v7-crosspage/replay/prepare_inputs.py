"""Freeze V7, prepare the whole original frames, independently estimate each new H."""
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

BASE = Path('/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an')
ROOT = Path('/Users/charleszhng/Documents/Codex/Handwritten_Doc_OCR_253')
STUDY = BASE / 'outputs/geometry-crosspage-v7-20261129'
OLD = BASE / 'outputs/pipeline-v7-raw-prefix-20261129'
sys.path.insert(0, str(ROOT))
from framework.io import read_image, write_image, write_json
from geometry_correction.api import GeometryConfig, GeometryModule


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    assert not (STUDY / 'manifest.json').exists(), 'Do not overwrite a prepared study'
    started = time.perf_counter()
    previous = json.loads((OLD / 'evaluation/run.json').read_text())
    numerical_sources = previous['source_sha256']
    assert len(numerical_sources) == 54
    for relative, digest in numerical_sources.items():
        assert sha(ROOT / relative) == digest, relative
    acquired = json.loads((STUDY / 'source-acquisition.json').read_text())
    for record in acquired['files']:
        assert sha(STUDY / record['path']) == record['sha256']
    source_root = STUDY / 'sources/shadow_capture_extension'
    collection = json.loads((source_root / 'collection.json').read_text())
    assert [p['page_id'] for p in collection['pages']] == [f'writer1-p0{i}' for i in (6, 7, 8, 9)]
    config = GeometryConfig()
    (STUDY / 'configs').mkdir(exist_ok=True)
    for name in ('shadow.json', 'deblur.json', 'iteration-table.json'):
        shutil.copyfile(OLD / 'configs' / name, STUDY / 'configs' / name)
        assert sha(OLD / 'configs' / name) == sha(STUDY / 'configs' / name)
    write_json(STUDY / 'configs/geometry.json', asdict(config))
    shutil.copyfile(OLD / 'evaluation/run.json', STUDY / 'historical-run.json')
    shutil.copyfile(OLD / 'evaluation/ocr-cache.json', STUDY / 'historical-ocr-cache.json')
    protocol = {
        'study': 'fixed_V7_Geometry_unseen_physical_pages_existing_shadow_extension',
        'role': 'New to Geometry real-page validation; S has already used/evaluated these pages. Not a fully blind G/S/B test.',
        'primary_comparison': ['raw', 'g'], 'secondary_fixed_branches': ['gs', 'gb', 'gsb', 'gbs'],
        'selection': 'All 14 real main inputs in the original extension collection, including 4 clear references and 10 shadows; 4 physical pages, 2 author/device groups. Keep original exclusions and superseded versions excluded.',
        'historical_shadow_roles': {'p06_p07': 'S tuning (6 inputs)', 'p08_p09': 'S original test already scored (8 inputs)'},
        'data': {'new_photos': 0, 'source_commit': acquired['commit'], 'download_scope': acquired['scope']},
        'freeze': 'All 54 numerical sources byte-identical to V7; no tuning, correction, best-branch selection, manual crop/line guides or GT-conditioned routing after seeing results.',
        'pixel_preparation': 'EXIF transpose, RGB, full original frame resized bicubic to maximum side 1280 (rounded dimensions); no legacy source crop, color normalization, native line resampling or synthesized distortion.',
        'geometry': 'New H per input from frozen GeometryModule(default confidence_guided config; aspect_ratio=None), not from old H or manual corners. Its skimage preview warp is discarded; actual G uses unchanged combination_study dense sampler. Skips stay scored.',
        'geometry_map_estimation_timer': 'GeometryModule.run_with_artifacts wall time includes detection, H/canvas setup, its discarded skimage preview warp and diagnostic overlay; not pure detector latency.',
        'extraction': 'Unchanged V7 extract_final on each final rounded RGB8 processed page; independent automatic detection, graph-ownership isolation, conservative whitening and safe gutter slices. Expected count/text never enter algorithm.',
        'metrics': 'Primary whole-page normalized CER/WER joins all refs and all automatic detections in unchanged reading order, including extras/empty/failed outputs. Uncapped. Report all14, clear4, shadow10, per-page, historical S roles and conditions separately. Different captures of a page are correlated.',
        'diagnostics': 'Detected/usable row counts and count errors only until independent visual audit; correct count is not proof of line recall or ink preservation. No manual pixel GT, PSNR or SSIM claims.',
        'ocr': 'Unchanged fixed local TrOCR8files, original recognizer, float32 CPU4, greedy, batch8, max_new_tokens96; exact RGB-key cache only. No OCR feedback used to alter V7.',
        'timing': 'Separate map-estimation (including discarded preview), actual cached-prefix render/restoration, joint extraction, full recognition call and its internal decode/cache/scoring timer. No fabricated per-image decode or whole-system latency.',
        'limits': 'Different text/handwriting/paper/background and real shadow shifts, not new controlled medium/strong perspective or independent writer isolation; physical dimensions unknown, so ratio=None. Already-seen S pages and small 4-page sample limit conclusions.'
    }
    write_json(STUDY / 'protocol.json', protocol)
    freeze = {'created_utc': datetime.now(timezone.utc).isoformat(),
              'baseline_run_sha256': sha(OLD / 'evaluation/run.json'),
              'numerical_source_sha256': numerical_sources,
              'preparation_script_sha256': sha(__file__), 'protocol_sha256': sha(STUDY / 'protocol.json'),
              'source_acquisition_sha256': sha(STUDY / 'source-acquisition.json'),
              'original_files': {r['path']: r['sha256'] for r in acquired['files']},
              'configs': {str(p.relative_to(STUDY)): sha(p) for p in sorted((STUDY / 'configs').glob('*.json'))}}
    write_json(STUDY / 'preprocessing-freeze.json', freeze)
    old = json.loads((OLD / 'manifest.json').read_text())['records']
    seen_hashes = {r['source_sha256'] for r in old if r['group'] == 'real_existing'}
    records = []
    for page in collection['pages']:
        assert page['transcript_verified'] and page['rotation_ccw'] == 0
        lines = [s.strip() for s in (source_root / page['transcript']).read_text(encoding='utf-8-sig').splitlines() if s.strip()]
        photos = [{'sample_id': page['page_id'] + '-clear', 'input': page['clean'], 'condition': 'clear'}] + page['captures']
        for capture in photos:
            sample = capture['sample_id']
            source = source_root / capture['input']
            assert sha(source) not in seen_hashes
            with Image.open(source) as im:
                image = ImageOps.exif_transpose(im).convert('RGB')
                original_size = image.size
                scale = min(1., 1280 / max(image.size))
                size = tuple(round(x * scale) for x in image.size)
                if image.size != size:
                    image = image.resize(size, Image.Resampling.BICUBIC)
                prepared = STUDY / 'inputs' / (sample + '.png')
                prepared.parent.mkdir(exist_ok=True)
                image.save(prepared)
            values = read_image(prepared)
            start = time.perf_counter()
            result, artifacts = GeometryModule(config).run_with_artifacts(values)
            elapsed = (time.perf_counter() - start) * 1000
            directory = STUDY / 'geometry' / sample
            write_json(directory / 'diagnostics.json', result.diagnostics)
            write_image(directory / 'detection-overlay.png', artifacts['overlay'])
            record = {'sample_id': sample, 'page_id': page['page_id'], 'parent_sample_id': sample,
                'group': 'geometry_unseen_existing_real', 'capture_condition': capture['condition'],
                'historical_shadow_split': page['split'], 'geometry_unseen': True,
                'all_modules_blind_holdout': False, 'writer_group': 'extension-writer01' if page['split'] == 'tuning' else 'extension-writer02',
                'phone': page['device_model'], 'physical_paper_ratio': None,
                'source_input': str(source.relative_to(STUDY)), 'source_sha256': sha(source),
                'input': str(prepared.relative_to(STUDY)), 'input_sha256': sha(prepared),
                'source_oriented_size': list(original_size), 'prepared_size': list(size),
                'lines': lines, 'transcript_source': str((source_root / page['transcript']).relative_to(STUDY)),
                'transcript_sha256': sha(source_root / page['transcript']), 'transcript_verified': True,
                'geometry': {'v2': result.diagnostics}, 'v2_map_estimation_elapsed_ms': elapsed,
                'v2_map_estimation_timing_scope': protocol['geometry_map_estimation_timer'],
                'legacy_source_crop_used': False, 'manual_guides_used': False, 'expected_count_used': False}
            records.append(record)
            print(f"prepared new page {sample}: {result.diagnostics['status']}", flush=True)
    assert len(records) == 14 and len({r['page_id'] for r in records}) == 4
    assert sum(r['capture_condition'] == 'clear' for r in records) == 4
    assert all(r['page_id'] not in {x['page_id'] for x in old} for r in records)
    write_json(STUDY / 'manifest.json', {'schema': 1, 'evaluation_role': protocol['role'],
                                       'scope': protocol['selection'], 'records': records})
    font = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', 17)
    contact = Image.new('RGB', (1280, 1760), '#e9edf2')
    draw = ImageDraw.Draw(contact)
    for i, row in enumerate(records):
        x, y = (i % 4) * 320 + 10, (i // 4) * 440 + 5
        draw.text((x, y), row['sample_id'].replace('writer1-', ''), font=font, fill='#172532')
        with Image.open(STUDY / row['input']) as image:
            image.thumbnail((300, 400))
            contact.paste(image, (x, y + 30))
    contact.save(STUDY / 'input-preview.png')
    for relative, digest in numerical_sources.items():
        assert sha(ROOT / relative) == digest
    for relative, digest in freeze['original_files'].items():
        assert sha(STUDY / relative) == digest
    write_json(STUDY / 'preparation-verification.json', {'passed': True,
        'inputs': len(records), 'physical_pages': 4, 'new_photos': 0,
        'exact_V7_numerical_sources': len(numerical_sources), 'source_hash_collision_with_geometry_development': False,
        'geometry_rectified': sum(r['geometry']['v2']['status'] == 'rectified' for r in records),
        'geometry_skipped': sum(r['geometry']['v2']['status'] == 'skipped' for r in records),
        'preparation_wall_seconds': time.perf_counter() - started,
        'manifest_sha256': sha(STUDY / 'manifest.json'), 'protocol_sha256': sha(STUDY / 'protocol.json')})


if __name__ == '__main__':
    main()
