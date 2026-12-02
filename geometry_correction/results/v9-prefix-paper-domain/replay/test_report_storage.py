import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

MODULE=Path(__file__).with_name('report.py')
spec=importlib.util.spec_from_file_location('v9_report_storage',MODULE)
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)

def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value))

class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='ece253-report-storage-test-')
        self.root=Path(self.tmp.name);self.study=self.root/'ordinary-v9';self.parent=self.root/'ordinary-v8';self.output=self.root/'delivery'
        self.relative='evaluation/raw/a/line-01.png'
        self.old=self.parent/self.relative;self.old.parent.mkdir(parents=True);self.old.write_bytes(b'old saved png bytes')
        self.new=self.study/self.relative;self.new.parent.mkdir(parents=True);self.new.write_bytes(b'current saved png bytes')
        self.row=dict(sample_id='a',method='raw',baseline_study=str(r.BASELINE))
        save(self.parent/'evaluation/run.json',{'artifact_sha256':{self.relative:r.sha(self.old)}})
        save(self.parent/'evaluation/results.json',{'records':[self.row]})
        save(self.study/'evaluation/run.json',{'artifact_sha256':{self.relative:r.sha(self.new)}})
        save(self.study/'freeze.json',{'run_before_ocr':json.loads((self.study/'evaluation/run.json').read_text())})
        self.provenance=dict(parent_study=str(r.BASELINE),parent_run_sha256=r.sha(self.parent/'evaluation/run.json'),anchored_files_sha256={'evaluation/results.json':r.sha(self.parent/'evaluation/results.json')})
        self.e=r.SavedEvidence(self.provenance,self.study,self.output,self.parent)
    def tearDown(self):self.tmp.cleanup()
    def test_parent_alias_keeps_declared_history_and_exact_bytes(self):
        target=self.e.image(self.row,self.relative)
        self.assertEqual(target.read_bytes(),self.old.read_bytes())
        proof=self.e.consumed[str(target.relative_to(self.output))]
        self.assertEqual(proof['parent_study'],str(r.BASELINE));self.assertEqual(proof['actual_read_path'],str(self.old))
        self.assertEqual(self.e.record(self.row),self.row)
    def test_current_alias_and_delivery_are_separate(self):
        target=self.e.current(self.relative)
        self.assertTrue(target.is_relative_to(self.output));self.assertEqual(target.read_bytes(),self.new.read_bytes())
        proof=self.e.consumed[str(target.relative_to(self.output))]
        self.assertEqual(proof['declared_study'],str(r.DECLARED_STUDY));self.assertEqual(proof['actual_read_path'],str(self.new))
    def test_tampered_aliases_and_output_refused(self):
        self.old.write_bytes(b'wrong old')
        with self.assertRaises(AssertionError):self.e.image(self.row,self.relative)
        self.new.write_bytes(b'wrong current')
        with self.assertRaises(AssertionError):self.e.current(self.relative)
        dest=self.root/'mismatch';dest.write_bytes(b'old unrelated bytes')
        with self.assertRaises(AssertionError):r.copy_exact(self.old,dest)
        self.assertEqual(dest.read_bytes(),b'old unrelated bytes')
    def test_parent_identity_and_path_escape_refused(self):
        bad=dict(self.row,baseline_study=str(self.parent))
        with self.assertRaises(AssertionError):self.e.image(bad,self.relative)
        with self.assertRaises(AssertionError):self.e.current('../outside')
        with self.assertRaises(AssertionError):self.e.current('/absolute')
        with self.assertRaises(AssertionError):r.SavedEvidence(dict(self.provenance,parent_study=str(self.parent)),self.study,self.output,self.parent)
    def test_metadata_copied_without_changes_and_conflict_refused(self):
        for rel in ('manifest.json','evaluation/results.json','baseline-provenance.json'):save(self.study/rel,{'literal':rel,'count':123,'value':0.125})
        before={Path(rel):(self.study/rel).read_bytes() for rel in ('manifest.json','evaluation/results.json','evaluation/run.json','baseline-provenance.json')}
        r.publish_metadata(self.study,self.output)
        for rel,value in before.items():self.assertEqual((self.output/rel).read_bytes(),value)
        r.publish_metadata(self.study,self.output)
        (self.output/'manifest.json').write_text('existing distinct')
        with self.assertRaises(AssertionError):r.publish_metadata(self.study,self.output)
    def test_missing_current_key_has_no_fallback(self):
        del self.e.current_run['artifact_sha256'][self.relative]
        with self.assertRaises(KeyError):self.e.current(self.relative)
    def test_missing_parent_alias_has_no_canonical_fallback(self):
        self.old.unlink()
        with self.assertRaises(FileNotFoundError):self.e.image(self.row,self.relative)
    def test_current_run_must_match_frozen_expected(self):
        save(self.study/'evaluation/run.json',{'artifact_sha256':{self.relative:r.sha(self.new)},'changed':'not frozen'})
        with self.assertRaises(AssertionError):r.SavedEvidence(self.provenance,self.study,self.output,self.parent)
    def test_changed_parent_metadata_is_refused(self):
        save(self.parent/'evaluation/results.json',{'records':[]})
        with self.assertRaises(AssertionError):r.SavedEvidence(self.provenance,self.study,self.output,self.parent)
    def test_numeric_aggregate_and_table_code_unchanged(self):
        before=ast.parse(MODULE.with_name('report-before-storage.py').read_text());after=ast.parse(MODULE.read_text())
        for name in ('aggregate','table'):
            get=lambda tree:ast.dump(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name),include_attributes=False)
            self.assertEqual(get(before),get(after))
        for name in ('group_table',):
            get=lambda tree:ast.dump(next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name==name),include_attributes=False)
            self.assertEqual(get(before),get(after))
        get_summary=lambda tree:ast.dump(next(n for n in ast.walk(tree) if isinstance(n,ast.For) and ast.unparse(n.target)=='((subset, method), stored)'),include_attributes=False)
        self.assertEqual(get_summary(before),get_summary(after))
    def test_cli_help_without_model_import(self):
        out=subprocess.check_output([sys.executable,str(MODULE),'--help'],text=True)
        for flag in ('--study','--baseline-store','--output','--test-log'):self.assertIn(flag,out)

if __name__=='__main__':unittest.main(verbosity=2)
