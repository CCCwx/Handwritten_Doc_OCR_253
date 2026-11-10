import json

import pytest

from deblurring.study import METHODS,digest_file,freeze_selection,restore_split,tune


def test_frozen_parameters_refuse_changed_sample_manifest(tmp_path):
    samples=tmp_path/'samples.json'
    samples.write_text('{"samples": []}',encoding='utf-8')
    tuning=tmp_path/'tuning';tuning.mkdir()
    (tuning/'frozen_parameters.json').write_text('{"samples_sha256":"old"}',encoding='utf-8')
    with pytest.raises(ValueError,match='different sample'):
        tune(samples,tuning)


def test_test_page_cannot_overlap_parameter_tuning(tmp_path):
    samples=tmp_path/'samples.json'
    samples.write_text(json.dumps({'samples':[{'page_id':'p1','split':'test'}]}),encoding='utf-8')
    parameters=tmp_path/'parameters.json'
    parameters.write_text(json.dumps({'samples_sha256':digest_file(samples),'tuning_page_ids':['p1']}),encoding='utf-8')
    with pytest.raises(ValueError,match='leaked'):
        restore_split(samples,parameters,tmp_path/'out','test')


def test_test_requires_prior_selection(tmp_path):
    samples=tmp_path/'samples.json'
    samples.write_text(json.dumps({'samples':[{'page_id':'p3','split':'test'}]}),encoding='utf-8')
    parameters=tmp_path/'parameters.json'
    parameters.write_text(json.dumps({'samples_sha256':digest_file(samples),'tuning_page_ids':['p1']}),encoding='utf-8')
    with pytest.raises(ValueError,match='Freeze tuning-based'):
        restore_split(samples,parameters,tmp_path/'out','test')


def test_selection_uses_tuning_counts_and_records_provenance(tmp_path):
    rows=[{'split':'tuning','dataset':'real','method':m,'char_count':100,'char_errors':i}
          for i,m in enumerate(METHODS)]
    metrics=tmp_path/'metrics_tuning.json'
    metrics.write_text(json.dumps(rows),encoding='utf-8')
    (tmp_path/'tuning').mkdir()
    params=tmp_path/'tuning/frozen_parameters.json'
    params.write_text('{}',encoding='utf-8')
    selected=freeze_selection(tmp_path)
    assert selected['selected_overall']=='none'
    assert selected['selected_classical']=='rl_fixed'
    assert selected['parameters_sha256']==digest_file(params)
    assert selected['tuning_metrics_sha256']==digest_file(metrics)
    rows[0]['split']='test'
    metrics.write_text(json.dumps(rows),encoding='utf-8')
    with pytest.raises(ValueError,match='non-tuning'):
        freeze_selection(tmp_path)


def test_report_aggregate_uses_edit_counts_not_average_percentages():
    pytest.importorskip('matplotlib')
    from deblurring.report import aggregate
    rows=[{'method':'m','page_id':'p1','char_count':1,'char_errors':1,'word_count':1,'word_errors':1,
           'raw_cer':1.,'psnr_db':None,'ssim':None,'elapsed_ms':10},
          {'method':'m','page_id':'p2','char_count':99,'char_errors':9,'word_count':9,'word_errors':0,
           'raw_cer':.1,'psnr_db':None,'ssim':None,'elapsed_ms':20}]
    result=aggregate(rows,'m')
    assert result['cer']==pytest.approx(.1)
    assert result['wer']==pytest.approx(.1)
    assert result['pages']==2
