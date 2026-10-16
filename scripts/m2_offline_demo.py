"""Actual subprocess scheduling and crash recovery; no real network or formal writes."""
from datetime import datetime,timedelta,timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

from verdantrock_leads.worker.service import WorkerService
from verdantrock_leads.worker.contracts import TaskSpec,DailySchedule,StandingAuthorization
from verdantrock_leads.lead_collection.contracts import CollectionScope

ROOT=Path(__file__).resolve().parents[1]
UTC=timezone.utc


def grant(service,plan,license_version):
    now=datetime.now(UTC)
    a=StandingAuthorization(authority_id=service.authority_id,scope_hash=plan['scope_hash'],
        valid_from=now-timedelta(seconds=1),valid_until=now+timedelta(hours=2),minimum_interval_seconds=1,
        maximum_runs=5,maximum_requests=0,maximum_requests_per_run=0,maximum_requests_per_day=0,
        maximum_cost_microusd=0,license_version=license_version,actor='M2 ISOLATED DEMONSTRATION',
        reference='User-authorized offline M2 execution; no formal standing grant')
    saved=service.install_authorization(a);service.bind_authorization(plan['plan_id'],saved['authorization_id'])
    return saved['authorization_id']


def child(database,folder,name,*args):
    out=(folder/(name+'.log')).open('x',encoding='utf-8')
    process=subprocess.Popen([sys.executable,'-m','verdantrock_leads.worker','--database',str(database),*args],
        cwd=ROOT,stdout=out,stderr=subprocess.STDOUT)
    return process,out


def main():
    if Path.cwd().resolve()!=ROOT:raise ValueError('project_directory_required')
    identity=str(uuid4());folder=ROOT/'data/test_tmp'/('m2_demo_'+identity);folder.mkdir(parents=True)
    service=WorkerService.create(folder/'worker.sqlite3')
    now=datetime.now(UTC);due=(now+timedelta(seconds=6)).replace(microsecond=0)
    local=TaskSpec(provider='sg_acra',handler='local_query',scope=CollectionScope(country_code='SG',
        region='sg_west_tile8',industries=['ready_mix_concrete_manufacturer','concrete_products_manufacturer'],purposes=['registry_identity'],providers=['sg_acra']),
        schedule=DailySchedule(timezone='UTC',local_time=due.strftime('%H:%M:%S'),anchor_date=due.date(),missed_policy='skip',grace_seconds=30),
        source_database=str(ROOT/'data/leads.sqlite3'),osm_database=str(ROOT/'data/osm_leads.sqlite3'))
    p=service.create_plan(local,enabled=True);aid=grant(service,p,'local-read-v1')
    process,out=child(service.path,folder,'scheduled','serve','--max-seconds','10','--poll-seconds','.1')
    try:code=process.wait(timeout=25)
    finally:
        if process.poll() is None:process.terminate();process.wait(timeout=5)
        out.close()
    runs=service.history(p['plan_id']);assert code==0 and len(runs)==1 and runs[0]['status']=='completed'
    assert runs[0]['trigger_kind']=='schedule' and datetime.fromisoformat(runs[0]['started_at'])>=due
    first=runs[0]
    assert first['receipt']['actual_requests']==0 and first['receipt']['synthetic'] is False
    # Same command is replayed locally; a new allowed observation is skip_unchanged.
    service.trigger(p['plan_id'],'unchanged-check');service.trigger(p['plan_id'],'unchanged-check')
    process,out=child(service.path,folder,'unchanged','once')
    try:assert process.wait(timeout=15)==0
    finally:out.close()
    assert service.history(p['plan_id'])[0]['status']=='skip_unchanged'
    fixture=TaskSpec(provider='fixture',handler='offline_fixture',scope=local.scope.model_copy(update={'providers':['fixture']}),
        schedule=DailySchedule(anchor_date=(datetime.now(UTC)+timedelta(days=1)).date()),fixture_steps=6,step_delay_seconds=.35)
    fp=service.create_plan(fixture,enabled=True);fa=grant(service,fp,'fixture-v1')
    r=service.trigger(fp['plan_id'],'crash-recovery')
    process,out=child(service.path,folder,'interrupted','serve','--max-seconds','20','--poll-seconds','.1',
        '--lease-seconds','2','--heartbeat-seconds','.4')
    end=time.monotonic()+12
    try:
        while time.monotonic()<end:
            state=service.run(r['execution_id'])
            if state['checkpoint'].get('step',0)>=1:break
            time.sleep(.05)
        else:raise AssertionError('checkpoint_not_observed')
        before=state['checkpoint']['step'];killed_pid=process.pid
        process.terminate();process.wait(timeout=5)
    finally:
        if process.poll() is None:process.terminate();process.wait(timeout=5)
        out.close()
    time.sleep(2.2)
    process,out=child(service.path,folder,'resumed','once')
    try:assert process.wait(timeout=15)==0
    finally:
        if process.poll() is None:process.terminate();process.wait(timeout=5)
        out.close()
    recovered=service.run(r['execution_id'])
    assert recovered['status']=='completed' and service.effects(r['execution_id'])==6
    events=service.logs(r['execution_id']);assert any(e['code']=='recovered' for e in events)
    result=dict(demonstration_id=identity,isolated_database=str(service.path),parent_pid=os.getpid(),
        terminated_worker_pid=killed_pid,started_at=now.isoformat(),scheduled_at=due.isoformat(),
        scheduled_execution_id=first['execution_id'],local_authorization_id=aid,
        local_existing_registry_observations=first['receipt']['processed_records'],
        newly_collected_enterprises=0,real_external_requests=0,standing_grants_formal=0,
        actual_due_time_trigger=True,incremental_skip_unchanged=True,
        crash_execution_id=r['execution_id'],synthetic_fixture_authorization_id=fa,
        checkpoint_before_termination=before,checkpoint_after_restart=recovered['checkpoint'],
        unique_fixture_steps=service.effects(r['execution_id']),recovered_after_real_process_termination=True,
        formal_databases_modified=False,notes='Real local timer/process execution; synthetic crash fixture; no enterprise API')
    path=ROOT/'data/diagnostics'/('m2_demo_'+identity+'.json')
    with path.open('x',encoding='utf-8') as handle:json.dump(result,handle,indent=2)
    print(json.dumps(result,ensure_ascii=True,indent=2))


if __name__=='__main__':main()
