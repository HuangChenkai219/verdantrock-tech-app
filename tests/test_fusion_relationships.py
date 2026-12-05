from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select

from verdantrock_leads.lead_collection.bridges import session_at
from verdantrock_leads.lead_collection.errors import LeadError
from verdantrock_leads.lead_collection.relationships import RelationshipService
from verdantrock_leads.lead_collection.fusion import FusionService
from verdantrock_leads.lead_collection.fusion_scoring import ScoringRules
from verdantrock_leads.models import Base, ReviewItem

from test_oss_01_5_5_fusion import registration, place

ACTOR = 'isolated-fixture-owner'
EVIDENCE = 'https://example.test/company/operations'


@pytest.fixture
def setup(tmp_path: Path):
    database = tmp_path / 'isolated.sqlite3'
    engine = create_engine(f'sqlite:///{database.as_posix()}')
    Base.metadata.create_all(engine)
    engine.dispose()
    relationships=RelationshipService(SimpleNamespace(database=database,require_write=lambda:None))
    now=datetime.now(timezone.utc)
    observation=registration(synthetic=False, rights_revision='grant-r1',
        observed_at=now-timedelta(days=1),expires_at=now+timedelta(days=1))
    location=place(provider='osm',synthetic=False,source_license='ODbL-1.0',storage_scope='isolated_business',
        persistence=dict(committed=True,partition='odbl',policy_hash='reviewed-hash'))
    return relationships,observation,location


def apply(rel,observation,location,action,revision,*,operation=None,evidence=None):
    return rel.fusion_apply(observation.case_id,location.id,action,operation or str(uuid4()),revision,ACTOR,
        lambda *_:(observation,location),evidence_url=evidence)


def test_native_relationship_receipts_and_reference_only_journal(setup):
    rel,observation,location=setup
    preview=rel.fusion_preview(observation,location,writable=True)
    key=str(uuid4())
    assert preview['can_confirm']
    with pytest.raises(LeadError,match='independent_evidence_required'):
        apply(rel,observation,location,'confirm',preview['revision'])
    with pytest.raises(LeadError,match='invalid_input'):
        apply(rel,observation,location,'confirm',preview['revision'],evidence='https://openstreetmap.org/node/123')
    record=apply(rel,observation,location,'confirm',preview['revision'],operation=key,evidence=EVIDENCE)
    assert record['status']=='confirmed'
    assert apply(rel,observation,location,'confirm',preview['revision'],operation=key,evidence=EVIDENCE)==record
    assert rel.fusion_operation(observation.case_id,location.id,key,ACTOR)==record
    with pytest.raises(LeadError,match='not_found'):
        rel.fusion_operation(observation.case_id,location.id,key,'other-owner')
    with pytest.raises(LeadError,match='revision_conflict'):
        apply(rel,observation,location,'revoke',preview['revision'])

    other=replace(observation,case_id='r2',uen='202612346B')
    second=rel.fusion_preview(other,location,writable=True)
    assert not second['can_confirm'] and second['conflicts']==['already_confirmed_operator']
    assert apply(rel,other,location,'reject',second['revision'])['status']=='rejected'
    revision=rel.fusion_preview(observation,location,writable=True)['revision']
    assert apply(rel,observation,location,'revoke',revision)['status']=='revoked'
    with session_at(rel.app.database) as session:
        for row in session.scalars(select(ReviewItem)):
            assert observation.uen not in row.evidence_json
            assert observation.name not in row.evidence_json
            assert '103.85' not in row.evidence_json


def test_formal_commercial_evidence_needs_modern_link_and_explicit_place_permission(setup):
    rel,observation,location=setup
    preview=rel.fusion_preview(observation,location,writable=True)
    apply(rel,observation,location,'confirm',preview['revision'],evidence=EVIDENCE)
    records=[observation]
    places=[location]
    fusion=FusionService(registry=lambda:(records,False),maps=lambda:(places,False),
                         relationships=rel.list,rules=ScoringRules())
    assert not fusion.source(observation.enterprise_id)['commercial_relevance']
    places[0]=location.model_copy(update=dict(permitted_destinations=
        location.permitted_destinations+['map_api:business_evidence']))
    assert fusion.source(observation.enterprise_id)['commercial_relevance']
    places[0]=places[0].model_copy(update=dict(persistence=places[0].persistence|{'policy_hash':'revised'}))
    assert not fusion.source(observation.enterprise_id)['commercial_relevance']
    assert fusion.detail(observation.enterprise_id)['locations']==[]
    places[0]=location
    records[0]=replace(observation,rights_revision='grant-r2')
    assert fusion.detail(observation.enterprise_id)['locations']==[]


def test_ungranted_osm_association_and_synthetic_source_cannot_be_reviewed(setup):
    rel,observation,location=setup
    hidden=location.model_copy(update=dict(permitted_destinations=['map_api:provenance','map_api:company_name']))
    with pytest.raises(LeadError,match='rights_denied'):
        rel.fusion_preview(observation,hidden,writable=True)
    with pytest.raises(LeadError,match='rights_denied'):
        rel.fusion_preview(replace(observation,synthetic=True),location,writable=True)


def test_http_requires_owner_cas_and_recoverable_operation(setup,monkeypatch):
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse
    from fastapi.testclient import TestClient

    from verdantrock_leads.api import fusion_routes
    from verdantrock_leads.api.auth import ApiError, Principal

    rel,observation,location=setup
    candidate,place_id=str(uuid4()),str(uuid4())
    observation=replace(observation,case_id=candidate)
    location=location.model_copy(update={'id':place_id})
    def scoped_registration(_store, _config, *, case_ids):
        assert case_ids == {candidate}
        return (observation,), False

    monkeypatch.setattr(fusion_routes,'candidate_observations',scoped_registration)
    rel.app.detail=lambda _:location
    app=FastAPI()
    app.state.settings=SimpleNamespace()
    def require(_permission):
        def principal(request:Request):
            role='admin' if request.headers.get('X-Role')=='owner' else 'sales'
            return Principal(employee_id=ACTOR,role=role,countries=['SG'])
        return principal
    @app.exception_handler(ApiError)
    async def error(_request,problem):
        return JSONResponse({'code':problem.code},status_code=problem.status)
    fusion_routes.install(app,require=require,ok=lambda _,data:{'data':data,'request_id':candidate},
                          candidate_store=lambda _:None,leads=rel.app,allow_relationship_write=True)
    path=f'/v1/lead-fusion/relationships/{candidate}/{place_id}'
    with TestClient(app) as client:
        assert client.get(path).status_code==403
        owner={'X-Role':'owner'}
        try_confirm={'action':'confirm','evidence_url':EVIDENCE,'attested':True}
        assert client.post(path,headers=owner,json=try_confirm).status_code==428
        revision=client.get(path,headers=owner).json()['data']['revision']
        operation=str(uuid4())
        headers=owner|{'Idempotency-Key':operation,'If-Match':'"'+revision+'"'}
        result=client.post(path,headers=headers,json=try_confirm)
        assert result.status_code==200 and result.json()['data']['status']=='confirmed'
        assert result.headers['Cache-Control']=='no-store'
        assert client.get(f'{path}/operations/{operation}',headers=owner).json()==result.json()
