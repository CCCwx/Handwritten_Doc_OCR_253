import hashlib
import json

import pytest

from deblurring.setup_models import replay


def test_replay_preserves_snapshot_and_checks_existing_bytes(tmp_path):
    source=tmp_path/'original.json';source.write_bytes(b'{"fixed":"snapshot"}')
    payload={'files':[{'repo':'microsoft/trocr-base-handwritten','file':'config.json',
                       'revision':'fixed-revision','url':source.as_uri(),
                       'sha256':hashlib.sha256(source.read_bytes()).hexdigest()}]}
    record=tmp_path/'sources.json';record.write_text(json.dumps(payload),encoding='utf-8')
    destination=tmp_path/'weights'
    result=replay(str(record),str(destination))
    assert json.loads(result.read_text(encoding='utf-8'))==payload
    assert (destination/'trocr/config.json').read_bytes()==source.read_bytes()
    (destination/'trocr/config.json').write_bytes(b'corrupted')
    with pytest.raises(ValueError,match='Checksum mismatch'):
        replay(str(record),str(destination))


def test_replay_rejects_filename_path_escape(tmp_path):
    record=tmp_path/'sources.json'
    record.write_text(json.dumps({'files':[{'repo':'microsoft/trocr-base-handwritten','file':'../escape'}]}),encoding='utf-8')
    with pytest.raises(ValueError,match='Unexpected'):
        replay(str(record),str(tmp_path/'weights'))
