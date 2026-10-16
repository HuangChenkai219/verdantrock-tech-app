"""Planning must not issue queries or mutate data; execution must claim once."""
import hashlib
import json
from pathlib import Path
import sqlite3
from datetime import datetime, timezone, timedelta
import pytest
from shapely.geometry import box, mapping


def setup(tmp_path):
    from verdantrock_leads.search_planning.catalog import load_catalog, BoundaryMetadata
    from verdantrock_leads.config import load_config
    from verdantrock_leads.multi_source.config import load_provider_config
    from verdantrock_leads.multi_source.service import migrate
    c=load_catalog('config'); config=load_config('config'); providers=load_provider_config('config')
    config.app.database_url=f'sqlite:///{(tmp_path/"formal.sqlite3").as_posix()}'
    config.app.log_dir=str(tmp_path/'logs')
    providers.providers['osm'].options['database']=str(tmp_path/'osm.sqlite3')
    migrate(config)
    area=c.area('Singapore','SG'); path=tmp_path/'polygon.json'
    content=json.dumps(mapping(box(103.7,1.2,103.9,1.4))).encode(); path.write_bytes(content)
    area.boundary=BoundaryMetadata(source_url='https://www.geoboundaries.org/api/current/gbOpen/SGP/ADM0/',
        source_id='test-boundary',version='test',license='ODbL-1.0',source_license='ODbL-1.0',attribution='test fixture only',
        updated_at='2026-10-12',represented_year='2026',geometry_path=str(path),geometry_sha256=hashlib.sha256(content).hexdigest(),
        bbox=(103.7,1.2,103.9,1.4),validated=True)
    area.status='configured'
    return c,config,providers


def rule(c,provider='osm',**kw):
    from verdantrock_leads.search_planning.rules import SearchRule
    return SearchRule(country_id=c.country('SG').id,area_id=c.area('Singapore','SG').id,
        industry_id='ready_mix_concrete_manufacturer',keyword_group_id='ready_mix_concrete_manufacturer',provider_id=provider,**kw)


def test_migration_adds_only_new_planning_tables(tmp_path):
    c,config,p=setup(tmp_path)
    con=sqlite3.connect(tmp_path/'formal.sqlite3')
    assert con.execute('SELECT version_num FROM alembic_version').fetchone()[0]=='0007'
    assert con.execute('SELECT count(*) FROM companies').fetchone()[0]==0
    assert {'planning_rules','planning_executions'} <= {x[0] for x in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    con.close()


def test_duplicate_rule_conflict_and_edit_history(tmp_path):
    from verdantrock_leads.search_planning.rules import RuleStore
    c,config,p=setup(tmp_path); store=RuleStore(tmp_path/'formal.sqlite3',c,p)
    r=rule(c); store.save(r)
    with pytest.raises(ValueError,match='duplicate|conflict'): store.save(rule(c,max_records=80))
    data=r.model_dump(); data['max_records']=80
    edited=store.update(r.id,{'max_records':80})
    assert edited.rule_version==2
    assert edited.id==r.id
    assert store.list()[0].max_records==80


def test_invalid_rule_reference_and_copy_duplicate(tmp_path):
    from verdantrock_leads.search_planning.rules import RuleStore
    c,config,p=setup(tmp_path); store=RuleStore(tmp_path/'formal.sqlite3',c,p)
    invalid=rule(c);invalid.industry_id='invalid'
    with pytest.raises(ValueError,match='industry'): store.save(invalid)
    r=rule(c);store.save(r)
    with pytest.raises(ValueError,match='duplicate'):store.copy(r.id,{})


def test_paused_country_is_blocked_even_if_enable_flag_remains_true(tmp_path):
    from verdantrock_leads.search_planning.planner import plan
    c,config,p=setup(tmp_path);c.country('SG').status='paused'
    a=plan(c,p,[rule(c)],tmp_path/'formal.sqlite3')
    assert 'configuration_disabled' in a['tasks'][0]['blocked_reasons']


def test_modified_execution_parameters_are_rejected(tmp_path):
    from verdantrock_leads.search_planning.rules import RuleStore
    from verdantrock_leads.search_planning.planner import plan
    from verdantrock_leads.search_planning.executor import execute
    c,config,p=setup(tmp_path);r=rule(c);RuleStore(tmp_path/'formal.sqlite3',c,p).save(r)
    task=plan(c,p,[r],tmp_path/'formal.sqlite3')['tasks'][0]
    task['expected_resource_limit']['max_records']=5000
    with pytest.raises(ValueError,match='parameters'):execute(c,config,p,task)


def test_missing_migration_does_not_create_database_on_rule_edit(tmp_path):
    from verdantrock_leads.search_planning.rules import RuleStore
    c,config,p=setup(tmp_path);path=tmp_path/'absent.sqlite3'
    with pytest.raises(ValueError,match='init-db'):RuleStore(path,c,p).save(rule(c))
    assert not path.exists()


def test_readonly_dry_run_stable_ids_and_provider_semantics(tmp_path):
    from verdantrock_leads.search_planning.planner import plan
    c,config,p=setup(tmp_path); before=(tmp_path/'formal.sqlite3').read_bytes()
    r=rule(c); a=plan(c,p,[r],tmp_path/'formal.sqlite3',max_tiles=1)
    b=plan(c,p,[r],tmp_path/'formal.sqlite3',max_tiles=1)
    assert a['tasks'][0]['task_id']==b['tasks'][0]['task_id']
    assert a['tasks'][0]['task_status']=='ready'
    assert a['tasks'][0]['query_strategy']=='osm_tags'
    assert a['tasks'][0]['estimated_cost']==0
    assert a['coverage'][0]['unselected_tiles']
    assert (tmp_path/'formal.sqlite3').read_bytes()==before


def test_spatial_sources_coalesce_industries_not_duplicate_downloads(tmp_path):
    from verdantrock_leads.search_planning.planner import plan
    c,config,p=setup(tmp_path); first=rule(c)
    data=first.model_dump(); data.pop('id'); data['industry_id']='concrete_batching_plant'; data['keyword_group_id']='concrete_batching_plant'
    from verdantrock_leads.search_planning.rules import SearchRule
    a=plan(c,p,[first,SearchRule(**data)],tmp_path/'formal.sqlite3',max_tiles=1)
    assert len(a['tasks'])==1
    assert len(a['tasks'][0]['industry_scope'])==2


def test_google_never_becomes_executable(tmp_path):
    from verdantrock_leads.search_planning.planner import plan
    from verdantrock_leads.search_planning.executor import execute
    c,config,p=setup(tmp_path); a=plan(c,p,[rule(c,'google_places')],tmp_path/'formal.sqlite3',max_tiles=1)
    assert 'requires_new_google_authorization' in a['tasks'][0]['blocked_reasons']
    with pytest.raises(ValueError,match='google'): execute(c,config,p,a['tasks'][0])
    assert sqlite3.connect(tmp_path/'formal.sqlite3').execute('SELECT count(*) FROM provider_usage').fetchone()[0]==0


@pytest.mark.parametrize('problem', ['boundary','hash','license','quota','frequency','record_limit'])
def test_planner_blocks_unsafe_or_unavailable_tasks(tmp_path,problem):
    from verdantrock_leads.search_planning.planner import plan
    c,config,p=setup(tmp_path); r=rule(c)
    if problem=='boundary': c.area(r.area_id).boundary=None
    if problem=='hash': Path(c.area(r.area_id).boundary.geometry_path).write_text('{}')
    if problem=='license': c.area(r.area_id).boundary.license='unknown'
    if problem=='quota': p.limits['osm'].max_requests_per_day=1; insert_usage(tmp_path/'formal.sqlite3','osm',0)
    if problem=='frequency': r.next_eligible_at=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
    if problem=='record_limit': r.max_records=5000
    a=plan(c,p,[r],tmp_path/'formal.sqlite3',max_tiles=1)
    assert a['tasks'][0]['blocked_reasons']


def insert_usage(path,provider,cost):
    with sqlite3.connect(path) as con:
        con.execute('INSERT INTO provider_usage(provider,run_id,created_at,operation,sku,cost_microusd,status) VALUES (?,?,?,?,?,?,?)',
            (provider,'historic',datetime.now(timezone.utc).isoformat(),'search','test',cost,'ok'))


def test_shared_monthly_budget_is_checked_before_plan(tmp_path):
    from verdantrock_leads.search_planning.planner import plan
    c,config,p=setup(tmp_path); insert_usage(tmp_path/'formal.sqlite3','google_places',1000000)
    a=plan(c,p,[rule(c,'google_places')],tmp_path/'formal.sqlite3',max_tiles=1)
    assert 'monthly_budget' in a['tasks'][0]['blocked_reasons']


def test_claim_once_persists_empty_real_style_result_without_touching_google(tmp_path):
    from verdantrock_leads.search_planning.rules import RuleStore
    from verdantrock_leads.search_planning.planner import plan
    from verdantrock_leads.search_planning.executor import execute
    from verdantrock_leads.multi_source.types import SearchBatch
    c,config,p=setup(tmp_path); r=rule(c); store=RuleStore(tmp_path/'formal.sqlite3',c,p);store.save(r)
    a=plan(c,p,[r],tmp_path/'formal.sqlite3',max_tiles=1); task=a['tasks'][0]
    class Adapter:
        def search(self,request): return SearchBatch(returned=0,queries=1,exhaustive=True,source_version='offline fixture')
    result=execute(c,config,p,task,adapter=Adapter())
    assert result['returned_candidates']==0
    with pytest.raises(ValueError,match='already|claimed'): execute(c,config,p,task,adapter=Adapter())
    with pytest.raises(ValueError,match='history'): store.delete(r.id)
    assert store.list()[0].last_run_at


def test_missing_database_preview_does_not_create_file(tmp_path):
    from verdantrock_leads.search_planning.planner import plan
    c,config,p=setup(tmp_path); path=tmp_path/'absent.sqlite3'
    plan(c,p,[rule(c)],path,max_tiles=1)
    assert not path.exists()


def test_rules_generate_bounded_cartesian_product(tmp_path):
    from verdantrock_leads.search_planning.rules import generate_rules
    c,config,p=setup(tmp_path)
    rules=generate_rules(c,p,['SG'],[c.area('Singapore','SG').id],['ready_mix_concrete_manufacturer'],['osm','overture'])
    assert len(rules)==2
    assert len({r.id for r in rules})==2
    with pytest.raises(ValueError,match='limit'):
        generate_rules(c,p,['SG'],[c.area('Singapore','SG').id],[x.id for x in c.industries],['osm','overture','google_places'],limit=5)


@pytest.mark.parametrize('disabled', ['rule', 'industry'])
def test_disabled_rule_does_not_block_active_industry(tmp_path,disabled):
    from verdantrock_leads.search_planning.rules import SearchRule
    from verdantrock_leads.search_planning.planner import plan
    c,config,p=setup(tmp_path); active=rule(c)
    data=active.model_dump(exclude={'id'})
    data.update(industry_id='concrete_batching_plant',keyword_group_id='concrete_batching_plant')
    inactive=SearchRule(**data)
    if disabled=='rule':inactive.enabled=False
    else:c.industry(inactive.industry_id).enabled=False
    result=plan(c,p,[active,inactive],tmp_path/'formal.sqlite3')
    assert result['ready_count']==1
    assert result['tasks'][0]['rule_ids']==[active.id]
    assert result['excluded_rules']==[{'rule_id':inactive.id,'reason':'configuration_disabled'}]


@pytest.mark.parametrize('selection', ['ready mix concrete', 'READY MIX CONCRETE'])
def test_execution_uses_exact_planned_positive_keywords(tmp_path,selection):
    from verdantrock_leads.search_planning.planner import plan
    from verdantrock_leads.search_planning.executor import classifier_config
    c,config,p=setup(tmp_path);r=rule(c,keywords=[selection])
    task=plan(c,p,[r],tmp_path/'formal.sqlite3')['tasks'][0]
    assert task['task_status']=='ready'
    effective=classifier_config(c,config,task)
    actual=[word for industry in effective.industries for words in industry.keywords.values() for word in words]
    assert actual==['ready mix concrete']
    # Exclusion rules remain active even with a narrow positive selection.
    assert any(industry.exclude for industry in effective.industries)


def test_coalesced_same_industry_keeps_each_rule_selection(tmp_path):
    from verdantrock_leads.search_planning.planner import plan
    c,config,p=setup(tmp_path)
    words=c.words('ready_mix_concrete_manufacturer','SG',c.area('Singapore','SG').id)
    first=rule(c,keywords=[words[0].text]); second=rule(c,keywords=[words[1].text])
    task=plan(c,p,[first,second],tmp_path/'formal.sqlite3')['tasks'][0]
    assert {k['text'] for k in task['keywords'][first.industry_id]}=={words[0].text,words[1].text}


@pytest.mark.parametrize('priority_dimension', ['country', 'area', 'rule', 'industry'])
def test_resource_quota_is_allocated_by_priority(tmp_path,priority_dimension):
    from verdantrock_leads.search_planning.catalog import Area
    from verdantrock_leads.search_planning.rules import SearchRule
    from verdantrock_leads.search_planning.planner import plan
    c,config,p=setup(tmp_path); singapore=c.area('Singapore','SG')
    malaysia=Area(country_code='MY',source_id='offline-priority-fixture',name='Priority fixture',
        kind='city',admin_level='ADM1',status='configured',boundary=singapore.boundary.model_copy(deep=True))
    c.areas.append(malaysia)
    low_area,high_area=sorted([singapore,malaysia],key=lambda a:a.id)
    data=rule(c).model_dump(exclude={'id'})
    data.update(country_id=c.country(low_area.country_code).id,area_id=low_area.id)
    low=SearchRule(**data)
    data.update(country_id=c.country(high_area.country_code).id,area_id=high_area.id)
    high=SearchRule(**data)
    if priority_dimension=='country':
        c.country(low_area.country_code).priority=100;c.country(high_area.country_code).priority=0
    elif priority_dimension=='area':low_area.priority=100;high_area.priority=0
    elif priority_dimension=='rule':low.priority=100;high.priority=0
    else:
        low.industry_id='building_materials_supplier';low.keyword_group_id=low.industry_id
    result=plan(c,p,[low,high],tmp_path/'formal.sqlite3')
    ready=[t for t in result['tasks'] if t['task_status']=='ready']
    assert len(ready)==1
    assert ready[0]['rule_ids']==[high.id]
    assert 'plan_request_limit' in next(t for t in result['tasks'] if t['rule_id']==low.id)['blocked_reasons']
