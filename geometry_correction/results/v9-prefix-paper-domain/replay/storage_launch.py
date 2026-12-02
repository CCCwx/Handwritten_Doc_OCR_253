"""Run the unchanged experiment/checker through verified local storage aliases.

No extraction, OCR policy, score, declared parent path or image is changed.
Only the read/sha/rgb functions' physical paths may be rebound, with each
rebound verified against an already pinned digest before any consumer reads it.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import time

CANONICAL = Path('/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/geometry-crosspage-v8-20261130')


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('recognize', 'verify'))
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--parent-store', type=Path, required=True)
    parser.add_argument('--runner', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    started = time.perf_counter()
    module_path = args.runner.resolve()
    spec = importlib.util.spec_from_file_location('v9_unmodified_consumer', module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    study = args.study.resolve()
    parent_store = args.parent_store.resolve()
    parent = json.loads((parent_store/'evaluation/run.json').read_text())
    artifact = dict(parent['artifact_sha256'])
    artifact.update({'evaluation/run.json': digest(parent_store/'evaluation/run.json')})
    # Non-artifact final V8 files are pinned by the completed prior delivery.
    proof_path = parent_store/'storage-proof.json'
    proof = json.loads(proof_path.read_text())
    assert proof['status'] == 'completed'
    entries = proof['files']
    if isinstance(entries, dict):
        entries = [dict(relative_path=k, **v) for k,v in entries.items()]
    for item in entries:
        relative = item.get('relative_path', item.get('path'))
        expected = item.get('sha256', item.get('destination_sha256'))
        if relative and expected:
            if relative in artifact:
                assert artifact[relative] == expected, relative
            artifact[relative] = expected
    events = {}

    def resolve(path):
        path = Path(path)
        try:
            relative = str(path.relative_to(CANONICAL))
        except ValueError:
            return path
        target = parent_store/relative
        if not target.is_file():
            target = study/relative
        assert target.is_file() and relative in artifact, str(path)
        key = str(path)
        if key not in events:
            actual = digest(target)
            assert actual == artifact[relative], (key, actual, artifact[relative])
            events[key] = dict(declared_path=key, actual_read_path=str(target), sha256=actual)
        return target

    original_read, original_sha = module.read, module.sha
    module.read = lambda path: original_read(resolve(path))
    module.sha = lambda path: original_sha(resolve(path))
    if hasattr(module, 'rgb'):
        original_rgb = module.rgb
        module.rgb = lambda path: original_rgb(resolve(path))
    receipt = dict(status='running', phase=args.phase, wrapper_sha256=digest(__file__),
        unmodified_consumer=str(module_path), unmodified_consumer_sha256=digest(module_path),
        declared_parent=str(CANONICAL), actual_parent_store=str(parent_store),
        parent_storage_proof_sha256=digest(proof_path), study=str(study))
    receipt_path = study/('storage-launch-'+args.phase+'.json')
    def save():
        receipt['resolved_reads'] = list(events.values())
        receipt_path.write_text(json.dumps(receipt,indent=2)+'\n')
    save()
    try:
        if args.phase == 'recognize':
            module.recognize(study,module.MODEL)
        else:
            module.verify(study,args.output or study/'audit/postflight-review.json')
        receipt['status'] = 'completed'
    except BaseException as exc:
        receipt.update(status='failed',error=repr(exc))
        raise
    finally:
        receipt['elapsed_seconds'] = time.perf_counter()-started
        save()


if __name__ == '__main__':
    main()
