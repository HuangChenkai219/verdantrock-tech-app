"""Saved-authority compilation, isolated and network-free."""
import json
from argparse import Namespace

import pytest

from test_m2_1_provider import environment
from test_m3_2_publication import publication


def compiler(p):
    from verdantrock_leads.management import compilation
    assert hasattr(compilation, 'ConfigurationCompiler'), 'D6 saved configuration compiler missing'
    return compilation.ConfigurationCompiler(p['m'], p['e']['adapter'].router)


def request(p):
    from verdantrock_leads.management.compilation import CompileRequest
    return CompileRequest.model_validate(dict(configurations=[r.model_dump(mode='json') for r in p['draft'].configurations],
        selection=p['draft'].selection.model_dump(mode='json'),limits=p['draft'].limits.model_dump(mode='json')))


def test_saved_compiler_stable_immutable_and_publication_reuses_hash(publication):
    p=publication;c=compiler(p);body=request(p)
    result=c.compile(body,p['actors']['researcher'])
    assert result['compile_hash']==c.compile(body,p['actors']['researcher'])['compile_hash']
    assert result['network_requests']==0 and not result['published']
    result['configurations'][0]['value']['name']='mutated response'
    fresh=c.compile(body,p['actors']['researcher'])
    from verdantrock_leads.lead_collection.contracts import fingerprint
    assert fingerprint({k:v for k,v in fresh.items() if k not in {'compile_id','compile_hash'}})==fresh['compile_hash']
    assert fresh['configurations'][0]['value'].get('name')!='mutated response'
    with p['m'].connect() as con:
        snapshot=p['p']._compile(con,p['draft'],p['actors']['researcher'])
    assert snapshot['compilation']['compile_hash']==fresh['compile_hash']
    assert fingerprint({k:v for k,v in snapshot['compilation'].items() if k not in {'compile_id','compile_hash'}})==fresh['compile_hash']
    assert snapshot['worker_spec']['acra_selection']['code']=='23951'


def test_compiler_rejects_stale_revisions_duplicate_refs_and_country_escape(publication):
    from verdantrock_leads.api.auth import ApiError
    p=publication;c=compiler(p);body=request(p)
    body.configurations[0].revision='999'
    with pytest.raises(ApiError,match='configuration_changed'):c.compile(body,p['actors']['admin'])
    body=request(p);body.configurations.append(body.configurations[0])
    with pytest.raises(ApiError,match='duplicate_configuration_reference'):c.compile(body,p['actors']['admin'])
    body=request(p);actor=p['actors']['admin'].model_copy(update={'countries':['MY']})
    with pytest.raises(ApiError,match='scope_forbidden'):c.compile(body,actor)


def test_parent_bbox_and_unselected_provider_fail_closed(publication):
    from verdantrock_leads.api.auth import ApiError
    from verdantrock_leads.management.contracts import ConfigurationWrite
    p=publication;c=compiler(p);m=p['m'];a=p['actors']['admin']
    old=next(r for r in p['records'] if r['kind']=='configuration:region')
    parent=m.configuration(a,'parent',[ConfigurationWrite(kind='region',value=dict(country_code='SG',key='parent',name='Parent',level='city',bbox=[110,2,111,3]))])
    row=m.configuration(a,'bad-parent',[ConfigurationWrite(kind='region',value=dict(old['value'],key='child',parent_id=parent['id']))])
    body=request(p)
    from verdantrock_leads.management.publication import ConfigRef
    replace=[r for r in p['records'] if r['kind'] in {'configuration:region','configuration:search_rule','configuration:execution_policy'}]
    body.configurations=[ref for ref in body.configurations if str(ref.id) not in {r['id'] for r in replace}]
    for existing in replace:
        if existing['kind']=='configuration:region':continue
        kind=existing['kind'].split(':')[1]
        saved=m.configuration(a,'child-'+kind,[ConfigurationWrite(kind=kind,value=dict(existing['value'],region='child'))])
        body.configurations.append(ConfigRef(id=saved['id'],revision=saved['revision']))
    body.configurations.extend([ConfigRef(id=parent['id'],revision=parent['revision']),ConfigRef(id=row['id'],revision=row['revision'])])
    with pytest.raises(ApiError,match='invalid_parent_bbox'):c.compile(body,a)


def test_legacy_cli_write_refused_before_loading_or_touching_files(tmp_path,capsys):
    from verdantrock_leads.search_planning.cli import handle
    args=Namespace(global_command='country',operation='set',config_dir=str(tmp_path/'missing'),input='unused')
    assert handle(args,{})==2
    value=json.loads(capsys.readouterr().out)
    assert value['error']=='legacy_configuration_write_disabled'
    assert value['replacement']=='POST /v1/experience/compile'
    assert not list(tmp_path.iterdir())


def source_request(p, names=('osm',)):
    from verdantrock_leads.management.contracts import ConfigurationWrite,ConfigRef
    m=p['m'];actor=p['actors']['admin'];body=request(p)
    rule=next(r for r in p['records'] if r['kind']=='configuration:search_rule')
    updated=m.configuration(actor,'source-rule',[ConfigurationWrite(kind='search_rule',value=dict(rule['value'],providers=list(names)))],rule['id'],rule['revision'])
    body.configurations=[ref for ref in body.configurations if str(ref.id) not in {rule['id'],next(r['id'] for r in p['records'] if r['kind']=='configuration:provider')}]
    body.configurations.append(ConfigRef(id=updated['id'],revision=updated['revision']))
    for index,name in enumerate(names):
        row=m.configuration(actor,'source-'+name,[ConfigurationWrite(kind='provider',value=dict(provider=name,country_code='SG',priority=20-index*10,purposes=['place_discovery']))])
        body.configurations.append(ConfigRef(id=row['id'],revision=row['revision']))
    for language,terms in [('en',['concrete']),('zh-CN',['混凝土'])]:
        row=m.configuration(actor,'words-'+language,[ConfigurationWrite(kind='keyword',value=dict(country_code='SG',industry=p['e']['spec'].scope.industries[0],language=language,terms=terms,exclusions=[]))])
        body.configurations.append(ConfigRef(id=row['id'],revision=row['revision']))
    body.selection=None
    return body


def test_compiled_multilingual_exclusions_and_priority_reach_real_offline_filter(publication):
    from verdantrock_leads.lead_collection.provider_protocol import ProviderQuery,run_offline_query
    from verdantrock_leads.management.contracts import ConfigurationWrite
    p=publication;c=compiler(p);body=source_request(p,('osm','overture'))
    snapshot=c.compile(body,p['actors']['admin'])
    assert [t['provider'] for t in snapshot['tasks']]==['overture','osm']
    osm=next(t for t in snapshot['tasks'] if t['provider']=='osm')
    query=ProviderQuery.model_validate(osm['query'])
    batch=run_offline_query(query,'d6.sg.osm.v1')
    assert batch.records and all(r.synthetic for r in batch.records)
    assert query.industry_priority==1 and {g.language for g in query.queries}=={'en','zh-CN'}
    keyword=next(r for r in snapshot['configurations'] if r['kind']=='configuration:keyword' and r['value']['language']=='en')
    row=p['m'].configuration(p['actors']['admin'],'exclude-concrete',[ConfigurationWrite(kind='keyword',value=dict(keyword['value'],exclusions=['concrete']))],keyword['id'],keyword['revision'])
    for ref in body.configurations:
        if str(ref.id)==row['id']:ref.revision=row['revision']
    changed=c.compile(body,p['actors']['admin'])
    second=run_offline_query(ProviderQuery.model_validate(next(t['query'] for t in changed['tasks'] if t['provider']=='osm')),'d6.sg.osm.v1')
    assert len(second.records)<len(batch.records)
    assert changed['compile_hash']!=snapshot['compile_hash']
    assert next(t for t in changed['tasks'] if t['provider']=='osm')['query']['configuration_hash']==changed['configuration_hash']


def test_natural_key_duplicate_and_unallowed_provider_cannot_compile(publication):
    from verdantrock_leads.api.auth import ApiError
    from verdantrock_leads.management.contracts import ConfigurationWrite,ConfigRef
    p=publication;c=compiler(p);body=request(p)
    existing=next(r for r in p['records'] if r['kind']=='configuration:country')
    with pytest.raises(ApiError,match='duplicate_identity'):
        p['m'].configuration(p['actors']['admin'],'duplicate-country',[ConfigurationWrite(kind='country',value=existing['value'])])
    row=p['m'].configuration(p['actors']['admin'],'extra-osm',[ConfigurationWrite(kind='provider',value=dict(country_code='SG',provider='osm',purposes=['place_discovery']))])
    body.configurations.append(ConfigRef(id=row['id'],revision=row['revision']))
    with pytest.raises(ApiError,match='provider_not_admitted'):c.compile(body,p['actors']['admin'])


def test_compile_dto_rejects_inline_authority_and_arbitrary_provider(publication):
    from pydantic import ValidationError
    from verdantrock_leads.management.compilation import CompileRequest
    body=request(publication).model_dump(mode='json')
    with pytest.raises(ValidationError):CompileRequest.model_validate(dict(body,value={'provider':'osm'}))
    body['configurations'][0]['value']={'code':'MY'}
    with pytest.raises(ValidationError):CompileRequest.model_validate(body)


def test_compile_http_permissions_and_saved_revisions(publication):
    from test_m3_api import headers
    p=publication;body=request(p).model_dump(mode='json');client=p['client']
    result=client.post('/v1/experience/compile',json=body,headers=headers(p,'researcher'))
    assert result.status_code==200,result.text
    assert result.json()['data']['compile_hash'] and result.json()['data']['network_requests']==0
    assert client.post('/v1/experience/compile',json=body,headers=headers(p,'readonly')).status_code==403
    body['configurations'][0]['revision']='999'
    result=client.post('/v1/experience/compile',json=body,headers=headers(p,'researcher'))
    assert result.status_code==409 and result.json()['error']['code']=='configuration_changed'
    assert not p['e']['transport'].calls


def test_new_workspace_seed_has_shared_natural_keys_and_no_authority(environment):
    from scripts.d6_environment import seed_configs,compose
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.management.contracts import EmployeeWrite
    from verdantrock_leads.api.auth import Principal
    from verdantrock_leads.management.compilation import ConfigurationCompiler,CompileRequest
    e=environment;m=ManagementService.create(e['tmp']/'management.sqlite3',isolated_root=e['tmp'])
    row=m.bootstrap_employee(EmployeeWrite(issuer='https://fixture.invalid',subject='seed-admin',display_name='Seed admin',role='admin',countries=['SG']))
    actor=Principal(employee_id=row['id'],role='admin',countries=['SG'])
    snapshot=seed_configs(e['tmp'],m,actor)
    worker=compose(e['tmp'])
    assert len(m.list('configuration:search_rule')['items'])==1
    assert not snapshot['approved'] and not snapshot['grants_installed'] and not snapshot['worker_started']
    assert not m.list('publication')['items'] and not m.list('authorization_request')['items']
    c=ConfigurationCompiler(m,worker.provider_registry.adapter.router)
    all_sources=c.compile(CompileRequest.model_validate(snapshot['compile_all']),actor)
    assert all_sources['selected_providers']==['osm','overture']
    for name,value in snapshot['sources'].items():
        single=c.compile(CompileRequest(configurations=value['configurations'],limits=value['limits']),actor)
        assert single['selected_providers']==[name] and single['allowed_providers']==['osm','overture']


def test_legacy_manifest_compares_real_saved_rule_without_migration(publication):
    from verdantrock_leads.search_planning.catalog import load_catalog
    from verdantrock_leads.search_planning.rules import RuleStore,SearchRule
    p=publication;c=compiler(p);body=source_request(p)
    catalog=load_catalog(c.router.directory);trusted=c.router.config.regions['sg_west_tile8'];industry=p['e']['spec'].scope.industries[0]
    old=SearchRule(country_id=catalog.country('SG').id,area_id=trusted.parent_area_id,industry_id=industry,
        keyword_group_id=catalog.industry(industry).keyword_group_id,provider_id='osm')
    rules=RuleStore(c.router.database,catalog,c.router.providers);rules.save(old)
    before=c.router.database.read_bytes()
    compiled=c.compile(body,p['actors']['admin'])
    comparison=compiled['legacy_migration']['comparisons']
    assert any(r['legacy_rule_id']==old.id and r['parent_area_matches'] and r['industry_provider_matches'] for r in comparison)
    assert all(not r['task_equivalence_verified'] and not r['scope_matches'] for r in comparison)
    assert all(not r['automatically_migrated'] for r in comparison)
    assert c.router.database.read_bytes()==before


def test_seed_reuses_c3_natural_keys_only_in_explicit_d6_workspace(publication):
    from scripts.d6_environment import seed_configs
    p=publication;directory=p['e']['tmp'];m=p['m'];old=next(r for r in p['records'] if r['kind']=='configuration:country')
    with pytest.raises(ValueError,match='d6_new_workspace_marker_required'):
        seed_configs(directory,m,p['actors']['admin'])
    assert m.get(old['id'])['revision']==old['revision']
    (directory/'d13-manifest.json').write_text(json.dumps(dict(directory=str(directory.resolve()),d6_mode='offline_compiled')),encoding='utf-8')
    payload=seed_configs(directory,m,p['actors']['admin'])
    country=m.list('configuration:country')['items']
    assert len(country)==1 and country[0]['id']==old['id'] and int(country[0]['revision'])>int(old['revision'])
    assert not payload['grants_installed'] and not m.list('publication')['items']


@pytest.mark.parametrize('source',['osm','overture'])
def test_offline_compiled_publication_worker_authority_and_replay(publication,source):
    from verdantrock_leads.worker.compiled_provider import OfflineCompiledProvider,OfflineCompiledRegistry
    from verdantrock_leads.management.publication import PublicationService,PublicationDraft
    from verdantrock_leads.management.contracts import AuthorizationRequest,ApprovalDecision
    from verdantrock_leads.worker.contracts import TaskSpec,WorkerError
    from verdantrock_leads.worker.runtime import Worker
    from datetime import timedelta
    p=publication;body=source_request(p,(source,));worker=p['e']['service']
    adapter=OfflineCompiledProvider(management=p['m'],config_dir=p['e']['adapter'].router.directory,database=p['e']['adapter'].database)
    worker.provider_registry=OfflineCompiledRegistry(adapter)
    service=PublicationService(p['m'],worker,isolated_root=p['e']['tmp'])
    compiled=compiler(p).compile(body,p['actors']['admin'])
    scope=compiled['scope'];now=worker.clock()
    req=p['m'].request_authorization(p['actors']['researcher'],'offline-request',AuthorizationRequest(scope=scope,valid_from=now-timedelta(seconds=1),valid_until=now+timedelta(days=4),
        maximum_requests=10,maximum_daily_requests=10,maximum_cost_microusd=0,minimum_interval_seconds=86400,
        source_version='discover_then_lock',license_reference='Synthetic offline source review only; no business rights'))
    p['m'].decision(p['actors']['admin'],'offline-request-approve',req['revision'],req['id'],ApprovalDecision(action='approve',reason='Synthetic fixture only, no real source execution'))
    worker.set_source_policy(source,approved=True,license_version=adapter.permission_version)
    draft=PublicationDraft(configurations=body.configurations,authorization_request_id=req['id'],limits=body.limits)
    row=service.draft(p['actors']['researcher'],'offline-draft',draft)
    row=service.validate(p['actors']['researcher'],'offline-validate',row['id'],row['revision'])
    assert row['value']['snapshot']['execution_mode']=='isolated_offline_provider'
    spec=TaskSpec.model_validate(row['value']['snapshot']['worker_spec'])
    with pytest.raises(WorkerError,match='authorization_missing'):worker.create_plan(spec)
    row=service.decide(p['actors']['admin'],'offline-approve',row['id'],row['revision'],'approve','Two-person synthetic source publication')
    row=service.publish(p['actors']['admin'],'offline-publish',row['id'],row['revision'])
    assert not worker.plan(row['value']['worker_plan_id'])['enabled']
    handoff_revision=row['revision']
    row=service.handoff(p['actors']['admin'],'offline-handoff',row['id'],handoff_revision)
    p['e']['now'][0]+=timedelta(seconds=2);assert worker.tick()
    assert Worker(worker).run_once()
    run=worker.history()[0]
    assert run['status']=='completed' and run['receipt']['processed_records']>0
    assert run['receipt']['actual_requests']==0 and worker.budget()['requests']==0
    assert not p['e']['transport'].calls
    assert worker.compiled_result(run['execution_id'])['records']
    assert service.handoff(p['actors']['admin'],'offline-handoff',row['id'],handoff_revision)['id']==row['id']
    assert not worker.tick()
