"""Independent-process ACRA/Worker acceptance with synthetic HTTP only.

This is a test harness, not a production authorization issuer or live Worker
launcher. Imports fixture setup to avoid creating another ingestion engine.
"""
import argparse
from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tests')]
import m3_offline_tests  # External HTTP/DNS denied; no environment flag is removed.
from verdantrock_leads.worker.acra_provider import AcraProvider,ProviderRegistry,OfflineAcraTransport
from verdantrock_leads.worker.service import WorkerService
from verdantrock_leads.worker.runtime import Worker
from verdantrock_leads.worker.contracts import TaskSpec,StandingAuthorization
from verdantrock_leads.b2b_sources.acra.batch import BatchStore,load_batch_config
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.storage import make_engine
from verdantrock_leads.lead_collection.trial_preparation import database_snapshot,DATABASES
from test_m2_1_provider import environment,wire


def child(directory,mode):
    manifest=json.loads((directory/'manifest.json').read_text())
    engine=make_engine('sqlite:///'+manifest['business_database'])
    transport=OfflineAcraTransport(wire())
    if mode=='crash':
        original=transport.request
        def pending_request(*a,**kw):
            if len(transport.calls)==1:
                (directory/'request_reserved.json').write_text(json.dumps({'synthetic':True,'stage':'before_initiate_response'}))
                time.sleep(60)  # Parent terminates this process with a durable reservation.
            return original(*a,**kw)
        transport.request=pending_request
    provider=AcraProvider(BatchStore(directory/'batch.sqlite3'),engine,load_acra('config'),load_batch_config('config'),transport=transport)
    service=WorkerService(directory/'worker.sqlite3',provider_registry=ProviderRegistry(provider))
    result=Worker(service,lease_seconds=3,heartbeat_seconds=.5).serve(poll_seconds=.1,
        max_seconds=.5 if mode=='recover' else 8 if mode=='normal' else 60)
    (directory/'child_result.json').write_text(json.dumps(dict(result=result,synthetic=True,wire_attempts=len(transport.calls))))
    engine.dispose()


def prepare(directory):
    directory.mkdir(parents=True,exist_ok=False)
    generator=environment.__wrapped__(directory);e=next(generator)
    now=datetime.now(timezone.utc)
    due=(now+timedelta(seconds=3)).astimezone(ZoneInfo('Asia/Singapore'))
    schedule=e['spec'].schedule.model_copy(update=dict(local_time=due.strftime('%H:%M:%S'),anchor_date=due.date()))
    spec=e['spec'].model_copy(update={'schedule':schedule})
    e['now'][0]=now
    plan=e['service'].update_plan(e['plan']['plan_id'],spec,expected_revision=e['plan']['revision'])
    grant=e['grant'].model_copy(update=dict(authorization_id='m2_fixture_'+str(uuid4()),scope_hash=plan['scope_hash'],
        valid_from=now-timedelta(seconds=5),valid_until=now+timedelta(hours=1)))
    e['service'].install_authorization(grant);e['service'].bind_authorization(plan['plan_id'],grant.authorization_id)
    (directory/'manifest.json').write_text(json.dumps(dict(business_database=str(Path(e['engine'].url.database).resolve()),
        plan_id=plan['plan_id'],synthetic=True)))
    return e,generator


def launch(directory,mode):
    return subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'--child',str(directory),'--mode',mode],
        cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)


def main():
    identity=str(uuid4());directory=ROOT/'data/test_tmp'/('m2_1_demo_'+identity)
    before={n:database_snapshot(ROOT/'data'/n) for n in DATABASES}
    normal,g1=prepare(directory/'normal');p=launch(directory/'normal','normal')
    assert p.wait(timeout=25)==0
    service=normal['service'];run=service.history()[0]
    assert run['status']=='completed' and run['receipt']['processed_records']==1
    assert service.budget()['requests']==5
    crashed,g2=prepare(directory/'crash');p2=launch(directory/'crash','crash')
    try:
        for _ in range(150):
            if (directory/'crash/request_reserved.json').exists():break
            assert p2.poll() is None;time.sleep(.1)
        else:raise AssertionError('crash_checkpoint_not_reached')
    finally:
        p2.terminate();p2.wait(timeout=10)
    time.sleep(3.5)
    p3=launch(directory/'crash','recover')
    # Recovery exits after its short inspection, never needs the scripted wire.
    p3.wait(timeout=12)
    assert p3.returncode==0
    failed=crashed['service'].history()[0]
    assert failed['status']=='needs_reconciliation'
    assert crashed['service'].budget()['requests']==2
    result=dict(status='passed',synthetic=True,external_http_requests=0,
        normal=dict(status=run['status'],execution_id=run['execution_id'],authorization_id=run['authorization_id'],
            processed_rows=run['receipt']['processed_records'],canonical_reservations=5,
            acra_mirror_calls=len(normal['store'].calls()),provider_state=service.provider_status(run['execution_id'])),
        crash=dict(status=failed['status'],canonical_reservations=2,acra_mirror_calls=len(crashed['store'].calls()),
            recovery_wire_attempts=json.loads((directory/'crash/child_result.json').read_text())['wire_attempts']),
        processes_stopped=all(x.poll() is not None for x in (p,p2,p3)),fixture_directory=str(directory),
        formal_databases_unchanged=before=={n:database_snapshot(ROOT/'data'/n) for n in DATABASES})
    assert result['formal_databases_unchanged'] and result['crash']['recovery_wire_attempts']==0
    for generator in (g1,g2):
        try:next(generator)
        except StopIteration:pass
    target=ROOT/'data/diagnostics'/('m2_1_demo_'+identity+'.json')
    target.write_text(json.dumps(result,indent=2))
    print(json.dumps({'status':'passed','synthetic':True,'external_http_requests':0,'evidence':str(target)}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--child',type=Path)
    parser.add_argument('--mode',choices=['normal','crash','recover'],default='normal');args=parser.parse_args()
    if args.child:child(args.child,args.mode)
    else:main()
