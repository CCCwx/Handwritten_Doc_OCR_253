import hashlib
import json

import pytest

from deblurring.setup_models import replay


@pytest.mark.parametrize('repository,folder,filename', [
    ('microsoft/trocr-base-handwritten','trocr','config.json'),
    ('DaVinciCode/doctra-docres-mbd','mbd','mbd.pkl'),
])
def test_replay_preserves_snapshot_and_checks_existing_bytes(tmp_path,repository,folder,filename):
    source=tmp_path/'original.json';source.write_bytes(b'{"fixed":"snapshot"}')
    payload={'files':[{'repo':repository,'file':filename,
                       'revision':'fixed-revision','url':source.as_uri(),
                       'sha256':hashlib.sha256(source.read_bytes()).hexdigest()}]}
    record=tmp_path/'sources.json';record.write_text(json.dumps(payload),encoding='utf-8')
    destination=tmp_path/'weights'
    result=replay(str(record),str(destination))
    assert json.loads(result.read_text(encoding='utf-8'))==payload
    assert (destination/folder/filename).read_bytes()==source.read_bytes()
    (destination/folder/filename).write_bytes(b'corrupted')
    with pytest.raises(ValueError,match='Checksum mismatch'):
        replay(str(record),str(destination))


def test_replay_rejects_filename_path_escape(tmp_path):
    record=tmp_path/'sources.json'
    record.write_text(json.dumps({'files':[{'repo':'microsoft/trocr-base-handwritten','file':'../escape'}]}),encoding='utf-8')
    with pytest.raises(ValueError,match='Unexpected'):
        replay(str(record),str(tmp_path/'weights'))


def test_replay_hydrates_an_existing_lfs_pointer(tmp_path):
    source=tmp_path/'payload.pkl';source.write_bytes(b'fixed checkpoint bytes')
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    payload={'files':[{'repo':'DaVinciCode/doctra-docres-mbd','file':'mbd.pkl',
                       'revision':'fixed','url':source.as_uri(),'sha256':digest}]}
    record=tmp_path/'sources.json';record.write_text(json.dumps(payload))
    destination=tmp_path/'weights';target=destination/'mbd/mbd.pkl';target.parent.mkdir(parents=True)
    target.write_text(f'version https://git-lfs.github.com/spec/v1\noid sha256:{digest}\nsize 22\n')
    replay(str(record),str(destination))
    assert target.read_bytes()==source.read_bytes()
