"""Synthetic temporary-only delivery controls; never reads a real result/model."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

spec=importlib.util.spec_from_file_location('delivery',Path(__file__).with_name('deliver.py'))
d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
def save(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(d.encoded(v))

class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='ece253-synthetic-delivery-test-');r=Path(self.tmp.name).resolve()
        self.a=SimpleNamespace(study=r/'durable',report_dir=r/'display',baseline_store=r/'parent',postflight=r/'POST.json',figure_review=r/'fig-review.json',repo=r/'repo',report_source=r/'tools/report.py',report_test_proof=r/'report-tests.json',storage_proof=None,execute=False)
        a=self.a;a.report_source.parent.mkdir(parents=True);a.report_source.write_text('# synthetic fixture only\n')
        rows=[];records=[];old=[]
        for cohort,n in [('legacy_real11',11),('extension_real14',14),('mixed3',3)]:
            for i in range(n):
                sid=f'{cohort}-{i}';condition=('tilt_medium' if i<3 else 'tilt_strong' if i<5 else 'clear') if cohort=='legacy_real11' else ('clear' if i<4 else 'shadow_hard')
                row=dict(sample_id=sid,page_id=f'p{i%3}' if cohort!='extension_real14' else f'e{i%4}',cohort=cohort,capture_condition=condition)
                rows.append(row)
                for m in d.METHODS:
                    base=dict(**row,method=m,reference=['Synthetic fixture.'],prediction=['Synthetic fixture.'],status='ok',reference_line_count=1,detected_line_count=1,crop_keys=['test-key'],char_errors=1,char_count=10,word_errors=1,word_count=2,cer=.1,wer=.5,raw_cer=.2,raw_wer=.5)
                    old.append(base)
                    records.append(dict(base,baseline_study=str(d.DECLARED_PARENT),baseline_metrics={k:base[k] for k in ('cer','wer','char_errors','char_count','word_errors','word_count')},detector_diagnostics={'large':'omitted'}))
        self.rows=rows;self.records=records;self.old=old
        run={'source_sha256':{'algorithm.py':'frozen-source-hash'},'numeric_changed_sources':['line_extent.py'],'numeric_added_sources':['paper_domain.py'],'artifact_sha256':{}}
        save(a.study/'evaluation/run.json',run);save(a.study/'freeze.json',{'run_before_ocr':run});save(a.study/'manifest.json',{'records':rows});save(a.study/'protocol.json',{'role':'synthetic temporary fixture only'})
        save(a.baseline_store/'evaluation/run.json',{'artifact_sha256':{}});save(a.baseline_store/'evaluation/results.json',{'records':old})
        save(a.study/'baseline-provenance.json',{'parent_study':str(d.DECLARED_PARENT),'parent_run_sha256':d.sha(a.baseline_store/'evaluation/run.json'),'anchored_files_sha256':{'evaluation/results.json':d.sha(a.baseline_store/'evaluation/results.json')}})
        oldindex={(r['sample_id'],r['method']):r for r in old};pairs=[];summary=[]
        for subset in (*d.COHORTS,'legacy_five_tilts','legacy_medium3','extension_clear4','extension_shadow10'):
            ids={r['sample_id'] for r in rows if d.in_subset(r,subset)}
            for m in d.METHODS:
                group=[r for r in records if r['sample_id'] in ids and r['method']==m];b=d.counts([oldindex[r['sample_id'],m] for r in group]);n=d.counts(group)
                ref=len(group);pairs.append(dict(subset=subset,method=m,before=b,after=n,reference_rows=ref,before_rows=ref,after_rows=ref,before_failures=0,after_failures=0,better=0,same=ref,worse=0))
                summary.append(dict(subset=subset,method=m,**n,better_than_v8=0,same_as_v8=ref,worse_than_v8=0))
        save(a.study/'evaluation/results.json',{'records':records,'summary':summary})
        save(a.report_dir/'report-data.json',{'summary':pairs})
        results_sha=d.sha(a.study/'evaluation/results.json');freeze_sha=d.sha(a.study/'freeze.json')
        receipt=dict(status='completed',results_sha256=results_sha,freeze_sha256=freeze_sha,new_unique_ocr_crops=0,actual_model_path='/synthetic/model',actual_torch_path='/synthetic/torch',actual_transformers_path='/synthetic/transformers',recognize_body_perf_seconds=1.,internal_ocr_loop_and_scoring_seconds=.5,utc_span_seconds=1.,body_timer_scope='synthetic fixture only')
        save(a.study/'recognition-attempt-001.json',receipt)
        save(a.postflight,dict(status='passed',results_sha256=results_sha,freeze_sha256=freeze_sha,records=168,summary_rows=42,all_seven_pages_development=True,numerical_sources_fresh_SHA=1,crop_RGB_keys_checked=0,frozen_files_fresh_SHA=0))
        log=a.study/'audit/tests.log';log.parent.mkdir(parents=True);log.write_text('synthetic409 passed in 1.00s\n')
        save(a.study/'audit/test-verification.json',dict(tests_passed=409,exit_code=0,source_and_test_set_unchanged_during_suite=True,numerical_sources_match_final_candidate=True,source_and_test_files_sha256=run['source_sha256'],tests_log_sha256=d.sha(log)))
        save(a.report_test_proof,dict(tests_passed=11,exit_code=0,report_sha256=d.sha(a.report_source)))
        (a.report_dir/'REPORT.html').write_text('<!doctype html><p>Synthetic fixture only</p>')
        save(a.report_dir/'html-verification.json',dict(passed=True,broken_links=0,all_linked_png_crc_checked=True,report_sha256=d.sha(a.report_dir/'REPORT.html'),report_source_sha256=d.sha(a.report_source),tests_passed=409,test_log_sha256=d.sha(log),actual_study_read_path=str(a.study)))
        figs=[]
        for name in d.FIGURES:
            path=a.report_dir/'figures'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'synthetic display bytes; CRC is a mocked upstream proof')
            figs.append(dict(path='figures/'+name,sha256=d.sha(path)))
        save(a.figure_review,dict(status='passed',report_sha256=d.sha(a.report_dir/'REPORT.html'),figures=figs))
        for name in ('timing-review.json','report-evidence-inputs.json'):save(a.report_dir/name,{'fixture':True})
        for rel in ('README.md','TODO.md','geometry_correction/README.md'):
            p=a.repo/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('# Existing history\n\nV8 history remains byte for byte.\n')
    def tearDown(self):self.tmp.cleanup()
    def test_complete_synthetic_gate_and_no_write_default(self):
        result=d.verify_inputs(self.a);proof=d.publish(self.a,result)
        self.assertEqual(proof['status'],'gates_passed_not_written');self.assertFalse((self.a.repo/d.DEST).exists())
    def test_incomplete_receipt_and_failed_POST_refused(self):
        path=self.a.study/'recognition-attempt-001.json';r=d.read(path);r['status']='running';save(path,r)
        with self.assertRaises(AssertionError):d.verify_inputs(self.a)
        self.assertFalse((self.a.repo/d.DEST).exists())
    def test_POST_results_mismatch_refused(self):
        post=d.read(self.a.postflight);post['results_sha256']='wrong';save(self.a.postflight,post)
        with self.assertRaises(AssertionError):d.verify_inputs(self.a)
    def test_missing_or_unreviewed_figure_refused(self):
        f=d.read(self.a.figure_review);f['figures'].pop();save(self.a.figure_review,f)
        with self.assertRaises(AssertionError):d.verify_inputs(self.a)
    def test_changed_before_summary_refused(self):
        p=self.a.report_dir/'report-data.json';x=d.read(p);x['summary'][0]['before']['char_errors']+=1;save(p,x)
        with self.assertRaises(AssertionError):d.verify_inputs(self.a)
    def test_freeze_source_and_test_proof_must_agree(self):
        p=self.a.study/'audit/test-verification.json';x=d.read(p);x['source_and_test_files_sha256']['algorithm.py']='wrong';save(p,x)
        with self.assertRaises(AssertionError):d.verify_inputs(self.a)
    def change_frozen_payload(self,name,payload=None):
        path=self.a.study/name
        if payload is not None:path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(payload)
        run=d.read(self.a.study/'evaluation/run.json');run['artifact_sha256'][name]='0'*64
        save(self.a.study/'evaluation/run.json',run);save(self.a.study/'freeze.json',{'run_before_ocr':run})
        for receiptpath in (self.a.study/'recognition-attempt-001.json',self.a.postflight):
            item=d.read(receiptpath);item['freeze_sha256']=d.sha(self.a.study/'freeze.json')
            if receiptpath==self.a.postflight:item['frozen_files_fresh_SHA']=1
            save(receiptpath,item)
    def test_missing_frozen_payload_refused_before_publication(self):
        self.change_frozen_payload('evaluation/frozen-source/MISSING.py')
        with self.assertRaises(FileNotFoundError):d.verify_inputs(self.a)
        self.assertFalse((self.a.repo/d.DEST).exists())
    def test_changed_frozen_payload_refused_before_publication(self):
        self.change_frozen_payload('evaluation/frozen-source/changed.py',b'exists but wrong encoded bytes')
        with self.assertRaises(AssertionError):d.verify_inputs(self.a)
        self.assertFalse((self.a.repo/d.DEST).exists())
    def test_raw_and_WER_only_regressions_not_hidden(self):
        old={(r['sample_id'],r['method']):r for r in self.old};current=copy.deepcopy(self.records[:2]);current[0]['raw_cer']+=.01;current[1]['wer']+=.1
        out=d.paired_regressions(current,old);self.assertEqual(len(out),2);self.assertEqual(out[0]['regression_fields'],['raw_cer']);self.assertEqual(out[1]['regression_fields'],['wer'])
    def test_progress_prepending_preserves_history_and_is_idempotent(self):
        old='# title\n\nV8 362 tests\n';new=d.prepend_preserving(old,'new V9 409 project +11 separate')
        self.assertEqual(new.replace('new V9 409 project +11 separate\n\n',''),old);self.assertEqual(d.prepend_preserving(new,'new V9 409 project +11 separate'),new)
    def test_every_cohort_and_secondary_subset_remains_separate(self):
        data=d.verify_inputs(self.a);text=d.results_markdown(self.a,data,[])
        for name in d.TITLES.values():self.assertIn(name,text)
        self.assertEqual(text.count('| 分支 | CER V8→V9 |'),7)
        self.assertIn('409项项目测试',text);self.assertIn('11项报告存储辅助测试',text)
        self.assertIn('顶部目录',text);self.assertIn('不称其原PNG编码全部属于新执行',text);self.assertIn('不能把raw-only变化全部解释为格式差异',text)
    def test_fixture_only_execute_delivers_all_records_and_preserves_history(self):
        data=d.verify_inputs(self.a);self.a.execute=True
        old=(self.a.repo/'README.md').read_text();proof=d.publish(self.a,data)
        self.assertEqual(proof['status'],'passed');self.assertEqual(proof['records'],168);self.assertEqual(proof['summary_rows'],42)
        self.assertEqual(len(d.read(self.a.repo/d.DEST/'records.json')['records']),168)
        self.assertEqual(len(d.read(self.a.repo/d.DEST/'report-summary.json')['summary']),42)
        current=(self.a.repo/'README.md').read_text();entry=d.progress_entry(data,'geometry_correction/CROSS_PAGE_V9_RESULTS.md')
        self.assertEqual(current.replace(entry+'\n\n','',1),old)
        self.assertEqual(d.sha(self.a.repo/d.DEST/'run.json'),d.sha(self.a.study/'evaluation/run.json'))
        for rel,digest in proof['delivered_sha256'].items():self.assertEqual(d.sha(self.a.repo/rel),digest)
    def test_conflicting_existing_artifact_refused_before_any_write(self):
        data=d.verify_inputs(self.a);dest=self.a.repo/d.DEST/'run.json';dest.parent.mkdir(parents=True);dest.write_text('unrelated')
        self.a.execute=True
        before=(self.a.repo/'README.md').read_bytes()
        with self.assertRaises(AssertionError):d.publish(self.a,data)
        self.assertEqual((self.a.repo/'README.md').read_bytes(),before);self.assertEqual(dest.read_text(),'unrelated')

if __name__=='__main__':unittest.main(verbosity=2)
