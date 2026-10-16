import json
import hashlib
from pathlib import Path
import pytest
from verdantrock_leads.cli import main


@pytest.mark.parametrize('args',[
    ['acra','status'],['acra','providers'],['acra','datasets'],['acra','ssic'],['acra','preflight'],
    ['acra','search-preview'],['acra','search','--dry-run'],['acra','candidates'],['acra','quality-report']])
def test_acra_read_commands_never_call_network_or_write_database(tmp_path,monkeypatch,capsys,args):
    import requests
    import verdantrock_leads.cli as cli
    from test_task5_2_acra_service import setup_db
    from verdantrock_leads.config import load_config
    engine,_,_=setup_db(tmp_path);app=load_config('config');app.app.database_url=f'sqlite:///{(tmp_path/"test.sqlite3").as_posix()}'
    monkeypatch.setattr(cli,'load_config',lambda _:app)
    def forbidden(*a,**kw):raise AssertionError('No network permitted')
    monkeypatch.setattr(requests.Session,'request',forbidden)
    path=tmp_path/'test.sqlite3';before=hashlib.sha256(path.read_bytes()).hexdigest()
    assert main(args)==0
    data=json.loads(capsys.readouterr().out)
    assert data['network_requests']==0 and hashlib.sha256(path.read_bytes()).hexdigest()==before

def test_execute_without_authorization_cannot_issue_request(tmp_path,monkeypatch,capsys):
    import requests
    def forbidden(*a,**kw):raise AssertionError('Network forbidden')
    monkeypatch.setattr(requests.Session,'request',forbidden)
    assert main(['acra','search','--execute'])==2
    assert json.loads(capsys.readouterr().out)['error_code']=='authorization_required'

def test_quality_unknown_not_fabricated_business_results(tmp_path):
    from test_task5_2_acra_service import setup_db
    from verdantrock_leads.b2b_sources.acra.quality import registry_quality
    engine,c,_=setup_db(tmp_path)
    result=registry_quality(tmp_path/'test.sqlite3',c)
    assert result['real_data_status']=='not_queried' and result['actual_requests']==0
    assert result['real_trial_metrics']['ssic_matched'] is None
    assert result['stored_candidates']==0 and result['precision'] is None and result['recall'] is None

def test_cli_errors_do_not_echo_untrusted_authorization_file(tmp_path,capsys):
    file=tmp_path/'unsafe.json';file.write_text('{"api_key":"DO NOT ECHO THIS"}',encoding='utf-8')
    assert main(['acra','search','--execute','--authorization-file',str(file)])==2
    out=capsys.readouterr().out
    assert 'DO NOT ECHO' not in out and json.loads(out)['error_code']=='invalid_authorization'


def test_missing_database_reports_safe_error_without_creating_file(tmp_path,monkeypatch,capsys):
    import verdantrock_leads.cli as cli
    from verdantrock_leads.config import load_config
    app=load_config('config');path=tmp_path/'absent.sqlite3';app.app.database_url=f'sqlite:///{path.as_posix()}'
    monkeypatch.setattr(cli,'load_config',lambda _:app)
    assert main(['acra','quality-report'])==2
    assert json.loads(capsys.readouterr().out)['error_code']=='database_or_file_error'
    assert not path.exists()


def test_failed_search_is_unverified_instead_of_successful_zero_matches(tmp_path):
    from test_task5_2_acra_service import setup_db,auth,execute_pilot,Wire,Response
    from verdantrock_leads.b2b_sources.acra.quality import registry_quality
    engine,c,_=setup_db(tmp_path)
    wire=Wire([Response(),Response(409)])
    result=execute_pilot(engine,c,auth(c),session=wire,sleeper=lambda _:None)
    assert result['actual_requests']==2 and result['error_code']=='api_http_error'
    quality=registry_quality(tmp_path/'test.sqlite3',c)
    assert quality['actual_requests']==2 and quality['stored_candidates']==0
    assert quality['real_trial_metrics']['returned_records']==0
    assert quality['real_trial_metrics']['ssic_matched'] is None
    assert quality['real_trial_metrics']['valid_uen'] is None
    assert quality['business_metrics_available'] is False
    assert quality['real_data_status']=='attempted_no_valid_search_response'


def test_valid_empty_search_can_report_observed_zero_matches(tmp_path):
    from test_task5_2_acra_service import setup_db,auth,execute_pilot,Wire,Response
    from test_task5_2_acra_adapter import page
    from verdantrock_leads.b2b_sources.acra.quality import registry_quality
    engine,c,_=setup_db(tmp_path)
    wire=Wire([Response(),Response(payload=page([])),Response(payload=page([]))])
    result=execute_pilot(engine,c,auth(c),session=wire,sleeper=lambda _:None)
    assert result['status']=='completed_bounded'
    quality=registry_quality(tmp_path/'test.sqlite3',c)
    assert quality['business_metrics_available'] is True
    assert quality['real_data_status']=='queried'
    assert quality['real_trial_metrics']['ssic_matched']==0
