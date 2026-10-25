from test_d12_api import publication,environment
from fastapi.testclient import TestClient


def test_existing_read_endpoint_exposes_host_gate_not_an_execution_operation(publication,monkeypatch):
    from test_d12_worker import approved
    from verdantrock_leads.api.app import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    p=publication;worker,adapter,service=approved(p)
    # The real one-shot host may already have a consumed receipt. This test
    # exercises an uninstalled host fixture, never the real capture journal.
    from verdantrock_leads.lead_collection import acra_capture_host
    monkeypatch.setattr(acra_capture_host,'OUT',p['e']['tmp']/'uninstalled-capture')
    monkeypatch.setattr(acra_capture_host,'PAYLOAD',p['e']['tmp']/'uninstalled-projection')
    monkeypatch.setattr(acra_capture_host,'NEXT_OUT',p['e']['tmp']/'next-trial-status')
    acra_capture_host.NEXT_OUT.mkdir()
    acra_capture_host.save(acra_capture_host.NEXT_OUT/'intent.json',dict(request_sha256=acra_capture_host.REQUEST_SHA))
    acra_capture_host.save(acra_capture_host.NEXT_OUT/'result.json',dict(status='response_schema_stopped',
        schema_diagnostic={'retention_until':'2000-01-01T00:00:00+00:00'}))
    settings=ApiSettings(mode='development',isolated_root=p['e']['tmp'],database=adapter.database,osm_database=p['e']['tmp']/'map.sqlite3',worker_database=worker.path)
    with TestClient(create_app(settings,management=p['m'],publication=service),raise_server_exceptions=False) as c:
        path='/v1/experience/acra-reception';h={'Authorization':'Bearer '+p['tokens']['admin']}
        assert c.get(path).status_code==401
        assert c.get(path,headers={'Authorization':'Bearer '+p['tokens']['readonly']}).status_code==403
        value=c.get(path,headers=h).json()['data'];host=value['execution_host']
        assert host['status']=='READY_PENDING_OWNER_AND_NETWORK_APPROVAL'
        assert not host['can_execute'] and not host['attempt_consumed'] and not host['owner_approval_installed']
        assert host['next_trial']['status']=='response_schema_stopped' and host['next_trial']['attempt_consumed']
        assert host['next_trial']['schema_diagnostic']=={'status':'expired_withheld'}
        assert c.post(path,headers=h,json={'execute':True}).status_code==405
        assert c.get(path+'?execute=true',headers=h).status_code==422
