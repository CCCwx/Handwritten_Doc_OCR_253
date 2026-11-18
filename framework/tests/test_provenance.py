import json
from types import SimpleNamespace

from framework.provenance import source_revision


def test_vendored_snapshot_uses_upstream_record_not_containing_git_repo(tmp_path,monkeypatch):
    repository=tmp_path/'external'/'DocRes'
    repository.mkdir(parents=True)
    revision='d3e3a18c7c7ad10e4615ca2eb6a10f83128d8560'
    (repository.parent/'docres-source.json').write_text(json.dumps({
        'snapshot_directory':'external/DocRes','revision':revision}))
    def reject_parent_lookup(*args,**kwargs):
        raise AssertionError('A vendor directory must not read the containing Git HEAD')
    monkeypatch.setattr('framework.provenance.subprocess.run',reject_parent_lookup)
    assert source_revision(repository)==revision


def test_missing_or_wrong_snapshot_record_is_unknown(tmp_path):
    repository=tmp_path/'DocRes'
    repository.mkdir()
    assert source_revision(repository) is None
    (tmp_path/'docres-source.json').write_text(json.dumps({
        'snapshot_directory':'external/Other','revision':'0'*40}))
    assert source_revision(repository) is None


def test_real_upstream_checkout_reports_its_own_revision(tmp_path,monkeypatch):
    repository=tmp_path/'DocRes'
    repository.mkdir()
    (repository/'.git').mkdir()
    revision='1'*40
    def git(command,**kwargs):
        return SimpleNamespace(stdout=str(repository) if command[-1]=='--show-toplevel' else revision)
    monkeypatch.setattr('framework.provenance.subprocess.run',git)
    assert source_revision(repository)==revision
