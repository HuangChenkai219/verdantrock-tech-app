import sqlite3
from uuid import uuid4

import pytest

from verdantrock_leads.api.auth import ApiError, Principal
from verdantrock_leads.lead_collection.fusion_scoring import ScoringRules
from verdantrock_leads.lead_collection.scoring_settings import KIND, ScoringSettings
from verdantrock_leads.management.contracts import EmployeeWrite
from verdantrock_leads.management.service import ManagementService


def test_owner_score_revision_is_immutable_and_replayable(tmp_path):
    path = tmp_path / 'management.sqlite3'
    management = ManagementService.create(path, isolated_root=tmp_path)
    owner = management.bootstrap_employee(EmployeeWrite(
        issuer='https://scoring.fixture.invalid', subject='test-owner',
        display_name='Isolated owner', role='admin', countries=['SG']))
    principal = Principal(employee_id=owner['id'], role='admin', countries=['SG'])
    verified = [owner]
    settings = ScoringSettings(management, ScoringRules, lambda _: verified[0])
    first = settings.read(principal, writable=True)['current']['revision']
    replacement = ScoringRules(version='sg-lead-score.v2', review_threshold=78)
    operation = str(uuid4())

    saved = settings.save(principal, operation, first, replacement)
    assert settings.save(principal, operation, first, replacement) == saved
    assert settings.current_rules().review_threshold == 78
    with pytest.raises(ApiError, match='revision_conflict'):
        settings.save(principal, str(uuid4()), first, replacement)
    with pytest.raises(sqlite3.IntegrityError, match='immutable'):
        with management.connect(True) as con:
            con.execute('DELETE FROM objects WHERE kind=?', (KIND,))

    reopened = ScoringSettings(ManagementService(path, isolated_root=tmp_path), ScoringRules, lambda _: verified[0])
    assert reopened.read(principal, writable=False)['history'][0]['revision'] == replacement.revision
    assert reopened.operation(principal, operation) == saved
    verified[0] = None
    with pytest.raises(ApiError, match='owner_session_required'):
        reopened.save(principal, operation, first, replacement)


def test_bulk_scores_deduplicate_across_runs_and_hide_inactive_source_history(tmp_path):
    from test_oss_01_5_5_fusion import UBL, application, place, registration

    path = tmp_path / 'management.sqlite3'
    management = ManagementService.create(path, isolated_root=tmp_path)
    owner = management.bootstrap_employee(EmployeeWrite(issuer='https://scoring.fixture.invalid', subject='owner',
        display_name='Isolated owner', role='admin', countries=['SG']))
    principal = Principal(employee_id=owner['id'], role='admin', countries=['SG'])
    settings = ScoringSettings(management, ScoringRules, lambda _: owner)
    active = registration(name='SYNTHETIC private candidate',synthetic=False,rights_revision='active')
    duplicates = [active, registration('duplicate', name=active.name,synthetic=False,rights_revision='active')]
    sources = [*duplicates, registration('synthetic-test',UBL)]
    def fusion(rules):
        return application(sources,[place('unclaimed')],config=rules)

    revision = ScoringRules().revision
    operation = str(uuid4())
    first = settings.recompute(principal,operation,revision,fusion)
    assert (first['scored'],first['recorded'],first['unchanged'],first['excluded']) == (1,1,0,2)
    assert settings.recompute(principal,operation,revision,fusion)==first

    reopened = ScoringSettings(ManagementService(path,isolated_root=tmp_path),ScoringRules,lambda _: owner)
    assert reopened.recompute_operation(principal,operation)==first
    second = reopened.recompute(principal,str(uuid4()),revision,fusion)
    assert (second['scored'],second['recorded'],second['unchanged']) == (1,0,1)
    history = reopened.history(principal,active.enterprise_id,fusion(ScoringRules()))
    assert len(history['items'])==1
    record,=history['items']
    assert record['scores']['value']['ruleset']==record['scores']['confidence']['ruleset']==revision
    with management.connect() as con:
        persisted=' '.join(row['value'] for row in con.execute('SELECT value FROM objects'))
    assert active.name not in persisted and active.uen not in persisted

    def incomplete(rules):
        service = fusion(rules)
        service.maps=lambda:((),True)
        return service

    with pytest.raises(ApiError,match='fusion_scoring_sources_incomplete'):
        reopened.recompute(principal,str(uuid4()),revision,incomplete)
    assert reopened.history(principal,active.enterprise_id,fusion(ScoringRules()))==history

    sources[:] = []
    with pytest.raises(ApiError,match='not_found'):
        reopened.history(principal,active.enterprise_id,fusion(ScoringRules()))


def test_scoring_batch_http_keeps_owner_and_revision_controls(tmp_path):
    from types import SimpleNamespace

    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse
    from fastapi.testclient import TestClient
    from verdantrock_leads.api.fusion_routes import install

    management = ManagementService.create(tmp_path/'management.sqlite3',isolated_root=tmp_path)
    owner = management.bootstrap_employee(EmployeeWrite(issuer='https://scoring.fixture.invalid',subject='owner',
        display_name='Isolated owner',role='admin',countries=['SG']))
    principal = Principal(employee_id=owner['id'],role='admin',countries=['SG'])
    settings = ScoringSettings(management,ScoringRules,lambda _:owner)

    def client(writable):
        app = FastAPI()
        app.state.settings = SimpleNamespace()
        app.add_exception_handler(ApiError,lambda _,err:JSONResponse({'error':err.code},status_code=err.status))
        def require(_):
            def owner_only(request:Request):
                if request.headers.get('fixture-owner')!='active':
                    raise ApiError('owner_session_required',401)
                return principal
            return owner_only
        install(app,require=require,ok=lambda _,data:JSONResponse({'data':data}),candidate_store=lambda _:None,
                leads=None,scoring=settings,allow_scoring_save=writable)
        return TestClient(app)

    route = '/v1/lead-fusion/scoring/recompute'
    operation = str(uuid4())
    headers = {'fixture-owner':'active','idempotency-key':operation,'if-match':f'"{ScoringRules().revision}"'}
    assert client(False).post(route,json={},headers=headers).status_code==403
    authorized = client(True)
    assert authorized.post(route,json={}).status_code==401
    assert authorized.post(route,json={'enterprise':'untrusted'},headers=headers).status_code==422
    assert authorized.post(route,json={},headers={**headers,'if-match':'"old+aabbccddeeff"'}).status_code==409
    result = authorized.post(route,json={},headers=headers)
    assert result.status_code==200 and result.json()['data']['scored']==0
    assert authorized.get(f'{route}/{operation}',headers=headers).json()==result.json()


def test_host_refresh_appends_only_current_eligible_scope_and_preserves_old_history(tmp_path):
    from test_oss_01_5_5_fusion import application, registration
    from verdantrock_leads.lead_collection.scoring_settings import SNAPSHOT_KIND, REFRESH_ACTION

    path = tmp_path/'management.sqlite3'
    management = ManagementService.create(path, isolated_root=tmp_path)
    owner = management.bootstrap_employee(EmployeeWrite(issuer='https://scores.fixture.invalid', subject='owner',
        display_name='Isolated owner', role='admin', countries=['SG']))
    principal = Principal(employee_id=owner['id'],role='admin',countries=['SG'])
    verified = [owner]
    settings = ScoringSettings(management,ScoringRules,lambda _:verified[0])
    reg = registration(synthetic=False, rights_revision='initial')
    records = [reg]

    def fusion(rules):
        return application(records,[],config=rules)

    assert settings.refresh_current(principal,[reg.enterprise_id],fusion)==1
    assert settings.refresh_current(principal,[reg.enterprise_id],fusion)==0
    records[:] = [registration(synthetic=False,rights_revision='successor',revision='snapshot-v2')]
    assert settings.history(principal,reg.enterprise_id,fusion(ScoringRules()))['items']==[]
    assert settings.refresh_current(principal,[reg.enterprise_id],fusion)==1
    reopened = ScoringSettings(ManagementService(path,isolated_root=tmp_path),ScoringRules,lambda _:verified[0])
    assert len(reopened.history(principal,reg.enterprise_id,fusion(ScoringRules()))['items'])==1
    with management.connect() as con:
        assert con.execute('SELECT count(*) FROM objects WHERE kind=?',(SNAPSHOT_KIND,)).fetchone()[0]==2
        assert con.execute('SELECT count(*) FROM audit WHERE action=?',(REFRESH_ACTION,)).fetchone()[0]==2
    records.clear()
    assert reopened.refresh_current(principal,[reg.enterprise_id],fusion)==0
    with pytest.raises(ApiError,match='not_found'):
        reopened.history(principal,reg.enterprise_id,fusion(ScoringRules()))
    verified[0]=None
    with pytest.raises(ApiError,match='owner_session_required'):
        reopened.refresh_current(principal,[reg.enterprise_id],fusion)
