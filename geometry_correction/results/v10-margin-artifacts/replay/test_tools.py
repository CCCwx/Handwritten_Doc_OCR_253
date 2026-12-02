"""Small evaluation-only integrity checks; no extraction or OCR is executed."""
import ast
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent

def module(name):
    spec=importlib.util.spec_from_file_location('v10_'+name,HERE/(name+'.py'))
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value

r=module('run_study');v=module('verify_study');p=module('report')

def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value))

class IntegrityTests(unittest.TestCase):
    def test_runner_and_independent_selftests(self):
        r.self_test();v.self_test()
    def test_fixed_parent_and_seed_identities(self):
        self.assertEqual(r.BASELINE,v.BASELINE);self.assertEqual(r.SEED_ENTRIES,v.SEED_ENTRIES)
        self.assertEqual(r.SEED_ENTRIES,4308);self.assertEqual(r.BASELINE_SHA,v.BASELINE_SHA)
        self.assertEqual(r.BASELINE_SHA['evaluation/results.json'],'fe6e1369a3afe2dfb290bd72ce3c062b5399f5a0e801a4e8ef6275fe4a2ff0e9')
        self.assertEqual(r.EXPECTED,v.MAIN)
    def test_independent_source_has_no_project_or_model_imports(self):
        imports=[]
        for node in ast.walk(ast.parse((HERE/'verify_study.py').read_text())):
            if isinstance(node,ast.Import):imports.extend(x.name for x in node.names)
            elif isinstance(node,ast.ImportFrom):imports.append(node.module or '')
        for prefix in ('framework','geometry_correction','jiwer','torch','transformers','run_study'):
            self.assertFalse(any(x==prefix or x.startswith(prefix+'.') for x in imports),imports)
    def test_single_internal_tab_and_raw_case_remain_scored(self):
        score=v.independent_scores(['I own a pen.'],['i own a pen'])
        self.assertEqual(score['char_errors'],0);self.assertGreater(score['raw_cer'],0)
        self.assertEqual(v.raw_words('a\tb c'),['a\tb','c'])
        self.assertEqual(v.independent_scores(['a'],['a extra extra'])['word_errors'],2)
    def test_three_cohorts_never_pooled_and_failures_keep_denominators(self):
        rows=[dict(sample_id='a',page_id='p',cohort='legacy_real11',capture_condition='tilt_medium'),
              dict(sample_id='b',page_id='q',cohort='extension_real14',capture_condition='clear'),
              dict(sample_id='c',page_id='p',cohort='mixed3',capture_condition='semi')]
        records=[]
        for row in rows:
            for method in r.METHODS:
                score=v.independent_scores(['Full reference'],[])
                records.append(dict(**row,method=method,**score,reference=['Full reference'],reference_line_count=1,
                    guides_page_xy=[],crop_paths=[],crop_keys=[],detected_line_count=0,usable_crop_count=0,
                    status='no_lines',baseline_metrics={'char_errors':0}))
        ours=r.summarize(records,rows);independent=v.independently_grouped(records,rows)
        self.assertEqual(len(ours),42)
        self.assertEqual({(x['subset'],x['method']):x for x in ours},independent)
        self.assertFalse(any(x['subset']=='all' for x in ours))
        for x in ours:
            if x['subset'] in r.COHORTS:
                self.assertEqual(x['char_count'],len('full reference'))
                self.assertEqual(x['detected_lines'],0);self.assertEqual(x['failures'],1)
                self.assertEqual(x['worse_than_v9'],1)
    def test_atomic_json_does_not_leave_partial_target(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'value.json';r.write(path,{'count':3})
            self.assertEqual(r.read(path),{'count':3});self.assertFalse(path.with_name('value.json.writing').exists())
    def test_input_path_escape_is_refused(self):
        for function in (r.parent_file,v.parent_file):
            for value in ('../outside','/absolute'):
                with self.assertRaises(AssertionError):function(value)
    def test_approval_requires_bound_source_freeze_tests_and_images(self):
        with tempfile.TemporaryDirectory() as d:
            study=Path(d);r.write(study/'freeze.json',{'fixed':True})
            r.write(study/'audit/tests.log',{'passed':4});r.write(study/'audit/images.json',{'visually_reviewed':True})
            run={'source_sha256':{'geometry/rows.py':'source-fixed'}}
            approval=dict(status='approved_for_single_final_OCR',freeze_sha256=r.sha(study/'freeze.json'),
                source_sha256=run['source_sha256'],selection_without_candidate_OCR=True,
                tests={'path':'audit/tests.log','sha256':r.sha(study/'audit/tests.log')},
                image_reviews=[{'path':'audit/images.json','sha256':r.sha(study/'audit/images.json')}])
            r.write(study/'pre-ocr-approval.json',approval)
            self.assertEqual(r.check_approval(study,{},run),r.sha(study/'pre-ocr-approval.json'))
            for key,value in [('selection_without_candidate_OCR',False),('source_sha256',{}),('freeze_sha256','wrong'),('image_reviews',[])]:
                bad=dict(approval);bad[key]=value;r.write(study/'pre-ocr-approval.json',bad)
                with self.assertRaises(AssertionError):r.check_approval(study,{},run)
            r.write(study/'pre-ocr-approval.json',approval);r.write(study/'audit/images.json',{'changed':True})
            with self.assertRaises(AssertionError):r.check_approval(study,{},run)
    def test_incomplete_receipt_prevents_result_parsing(self):
        with tempfile.TemporaryDirectory() as d:
            study=Path(d);r.write(study/'recognition-attempt-001.json',{'status':'running'})
            with patch.object(v,'baseline_data',side_effect=RuntimeError('must not read parent/results')):
                with self.assertRaises(AssertionError):v.verify(study,study/'post.json')

class DisplayStorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='ece253-v10-report-test-')
        self.root=Path(self.tmp.name);self.study=self.root/'ordinary-v10';self.parent=self.root/'ordinary-v9';self.output=self.root/'delivery'
        self.relative='evaluation/raw/a/line-01.png'
        self.old=self.parent/self.relative;self.old.parent.mkdir(parents=True);self.old.write_bytes(b'old saved PNG payload')
        self.new=self.study/self.relative;self.new.parent.mkdir(parents=True);self.new.write_bytes(b'new saved PNG payload')
        self.row=dict(sample_id='a',method='raw',baseline_study=str(p.BASELINE))
        save(self.parent/'evaluation/run.json',{'artifact_sha256':{self.relative:p.sha(self.old)}})
        save(self.parent/'evaluation/results.json',{'records':[self.row]})
        save(self.study/'evaluation/run.json',{'artifact_sha256':{self.relative:p.sha(self.new)}})
        save(self.study/'freeze.json',{'run_before_ocr':json.loads((self.study/'evaluation/run.json').read_text())})
        self.provenance=dict(parent_study=str(p.BASELINE),parent_run_sha256=p.sha(self.parent/'evaluation/run.json'),anchored_files_sha256={'evaluation/results.json':p.sha(self.parent/'evaluation/results.json')})
        self.e=p.SavedEvidence(self.provenance,self.study,self.output,self.parent)
    def tearDown(self):self.tmp.cleanup()
    def test_parent_and_current_saved_payloads_are_not_recomputed(self):
        old=self.e.image(self.row,self.relative);new=self.e.current(self.relative)
        self.assertEqual(old.read_bytes(),self.old.read_bytes());self.assertEqual(new.read_bytes(),self.new.read_bytes())
        self.assertNotEqual(old,new);self.assertEqual(self.e.record(self.row),self.row)
    def test_changed_parent_current_output_and_metadata_refused(self):
        self.old.write_bytes(b'wrong old')
        with self.assertRaises(AssertionError):self.e.image(self.row,self.relative)
        self.new.write_bytes(b'wrong new')
        with self.assertRaises(AssertionError):self.e.current(self.relative)
        save(self.parent/'evaluation/results.json',{'records':[]})
        with self.assertRaises(AssertionError):p.SavedEvidence(self.provenance,self.study,self.output,self.parent)
    def test_missing_and_escape_have_no_fallback(self):
        self.old.unlink()
        with self.assertRaises(FileNotFoundError):self.e.image(self.row,self.relative)
        for value in ('../outside','/absolute'):
            with self.assertRaises(AssertionError):self.e.current(value)
        with self.assertRaises(KeyError):self.e.current('evaluation/nonexistent.png')
    def test_metadata_publish_is_exact_and_conflict_refused(self):
        for relative in ('manifest.json','evaluation/results.json','baseline-provenance.json'):
            save(self.study/relative,{'literal':relative,'count':3})
        p.publish_metadata(self.study,self.output);p.publish_metadata(self.study,self.output)
        for relative in ('manifest.json','evaluation/results.json','evaluation/run.json','baseline-provenance.json'):
            self.assertEqual((self.study/relative).read_bytes(),(self.output/relative).read_bytes())
        (self.output/'manifest.json').write_text('unrelated output')
        with self.assertRaises(AssertionError):p.publish_metadata(self.study,self.output)
    def test_development_identity_and_frozen_current_required(self):
        wrong=dict(self.row,baseline_study=str(self.parent))
        with self.assertRaises(AssertionError):self.e.image(wrong,self.relative)
        save(self.study/'evaluation/run.json',{'changed':True})
        with self.assertRaises(AssertionError):p.SavedEvidence(self.provenance,self.study,self.output,self.parent)

if __name__=='__main__':unittest.main(verbosity=2)
