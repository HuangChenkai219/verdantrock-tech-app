from fastapi.testclient import TestClient
from test_d12_worker import approved,publication,environment


def test_sealed_status_is_authenticated_scoped_and_not_an_execution_api(publication):
    from verdantrock_leads.api.app import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    from verdantrock_leads.worker.runtime import Worker
    p=publication;worker,adapter,service=approved(p)
    settings=ApiSettings(mode='development',isolated_root=p['e']['tmp'],database=adapter.database,osm_database=p['e']['tmp']/'map.sqlite3',worker_database=worker.path)
    with TestClient(create_app(settings,management=p['m'],publication=service),raise_server_exceptions=False) as c:
        url='/v1/experience/acra-reception';h={'Authorization':'Bearer '+p['tokens']['admin']}
        assert c.get(url).status_code==401
        assert c.get(url,headers={'Authorization':'Bearer '+p['tokens']['readonly']}).status_code==403
        response=c.get(url,headers=h);assert response.status_code==200,response.text
        status=response.json()['data'];assert status['seal']['synthetic'] and not status['can_execute']
        assert not status['external_authorization_installed'] and status['seal']['allowed_fields']==['company_name']
        assert c.get(url+'?url=https://example.invalid',headers=h).status_code==422
        assert c.post(url,headers=h,json={}).status_code==405
        Worker(worker).run_once()
        status=c.get(url,headers=h).json()['data'];run=next(r for r in status['runs'] if r['result']['persistence'])
        assert run['result']['persistence']['committed'] and run['result']['persistence']['counts']['created']==1
        assert not run['result']['business_ingested']
