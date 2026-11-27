"""Offline takeover boundaries; traps fail before any legacy side effect."""
from pathlib import Path
import json,sqlite3
import pytest
from verdantrock_leads.config import load_config
from verdantrock_leads.multi_source.config import load_provider_config,Limits
from verdantrock_leads.multi_source.types import ProviderError,SearchRequest

ROOT=Path(__file__).resolve().parents[1]
from test_d26_4_fence import env as governed_env
@pytest.fixture(autouse=True)
def no_network(monkeypatch):
 def deny(*a,**k):pytest.fail('LRI-01 attempted external I/O')
 monkeypatch.setattr('socket.socket.connect',deny)
 monkeypatch.setattr('socket.socket.connect_ex',deny)
 monkeypatch.setattr('socket.getaddrinfo',deny)
 monkeypatch.setattr('requests.sessions.Session.send',deny)

@pytest.fixture
def config(tmp_path):
 c=load_config(ROOT/'config');c.app.database_url='sqlite:///'+str(tmp_path/'leads.sqlite3');c.app.log_dir=str(tmp_path/'logs');return c

def request():return SearchRequest(country_code='MY',region='Kuala Lumpur',bbox=(101.7,3.1,101.71,3.11),queries=['concrete'])
def trap(*a,**k):pytest.fail('legacy side effect reached before Worker admission')

@pytest.mark.parametrize('provider',['overture','osm','google_places'])
def test_legacy_search_denied_before_database_run_or_budget(config,monkeypatch,provider):
 from verdantrock_leads.multi_source import service
 p=load_provider_config(ROOT/'config');p.providers[provider].enabled=True
 monkeypatch.setattr(service,'database_path',trap)
 with pytest.raises(ProviderError,match='worker_execution_required'):
  service.search_source(config,p,provider,request(),enable_once=True)

@pytest.mark.parametrize('command',['search','google-test','details'])
def test_source_cli_denied_before_boundary_and_credentials(config,monkeypatch,capsys,command):
 from verdantrock_leads.multi_source import cli
 from verdantrock_leads.cli import main
 monkeypatch.setattr(cli,'boundary_for',trap)
 args=['--config-dir',str(ROOT/'config'),'sources',command,'--country','MY','--region','Kuala Lumpur','--enable-once']
 if command=='search':args+=['--provider','overture']
 if command=='details':args+=['--place-id','fixture-place']
 assert main(args)==2
 assert json.loads(capsys.readouterr().out)['error_code']=='worker_execution_required'

@pytest.mark.parametrize('module,function',[('runner','run'),('scanning','scan_region')])
def test_collect_scan_deny_even_dry_run_before_files(config,monkeypatch,module,function):
 from importlib import import_module
 m=import_module('verdantrock_leads.'+module)
 monkeypatch.setattr(m,'make_engine',trap)
 with pytest.raises(ProviderError,match='worker_execution_required'):
  getattr(m,function)(config,'MY','Kuala Lumpur')
 assert not Path(config.app.log_dir).exists()

def test_global_execution_denied_before_claim_or_preview(config,monkeypatch):
 from verdantrock_leads.search_planning import executor
 monkeypatch.setattr(executor,'plan',trap)
 with pytest.raises(ProviderError,match='worker_execution_required'):
  executor.execute(None,config,None,{})

def test_boundary_fallback_cannot_issue_unmetered_request(config,monkeypatch):
 from verdantrock_leads.multi_source import service
 monkeypatch.setattr(service,'make_engine',trap)
 with pytest.raises(ProviderError,match='worker_execution_required'):
  service.boundary_for(config,'MY','Kuala Lumpur')

def test_default_http_transport_rejects_before_session_or_reservation(tmp_path,monkeypatch):
 from verdantrock_leads.multi_source import http
 from verdantrock_leads.multi_source.usage import UsageLedger
 monkeypatch.setattr(http.requests,'Session',trap)
 with pytest.raises(ProviderError,match='worker_execution_required'):
  http.Transport(UsageLedger(tmp_path/'usage.sqlite3'),'osm','original',Limits(),'test')
 with sqlite3.connect(tmp_path/'usage.sqlite3') as c:assert c.execute('SELECT count(*) FROM provider_usage').fetchone()[0]==0

@pytest.mark.parametrize('method',['version','iter_places'])
def test_native_overture_cannot_hide_s3_requests(monkeypatch,method):
 from verdantrock_leads import providers
 monkeypatch.setattr(providers.requests,'get',trap);monkeypatch.setattr(providers.fs,'S3FileSystem',trap)
 source=providers.OvertureAdapter(release=None if method=='version' else 'fixed-fixture')
 with pytest.raises(ProviderError,match='worker_execution_required'):
  if method=='version':source.version()
  else:list(source.iter_places(request().bbox,'MY','Kuala Lumpur',1,1,1))

def test_acra_batch_default_denied_before_authorization_claim(monkeypatch):
 from verdantrock_leads.b2b_sources.acra import batch_executor
 monkeypatch.setattr(batch_executor,'claim_grant',trap)
 with pytest.raises(ProviderError,match='worker_execution_required'):
  batch_executor.execute_batch(None,None,None,None,None)

@pytest.mark.parametrize('kind',['datastore','filtered'])
def test_acra_live_clients_cannot_create_private_sessions(monkeypatch,kind):
 if kind=='datastore':
  from verdantrock_leads.b2b_sources.acra import transport as m
  constructor=lambda:m.BoundedClient(None,reserve=trap,finish=trap)
 else:
  from verdantrock_leads.b2b_sources.acra import filtered_transport as m
  constructor=lambda:m.FilteredDownloadClient(reserve=trap,finish=trap)
 monkeypatch.setattr(m.requests,'Session',trap)
 with pytest.raises(Exception,match='worker_execution_required'):constructor()

def test_geographic_fetches_do_not_escape_budget(config,monkeypatch):
 from verdantrock_leads import geo
 from verdantrock_leads.search_planning import geography
 monkeypatch.setattr(geo.requests,'Session',trap)
 with pytest.raises(ProviderError,match='worker_execution_required'):
  geo.fetch_boundary(config.country('MY'),config.region('MY','Kuala Lumpur'),1,'fixture')
 with pytest.raises(ProviderError,match='worker_execution_required'):
  geography.download('https://www.geoboundaries.org/fixture')

def test_old_collect_cli_has_safe_diagnostic(config,monkeypatch,capsys):
 from verdantrock_leads import cli
 monkeypatch.setattr(cli,'run',trap)
 assert cli.main(['--config-dir',str(ROOT/'config'),'collect','--country','MY','--region','Kuala Lumpur','--dry-run'])==2
 assert json.loads(capsys.readouterr().out)['error_code']=='worker_execution_required'

def test_acra_search_does_not_read_old_credential_or_authorization_file(config,monkeypatch,capsys):
 from verdantrock_leads.b2b_sources.acra import cli
 from verdantrock_leads.cli import main
 monkeypatch.setattr(cli,'read_credential',trap)
 assert main(['--config-dir',str(ROOT/'config'),'acra','search','--execute','--authorization-file','does-not-exist.json'])==2
 assert json.loads(capsys.readouterr().out)['error_code']=='worker_execution_required'

def test_pilot_and_version_execution_reject_before_old_claim(monkeypatch):
 from verdantrock_leads.b2b_sources.acra import service,version_binding
 monkeypatch.setattr(service,'pilot_plan',trap)
 with pytest.raises(ProviderError,match='worker_execution_required'):service.execute_pilot(None,None,None)
 with pytest.raises(ProviderError,match='worker_execution_required'):version_binding.execute_with_versions(None,None,None,None,None)

def test_controlled_overture_cannot_create_live_session(monkeypatch):
 from verdantrock_leads.multi_source.overture_controlled import http
 monkeypatch.setattr(http.requests,'Session',trap)
 with pytest.raises(Exception,match='worker_execution_required'):http.live_session()

@pytest.mark.parametrize('kind',['generic','datastore','filtered','batch','pilot','versions','controlled'])
def test_standard_requests_module_is_not_an_offline_fixture(tmp_path,monkeypatch,kind):
 import requests
 if kind=='generic':
  from verdantrock_leads.multi_source.http import Transport
  call=lambda:Transport(None,'osm','original',Limits(),'fixture',session=requests)
 elif kind=='datastore':
  from verdantrock_leads.b2b_sources.acra.transport import BoundedClient
  call=lambda:BoundedClient(None,reserve=trap,finish=trap,session=requests)
 elif kind=='filtered':
  from verdantrock_leads.b2b_sources.acra.filtered_transport import FilteredDownloadClient
  call=lambda:FilteredDownloadClient(reserve=trap,finish=trap,session=requests)
 elif kind=='batch':
  from verdantrock_leads.b2b_sources.acra import batch_executor
  monkeypatch.setattr(batch_executor,'claim_grant',trap)
  call=lambda:batch_executor.execute_batch(None,None,None,None,None,session=requests,synthetic=True)
 elif kind=='pilot':
  from verdantrock_leads.b2b_sources.acra import service
  monkeypatch.setattr(service,'pilot_plan',trap)
  call=lambda:service.execute_pilot(None,None,None,session=requests)
 elif kind=='versions':
  from verdantrock_leads.b2b_sources.acra import version_binding
  monkeypatch.setattr(version_binding,'authorize_versions',trap)
  call=lambda:version_binding.execute_with_versions(None,None,None,None,None,session=requests,synthetic=True)
 else:
  from types import SimpleNamespace
  from verdantrock_leads.multi_source.overture_controlled.http import ControlledHTTP
  call=lambda:ControlledHTTP(SimpleNamespace(approval=SimpleNamespace(synthetic=True)),sender=requests)
 with pytest.raises(Exception,match='worker_execution_required'):call()

@pytest.mark.parametrize('kind',['google','osm','overture'])
def test_online_adapter_injection_cannot_create_run(config,monkeypatch,kind):
 from verdantrock_leads.multi_source import service
 from verdantrock_leads.multi_source.google_places import GooglePlaces
 from verdantrock_leads.multi_source.osm import OSMSource
 from verdantrock_leads.multi_source.overture import OvertureSource
 adapter={'google':GooglePlaces,'osm':OSMSource,'overture':OvertureSource}[kind](None)
 monkeypatch.setattr(service,'database_path',trap)
 with pytest.raises(ProviderError,match='worker_execution_required'):
  service.search_source(config,load_provider_config(ROOT/'config'),'google_places' if kind=='google' else kind,request(),adapter=adapter)

@pytest.mark.parametrize('wrapped',['function','bound','partial'])
def test_standard_network_wire_cannot_be_wrapped_as_fixture(wrapped):
 import requests,functools
 from types import SimpleNamespace
 from verdantrock_leads.multi_source.http import Transport
 wire={'function':requests.request,'bound':requests.Session().request,'partial':functools.partial(requests.request)}[wrapped]
 with pytest.raises(ProviderError,match='worker_execution_required'):
  Transport(None,'osm','original',Limits(),'fixture',session=SimpleNamespace(request=wire))

def test_injected_offline_adapter_cannot_write_current_desktop_authority(config,tmp_path):
 from verdantrock_leads.multi_source import service
 from verdantrock_leads.multi_source.types import SearchBatch
 class Adapter:
  def search(self,r):return SearchBatch()
 database=tmp_path/'leads.sqlite3';database.write_bytes(b'not opened')
 (tmp_path/'windows-dev-profile.json').write_text('{}')
 with pytest.raises(ProviderError,match='worker_execution_required'):
  service.search_source(config,load_provider_config(ROOT/'config'),'overture',request(),adapter=Adapter())
 assert database.read_bytes()==b'not opened'

@pytest.mark.parametrize('kind',['diagnostic','metadata','trial','footer','supplemental'])
def test_old_diagnostic_hosts_deny_before_claim_or_file(kind,tmp_path):
 if kind=='diagnostic':
  from verdantrock_leads.b2b_sources.acra.diagnostic import execute_diagnostic
  call=lambda:execute_diagnostic(None,None,None,None)
 elif kind=='metadata':
  from verdantrock_leads.b2b_sources.acra.metadata_diagnostic import execute_metadata_diagnostic
  call=lambda:execute_metadata_diagnostic(None,tmp_path/'unclaimed')
 elif kind=='trial':
  from verdantrock_leads.multi_source.overture_controlled.trial import execute
  call=lambda:execute(None)
 elif kind=='footer':
  from verdantrock_leads.multi_source.overture_controlled.metadata import check_metadata
  call=lambda:check_metadata(None,None)
 else:
  from verdantrock_leads.multi_source.overture_controlled.supplemental import execute
  call=lambda:execute(None)
 with pytest.raises(Exception,match='worker_execution_required'):call()
 assert not (tmp_path/'unclaimed').exists()

REAL_ONLY_SCRIPTS=['task5_2_live_acceptance.py','task5_2_1_single_diagnostic.py','task5_2_2_single_no_sort.py',
 'task5_2_4_filtered_trial.py','task5_2_6_a_trial.py','task5_2_8_batch_trial.py','task5_2_9_version_trial.py',
 'task5_2_10_network_trial.py','task5_2_11_metadata_trial.py','task5_2_12_batch_trial.py']

@pytest.mark.parametrize('script',REAL_ONLY_SCRIPTS)
def test_old_real_only_host_execute_rejects_before_free_variables(script):
 # Compile only the real function, without importing script-level preparation,
 # paths or credentials. A first-statement guard must need none of those.
 import ast
 tree=ast.parse((ROOT/'scripts'/script).read_text('utf-8'))
 node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='execute')
 unit=ast.Module(body=[ast.ImportFrom(module='__future__',names=[ast.alias(name='annotations')],level=0),node],type_ignores=[])
 ast.fix_missing_locations(unit);namespace={};exec(compile(unit,script,'exec'),namespace)
 with pytest.raises(ProviderError,match='worker_execution_required'):namespace['execute']()

MIXED_SCRIPTS={
 'validate_google_task3_1.py':'execute_real','retest_google_task3_2.py':'execute_authorized_once',
 'validate_google_task3_3.py':'execute_authorized_batch','m1_3_1_trial.py':'stage','m1_3_2_trial.py':'stage',
 'm1_3_2_1_trial.py':'stage','m1_3_2_supplemental_trial.py':'stage','audit_task1.py':None}

@pytest.mark.parametrize('script,flag',MIXED_SCRIPTS.items())
def test_old_script_live_branch_rejects_before_context_or_credential(script,flag):
 import ast
 from types import SimpleNamespace
 tree=ast.parse((ROOT/'scripts'/script).read_text('utf-8'))
 main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
 index=next(i for i,n in enumerate(main.body) if any(isinstance(c,ast.Call) and isinstance(c.func,ast.Attribute) and c.func.attr=='parse_args' for c in ast.walk(n)))
 body=main.body[index+1:]
 # Keep the actual tail in function context (it may contain return statements).
 main.body=body;main.args=ast.arguments(posonlyargs=[],args=[],kwonlyargs=[],kw_defaults=[],defaults=[])
 unit=ast.Module(body=[main],type_ignores=[]);ast.fix_missing_locations(unit)
 ns={'args':SimpleNamespace(**({flag:'execute' if flag=='stage' else True} if flag else {})),
     'load_config':trap,'read_credential':trap,'preflight':trap}
 exec(compile(unit,script,'exec'),ns)
 with pytest.raises(ProviderError,match='worker_execution_required'):ns['main']()

@pytest.mark.parametrize('outcome',['success','timeout'])
def test_original_worker_ids_usage_reopen_and_no_second_handoff(governed_env,outcome):
 import os,re
 from verdantrock_leads.worker.runtime import Worker
 from verdantrock_leads.worker.service import WorkerService
 from verdantrock_leads.worker.execution_fence import ExecutionFence,SyntheticTransport
 m,service,fence,transport,plan,_=governed_env
 transport.outcome=outcome
 operation='lri-original-operation';run=service.trigger(plan,operation)
 assert Worker(service).run_once()
 before=fence.receipt(run['execution_id']);status=service.run(run['execution_id'])['status']
 assert status==('completed' if outcome=='success' else 'needs_reconciliation')
 reopened=WorkerService(service.path,clock=lambda:m.now)
 new_transport=SyntheticTransport();restored=ExecutionFence(reopened,m.runtime,fence.route,new_transport)
 assert reopened.trigger(plan,operation)['execution_id']==run['execution_id']
 assert restored.receipt(run['execution_id'])['request']==before['request']
 assert not Worker(reopened).run_once()
 assert transport.count==1 and new_transport.count==0
 with reopened.store.connect() as c:
  assert c.execute('SELECT count(*) FROM worker_runs').fetchone()[0]==1
  assert c.execute('SELECT count(*) FROM provider_usage').fetchone()[0]==1
  ids=[list(r) for r in c.execute('SELECT id,run_id,status FROM provider_usage')]
 evidence=dict(kind='FIXTURE / SYNTHETIC',original_operation=operation,original_run=run['execution_id'],
  original_plan=plan,usage=ids,original_reference=before['reference'],state=before['request']['state'],
  run_status=status,handoffs_before=transport.count,handoffs_after_reopen=new_transport.count,
  real_external_requests=0,business_writes=0,unknown_retained=outcome=='timeout')
 run_name=os.environ.get('LRI_EVIDENCE_RUN','manual')
 assert re.fullmatch('[A-Za-z0-9_-]+',run_name)
 directory=ROOT/'docs/acceptance/lead-collection/evidence/lri_01/runs'/run_name;directory.mkdir(parents=True,exist_ok=True)
 with (directory/(outcome+'-original-ids.json')).open('x',encoding='utf-8') as f:json.dump(evidence,f,indent=2)

@pytest.mark.parametrize('path,name,args',[
 ('src/verdantrock_leads/lead_collection/acra_capture_host.py','execute',()),
 ('src/verdantrock_leads/lead_collection/acra_capture_host.py','child',('fixture-token',))])
def test_hash_bound_old_host_execution_retired_without_touching_history(path,name,args):
 import ast
 tree=ast.parse((ROOT/path).read_text('utf-8'))
 node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
 unit=ast.Module(body=[node],type_ignores=[]);ast.fix_missing_locations(unit)
 namespace={'__name__':'verdantrock_leads.lead_collection.acra_capture_host','__package__':'verdantrock_leads.lead_collection'}
 exec(compile(unit,path,'exec'),namespace)
 with pytest.raises(ProviderError,match='worker_execution_required'):namespace[name](*args)

def test_d14_d15_historical_status_still_readable():
 import hashlib,subprocess,sys
 from verdantrock_leads.lead_collection import acra_capture_host as h
 p=ROOT/'desktop/evidence/d14_trial/result.json';before=hashlib.sha256(p.read_bytes()).hexdigest()
 status=h.status()
 assert status['status']=='response_schema_stopped' and status['can_execute'] is False
 assert status['result']['projection_saved'] is False
 r=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/d15_acra_once.py'),'--status'],capture_output=True,text=True,timeout=15)
 assert r.returncode==0,r.stderr
 assert json.loads(r.stdout)['can_execute'] is False
 assert hashlib.sha256(p.read_bytes()).hexdigest()==before

def test_legacy_website_default_wire_cannot_bypass_worker(monkeypatch):
 from verdantrock_leads.enrichment import http
 monkeypatch.setattr(http,'public_addresses',trap)
 with pytest.raises(http.WebError,match='worker_execution_required'):
  http.SafeWebsiteClient(None)
 with pytest.raises(http.WebError,match='worker_execution_required'):
  http.SafeWebsiteClient._wire(None,'https://example.org/')

def test_offline_osm_secondary_target_must_be_isolated(config,tmp_path,monkeypatch):
 from verdantrock_leads.multi_source import service
 from verdantrock_leads.worker.contracts import WorkerError
 class Adapter:
  def search(self,r):return trap()
 (tmp_path/'leads.sqlite3').touch()
 monkeypatch.setattr(service.sqlite3,'connect',trap)
 # The unchanged provider config points at protected data/osm_leads.sqlite3.
 with pytest.raises(WorkerError,match='protected_database'):
  service.search_source(config,load_provider_config(ROOT/'config'),'osm',request(),adapter=Adapter())

def test_planning_cannot_claim_in_desktop_database(config,tmp_path,monkeypatch):
 from verdantrock_leads.search_planning import executor
 class Adapter:pass
 (tmp_path/'windows-dev-profile.json').write_text('{}')
 monkeypatch.setattr(executor,'RuleStore',trap)
 with pytest.raises(ProviderError,match='worker_execution_required'):
  executor.execute(None,config,None,{'provider':'osm'},adapter=Adapter())

def test_protected_d10_original_sha_and_consumed_expired_intent():
 import hashlib
 from datetime import datetime,timezone
 baseline=json.loads((ROOT/'docs/acceptance/lead-collection/evidence/lri_01/baseline.json').read_text('utf-8'))
 assert hashlib.sha256((ROOT/'scripts/d10_trial_once.py').read_bytes()).hexdigest()==baseline['files']['scripts/d10_trial_once.py']
 directory=ROOT/'desktop/evidence/d10_trial';intent=json.loads((directory/'intent.json').read_text('utf-8'))
 assert (directory/'attempt-consumed.json').is_file()
 assert datetime.fromisoformat(intent['valid_until'])<datetime.now(timezone.utc)
 assert intent['maximum_requests']==1

def test_protected_d10_child_still_rejects_expired_fixture_before_attempt(tmp_path):
 import ast,sys
 from datetime import datetime,timezone,timedelta
 from types import SimpleNamespace
 p=ROOT/'scripts/d10_trial_once.py';node=next(n for n in ast.parse(p.read_text('utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='child')
 unit=ast.Module(body=[node],type_ignores=[]);ast.fix_missing_locations(unit)
 now=datetime.now(timezone.utc)
 (tmp_path/'intent.json').write_text(json.dumps(dict(valid_from=(now-timedelta(hours=2)).isoformat(),valid_until=(now-timedelta(hours=1)).isoformat())))
 ns=dict(sys=SimpleNamespace(path=SimpleNamespace(insert=lambda *a:None)),ROOT=tmp_path,proposal=lambda:{},OUT=tmp_path,
   json=json,datetime=datetime,timezone=timezone,save=trap)
 exec(compile(unit,str(p),'exec'),ns)
 with pytest.raises(ValueError,match='approval_expired'):ns['child']()
