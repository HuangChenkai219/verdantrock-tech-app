from pathlib import Path
import hashlib
import json
import sqlite3
from types import SimpleNamespace
import pytest


def test_quality_readonly_and_identity_separation(tmp_path):
    from verdantrock_leads.b2b_sources.quality import quality_report
    from verdantrock_leads.config import load_config
    from verdantrock_leads.multi_source.config import load_provider_config
    from verdantrock_leads.multi_source.service import migrate
    from verdantrock_leads.multi_source.odbl_store import ODbLStore
    config=load_config('config');providers=load_provider_config('config')
    main=tmp_path/'central.sqlite3';osm=tmp_path/'osm.sqlite3'
    config.app.database_url=f'sqlite:///{main.as_posix()}';providers.providers['osm'].options['database']=str(osm)
    migrate(config);store=ODbLStore(osm)
    from verdantrock_leads.multi_source.types import Candidate
    store.save(Candidate(source_provider='osm',source_record_id='node/1',source_license='ODbL-1.0',country_code='SG',
        metadata={'tags':{'man_made':'works','product':'steel'}}),{'status':'unmatched'},'fixture')
    before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in (main,osm)}
    result=quality_report(config,providers)
    assert result['formal_companies']['entity_candidates']==0
    assert result['osm']['legal_entity_count'] is None and result['google']['industry_quality']=='not_evaluated_restricted_content'
    assert result['osm']['production_product_tag_signals']==1 and result['osm']['target_industry_candidates']==0
    assert result['osm']['target_production_tag_signals']==0  # industrial product is not automatically a target
    assert all(hashlib.sha256(p.read_bytes()).hexdigest()==h for p,h in before.items())


def test_local_precheck_cli_reports_safe_specific_error(tmp_path,capsys):
    from verdantrock_leads.cli import main
    from datetime import datetime,timezone
    import yaml
    path=tmp_path/'fixture.osm.pbf';path.write_bytes(b'bad pbf')
    manifest=tmp_path/'manifest.yaml';manifest.write_text(yaml.safe_dump(dict(source_url='https://example.org/fixture',
        license='ODbL-1.0',attribution='fixture only',downloaded_at=datetime.now(timezone.utc).isoformat(),
        data_version='fixture',sha256=hashlib.sha256(path.read_bytes()).hexdigest(),country_codes=['MY'],synthetic=True)),encoding='utf-8')
    assert main(['sources','osm-file-check','--file',str(path),'--manifest',str(manifest)])==2
    result=json.loads(capsys.readouterr().out)
    assert result['error_code']=='local_pbf_invalid' and 'bad pbf' not in str(result)


def test_compatible_local_search_uses_cached_boundary_only(tmp_path,monkeypatch,capsys):
    from test_task5_planner import setup
    from verdantrock_leads.cli import main
    import verdantrock_leads.cli as root_cli
    import verdantrock_leads.multi_source.cli as source_cli
    import verdantrock_leads.multi_source.offline_cli as offline_cli
    catalog,config,providers=setup(tmp_path);providers.providers['osm'].options['mode']='local'
    monkeypatch.setattr(root_cli,'load_config',lambda _:config)
    monkeypatch.setattr(source_cli,'load_provider_config',lambda _:providers)
    from verdantrock_leads.search_planning.geography import load_boundary
    monkeypatch.setattr(offline_cli,'_boundary',lambda _:load_boundary(catalog.area('Singapore','SG')))
    def forbidden(*a):raise AssertionError('Network-capable boundary path forbidden')
    monkeypatch.setattr(source_cli,'boundary_for',forbidden)
    monkeypatch.setattr(source_cli,'search_source',lambda *a,**kw:dict(status='completed',requests=0))
    assert main(['sources','search','--provider','osm'])==0
    assert json.loads(capsys.readouterr().out)['requests']==0


@pytest.mark.parametrize('args',[['sources','health'],['sources','modes'],['sources','vendors'],
    ['sources','vendor-check','--vendor','foursquare_api'],['sources','capabilities'],
    ['sources','rights','--vendor','sg_acra'],['sources','budget-preview','--vendor','kompass'],
    ['sources','recovery','--task-id','97c6271e-3330-525d-b9d6-debd00e75216','--mode','local'],
    ['sources','dry-run','--country','SG','--region','Singapore','--mode','online']])
def test_cli_new_commands_no_network_no_write(args,monkeypatch,capsys,tmp_path):
    import requests
    from verdantrock_leads.cli import main
    from test_task5_planner import setup
    from verdantrock_leads.multi_source.odbl_store import ODbLStore
    from verdantrock_leads.search_planning.geography import load_boundary
    import verdantrock_leads.cli as root_cli
    import verdantrock_leads.multi_source.cli as source_cli
    import verdantrock_leads.multi_source.offline_cli as offline_cli
    catalog,config,providers=setup(tmp_path);ODbLStore(Path(providers.providers['osm'].options['database']))
    monkeypatch.setattr(root_cli,'load_config',lambda _:config)
    monkeypatch.setattr(source_cli,'load_provider_config',lambda _:providers)
    monkeypatch.setattr(offline_cli,'_boundary',lambda _:load_boundary(catalog.area('Singapore','SG')))
    monkeypatch.setattr(offline_cli,'_historical',lambda *_:dict(task_id='fixture',provider_id='osm',status='stopped',ended_at='2026-10-12T00:00:00Z',error_code='api_http_504',configuration_json='{"geographic_scope":{"bbox":[103.7,1.2,103.9,1.4]}}'))
    paths=[tmp_path/'formal.sqlite3',tmp_path/'osm.sqlite3']
    before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.exists()}
    def forbidden(*a,**kw):raise AssertionError('No network permitted')
    monkeypatch.setattr(requests.Session,'request',forbidden)
    assert main(args)==0
    result=json.loads(capsys.readouterr().out)
    assert result
    assert all(hashlib.sha256(p.read_bytes()).hexdigest()==h for p,h in before.items())


def test_bca_directory_is_visible_for_review_without_network_or_destination_grants(monkeypatch, capsys):
    import requests
    from verdantrock_leads.cli import main

    def forbidden(*args, **kwargs):
        raise AssertionError('No network permitted')

    monkeypatch.setattr(requests.Session, 'request', forbidden)
    assert main(['sources', 'vendor-check', '--vendor', 'sg_bca_contractors']) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['actual_requests'] == 0
    assert result['profile']['enabled'] is False
    assert result['selection']['immediately_integrable'] is False
    assert result['selection']['rights_gate'] is False
    assert result['profile']['crm_storage'] == result['profile']['csv_export'] == 'unknown'
    assert 'uen_no' in result['profile']['data_types']
    assert 'https://data.gov.sg/open-data-licence' in result['profile']['evidence_urls']

    register = json.loads(Path('config/source_admission.disabled.json').read_text(encoding='utf-8'))
    entry, = [row for row in register['candidates'] if row['id'] == 'sg_bca_contractors']
    assert entry['country'] == 'SG'
    assert entry['enabled'] is False and entry['max_requests'] == entry['max_cost_microusd'] == 0
