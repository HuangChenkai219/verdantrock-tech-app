"""M1 integration checks use temporary stores and block external requests."""
import csv
import json
import socket
from datetime import datetime, timezone, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
import requests
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from test_task5_2_acra_service import setup_db, record
from test_task5_2_acra_adapter import DATASET
from verdantrock_leads.b2b_sources.acra.adapter import rights_for
from verdantrock_leads.b2b_sources.acra.db import ACRACandidate
from verdantrock_leads.b2b_sources.acra.service import ACRAService
from verdantrock_leads.models import Company, ReviewItem, ReviewAction
from verdantrock_leads.multi_source.odbl_store import ODbLStore
from verdantrock_leads.multi_source.types import Candidate


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def deny(*args, **kwargs):
        raise AssertionError('M1 must not send HTTP or resolve external names')
    monkeypatch.setattr(requests.Session, 'send', deny)
    monkeypatch.setattr(socket, 'getaddrinfo', deny)


@pytest.fixture
def stores(tmp_path):
    engine, config, _ = setup_db(tmp_path)
    with Session(engine) as session, session.begin():
        result = ACRAService(session, config).stage(record(synthetic=False), rights_for(config, DATASET), run_id=None)
    osm_path = tmp_path / 'osm.sqlite3'
    store = ODbLStore(osm_path)
    place = Candidate(source_provider='osm', source_record_id='node/123', source_version='2',
        source_license='ODbL-1.0', source_url='https://www.openstreetmap.org/node/123',
        country_code='SG', region='Singapore', company_name='SYNTHETIC CONCRETE PTE. LTD.',
        latitude=1.35, longitude=103.76, basic_category='concrete_manufacturer',
        metadata={'tags': {'ref:uen': '202612345A'}, 'coordinate_kind': 'node'})
    store.save(place, {'industry_category': 'ready_mix_concrete_manufacturer', 'status': 'review'}, 'fixture')
    return dict(database=Path(engine.url.database), osm_database=osm_path, candidate_id=result['candidate_id'],
                engine=engine, config=config)


def app(stores, **kwargs):
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    return LeadCollectionService(stores['database'], stores['osm_database'], config_dir='config', **kwargs)


def query(**kwargs):
    from verdantrock_leads.lead_collection.contracts import LeadQuery
    return LeadQuery(**kwargs)


def permission(**kwargs):
    from verdantrock_leads.lead_collection.contracts import RelationshipPermission
    return RelationshipPermission(country_code='SG', place_provider='osm',
        persistence='permitted', review='permitted', csv_export='denied',
        basis_url='https://example.invalid/odbl-review', basis_reference='ISOLATED FIXTURE ONLY',
        reviewer='Fixture reviewer', reviewed_at=datetime.now(timezone.utc)-timedelta(minutes=1), **kwargs)


def command(relation, action, **kwargs):
    from verdantrock_leads.lead_collection.contracts import RelationshipCommand
    return RelationshipCommand(relationship_id=relation['relationship_id'], action=action,
        operation_id=str(uuid4()), expected_revision=relation['revision'], actor='Fixture reviewer',
        reason='Independent fixture evidence inspected', **kwargs)


def evidence(relationship):
    from verdantrock_leads.lead_collection.contracts import RelationshipEvidence
    return RelationshipEvidence(kind='independent_business_statement',
        url='https://example.invalid/corporate/operations', rights_status='permitted',
        rights_basis='ISOLATED NONPERSONAL EVIDENCE FIXTURE',
        uen='202612345A', place_id=relationship['place_id'], country_code='SG',
        assertion='operates_place')


def relation(stores):
    service = app(stores, allow_writes=True)
    place = service.query(query(kind='map_place')).items[0]
    return service, service.propose_relationship(stores['candidate_id'], place.id, permission())


def test_query_distinguishes_registry_from_places_without_creating_entities(stores):
    page = app(stores).query(query(country_code='SG'))
    assert {r.kind for r in page.items} == {'registry_candidate', 'map_place'}
    registry = next(r for r in page.items if r.kind == 'registry_candidate')
    assert registry.geometry is None and registry.confirmations['production'] == 'unknown'
    assert page.total == 2 and page.network_requests == 0
    with Session(stores['engine']) as session:
        assert session.scalar(select(func.count()).select_from(Company)) == 0


def test_query_filters_paginates_and_never_infers_plant(stores):
    service = app(stores)
    a = service.query(query(country_code='SG', limit=1))
    b = service.query(query(country_code='SG', limit=1, offset=a.next_offset))
    assert a.items[0].id != b.items[0].id
    assert service.query(query(provider='osm', text='SYNTHETIC', industry='ready_mix_concrete_manufacturer')).total == 1
    assert service.query(query(bbox=(103.70, 1.3, 103.80, 1.4))).total == 1
    assert service.query(query(country_code='MY')).total == 0
    assert service.query(query(kind='confirmed_facility')).items == []


def test_suggestion_is_memory_only_and_shared_uen_is_not_auto_confirmation(stores):
    service = app(stores)
    suggestions = service.suggestions(stores['candidate_id'])
    assert len(suggestions) == 1 and suggestions[0]['status'] == 'proposed'
    assert suggestions[0]['automatic_merge'] is False
    assert 'shared_uen_requires_review' in suggestions[0]['reasons']
    assert service.relationships() == []


def test_readonly_default_and_unknown_relationship_rights_deny_writes(stores):
    from verdantrock_leads.lead_collection.errors import LeadError
    service = app(stores)
    place = service.query(query(provider='osm')).items[0]
    with pytest.raises(LeadError, match='read_only'):
        service.propose_relationship(stores['candidate_id'], place.id, permission())
    service = app(stores, allow_writes=True)
    with pytest.raises(LeadError, match='rights_denied'):
        service.propose_relationship(stores['candidate_id'], place.id, permission().model_copy(update={'persistence':'unknown'}))


def test_relation_is_idempotent_reuses_reviews_and_copies_no_osm_content(stores):
    service, proposed = relation(stores)
    again = service.propose_relationship(stores['candidate_id'], proposed['place_id'], permission())
    assert proposed['relationship_id'] == again['relationship_id']
    with Session(stores['engine']) as session:
        rows = session.scalars(select(ReviewItem).where(ReviewItem.source_provider == 'lead_collection_link')).all()
        assert len(rows) == 1
        assert 'SYNTHETIC CONCRETE' not in rows[0].evidence_json
        assert 'latitude' not in rows[0].evidence_json


def test_confirm_requires_independent_evidence_and_does_not_change_business_flags(stores):
    from verdantrock_leads.lead_collection.errors import LeadError
    service, proposed = relation(stores)
    with pytest.raises(LeadError, match='independent_evidence_required'):
        service.review_relationship(command(proposed, 'confirm'))
    result = service.review_relationship(command(proposed, 'confirm', evidence=evidence(proposed)))
    assert result['status'] == 'confirmed'
    with Session(stores['engine']) as session:
        candidate = session.get(ACRACandidate, stores['candidate_id'])
        assert candidate.production_confirmation == 'unknown' and candidate.sales_approval == 'pending'
        assert candidate.industry_confirmation == 'unknown' and candidate.company_id is None
        assert session.scalar(select(func.count()).select_from(Company)) == 0


def test_relationship_command_replay_conflict_and_undo(stores):
    from verdantrock_leads.lead_collection.errors import LeadError
    service, proposed = relation(stores)
    cmd = command(proposed, 'confirm', evidence=evidence(proposed))
    result = service.review_relationship(cmd)
    assert service.review_relationship(cmd)['replayed'] is True
    with pytest.raises(LeadError, match='operation_conflict'):
        service.review_relationship(cmd.model_copy(update={'action':'reject'}))
    with pytest.raises(LeadError, match='revision_conflict'):
        service.review_relationship(command(proposed, 'reject'))
    undone = service.review_relationship(command({**proposed, 'revision':result['revision']}, 'undo'))
    assert undone['status'] == 'proposed'
    assert len(service.relationships()[0]['history']) == 2


def test_reject_defer_persist_across_service_instances(stores):
    service, proposed = relation(stores)
    rejected = service.review_relationship(command(proposed, 'reject'))
    assert app(stores).relationships()[0]['status'] == 'rejected'
    deferred = service.review_relationship(command({**proposed,'revision':rejected['revision']}, 'defer'))
    assert deferred['status'] == 'deferred'


def test_stale_source_version_blocks_confirmation(stores):
    from verdantrock_leads.lead_collection.errors import LeadError
    service, proposed = relation(stores)
    import sqlite3
    with sqlite3.connect(stores['osm_database']) as con:
        content = json.loads(con.execute('SELECT content_json FROM osm_records').fetchone()[0])
        content['source_version'] = '3'
        con.execute('UPDATE osm_records SET content_json=?', (json.dumps(content),))
    with pytest.raises(LeadError, match='source_version_changed'):
        service.review_relationship(command(proposed, 'confirm', evidence=evidence(proposed)))


def test_review_export_is_field_scoped_sales_and_osm_are_not_silently_exported(stores, tmp_path):
    from verdantrock_leads.lead_collection.errors import LeadError
    service = app(stores)
    output = tmp_path / 'review.csv'
    result = service.export(query(provider='sg_acra'), output, mode='review')
    assert result['exported_records'] == 1
    rows = list(csv.DictReader(output.open(encoding='utf-8-sig')))
    assert rows[0]['company_name'] == 'SYNTHETIC CONCRETE PTE. LTD.'
    assert 'primary_ssic_code' not in rows[0] and 'latitude' not in rows[0]
    with pytest.raises(LeadError, match='export_denied'):
        service.export(query(provider='osm'), tmp_path/'osm.csv')
    assert not (tmp_path/'osm.csv').exists()
    assert service.export(query(provider='sg_acra'), tmp_path/'sales.csv', mode='sales')['exported_records'] == 0
    with pytest.raises(LeadError, match='output_exists'):
        service.export(query(provider='sg_acra'), output)


def test_query_rights_rechecked_and_csv_injection_defused(stores, tmp_path):
    with Session(stores['engine']) as session, session.begin():
        row = session.get(ACRACandidate, stores['candidate_id'])
        dto = json.loads(row.dto_json)
        dto['raw_company_name'] = '=HYPERLINK("bad")'
        dto['facts']['company_name']['value'] = dto['raw_company_name']
        row.dto_json = json.dumps(dto)
    service = app(stores)
    output=tmp_path/'formula.csv'
    service.export(query(provider='sg_acra'),output)
    assert list(csv.DictReader(output.open(encoding='utf-8-sig')))[0]['company_name'].startswith("'=")
    with Session(stores['engine']) as session, session.begin():
        row=session.get(ACRACandidate,stores['candidate_id']); rights=json.loads(row.rights_json)
        rights['crm_storage']='unknown'; row.rights_json=json.dumps(rights)
    page=service.query(query(provider='sg_acra'))
    assert page.items[0].fields == {}
    with pytest.raises(Exception, match='rights_denied'):
        service.export(query(provider='sg_acra'),tmp_path/'denied.csv')


def test_evidence_view_is_projected_not_raw_personal_payload(stores):
    row=app(stores).query(query(provider='osm')).items[0]
    detail=app(stores).evidence(row.id)
    assert detail['source_license']=='ODbL-1.0'
    assert 'tags' not in json.dumps(detail)
    assert 'phone' not in detail


def test_formal_database_write_protection_works_without_opening_it(stores):
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    from verdantrock_leads.lead_collection.errors import LeadError
    with pytest.raises(LeadError, match='protected_database'):
        LeadCollectionService(Path('data/leads.sqlite3'),stores['osm_database'],allow_writes=True)


def test_safe_errors_never_echo_arbitrary_exception_text(stores):
    from verdantrock_leads.lead_collection.errors import LeadError
    assert str(LeadError('SECRET_KEY_example'))=='internal_error'
    with pytest.raises(LeadError,match='not_found'):
        app(stores).evidence('not-a-real-id')


def test_router_uses_capabilities_rights_priorities_and_no_network(stores):
    from verdantrock_leads.lead_collection.router import CountrySourceRouter
    from verdantrock_leads.lead_collection.contracts import CollectionScope
    router=CountrySourceRouter('config', stores['database'])
    scope=CollectionScope(country_code='SG',region='sg_west_tile8',industries=['ready_mix_concrete_manufacturer'],
        purposes=['registry_identity','place_discovery'])
    a=router.plan(scope); b=router.plan(scope)
    assert a.plan_id==b.plan_id and a.scope_hash==b.scope_hash
    assert {x.provider for x in a.tasks}=={'sg_acra','osm'}
    assert a.actual_requests==0 and a.execution_state is None
    assert next(x for x in a.tasks if x.provider=='sg_acra').mode=='existing_records'
    osm=next(x for x in a.tasks if x.provider=='osm')
    assert not osm.execution_ready and 'source_scope_not_enabled' in osm.blocked_reasons
    assert 'terms_review_required' in osm.blocked_reasons
    assert all(x.execution_id is None for x in a.tasks)


def test_router_never_enables_forbidden_provider_or_expands_country(stores):
    from verdantrock_leads.lead_collection.router import CountrySourceRouter
    from verdantrock_leads.lead_collection.contracts import CollectionScope
    from verdantrock_leads.lead_collection.errors import LeadError
    router=CountrySourceRouter('config', stores['database'])
    with pytest.raises(LeadError,match='scope_not_configured'):
        router.plan(CollectionScope(country_code='CN',region='sg_west_tile8',industries=['ready_mix_concrete_manufacturer']))
    scope=CollectionScope(country_code='SG',region='sg_west_tile8',industries=['ready_mix_concrete_manufacturer'],providers=['google_places','amap','baidu'])
    result=router.plan(scope)
    assert result.tasks and all(not x.execution_ready for x in result.tasks)
    assert all('provider_disabled' in x.blocked_reasons for x in result.tasks)


def test_fusion_router_keeps_one_scope_and_distinct_starting_points(stores):
    from verdantrock_leads.lead_collection.contracts import CollectionScope, PlanLimits
    from verdantrock_leads.lead_collection.errors import LeadError
    from verdantrock_leads.lead_collection.router import CountrySourceRouter

    router = CountrySourceRouter('config', stores['database'])
    scope = CollectionScope(country_code='SG', region='sg_west_tile8', industries=['ready_mix_concrete_manufacturer'])
    limits = PlanLimits(max_requests=0)
    registry = router.plan_fusion(scope, 'registry_first', limits=limits)
    maps = router.plan_fusion(scope, 'map_first', limits=limits)
    assert registry.plan_id != maps.plan_id
    assert [task.provider for task in registry.tasks] == ['sg_acra', 'osm']
    assert [task.provider for task in maps.tasks] == ['osm', 'sg_acra']
    assert router.plan_fusion(scope, 'map_first', limits=limits) == maps
    assert not maps.authorization_created and not maps.automatic_fallback and maps.actual_requests == 0
    assert 'batch_request_limit' in maps.tasks[0].blocked_reasons
    assert 'derivative_rights_review_required' in maps.tasks[0].blocked_reasons
    assert not maps.tasks[0].execution_ready
    with pytest.raises(LeadError, match='invalid_input'):
        router.plan_fusion(scope.model_copy(update={'providers':['sg_acra', 'google_places']}), 'map_first')


def test_router_enforces_total_budget_and_limit_validation(stores):
    from verdantrock_leads.lead_collection.router import CountrySourceRouter
    from verdantrock_leads.lead_collection.contracts import CollectionScope, PlanLimits
    scope=CollectionScope(country_code='SG',region='sg_west_tile8',industries=['ready_mix_concrete_manufacturer'])
    result=CountrySourceRouter('config',stores['database']).plan(scope,limits=PlanLimits(max_requests=0))
    assert 'batch_request_limit' in next(x for x in result.tasks if x.provider=='osm').blocked_reasons
    with pytest.raises(ValueError):PlanLimits(max_bytes=0)
    with pytest.raises(ValueError):query(bbox=(104,2,103,1))


def test_main_cli_exposes_read_only_entry_and_preserves_legacy_commands(stores,capsys):
    from verdantrock_leads.cli import main
    result=main(['leads','--database',str(stores['database']),'--osm-database',str(stores['osm_database']),
        'query','--country','SG','--kind','registry_candidate'])
    assert result==0
    payload=json.loads(capsys.readouterr().out)
    assert payload['schema_version']=='lead-collection.v1' and payload['total']==1


def test_router_rechecks_existing_registry_rights(stores):
    from verdantrock_leads.lead_collection.router import CountrySourceRouter
    from verdantrock_leads.lead_collection.contracts import CollectionScope
    with Session(stores['engine']) as session, session.begin():
        row=session.get(ACRACandidate,stores['candidate_id']); rights=json.loads(row.rights_json)
        rights['crm_storage']='unknown'; row.rights_json=json.dumps(rights)
    plan=CountrySourceRouter('config',stores['database']).plan(CollectionScope(
        country_code='SG',region='sg_west_tile8',industries=['ready_mix_concrete_manufacturer']))
    assert 'registry_rights_denied' in next(t for t in plan.tasks if t.provider=='sg_acra').blocked_reasons


def test_router_priority_specificity_and_conflicts(stores):
    from verdantrock_leads.lead_collection.router import CountrySourceRouter
    from verdantrock_leads.lead_collection.contracts import CollectionScope
    router=CountrySourceRouter('config',stores['database'])
    route=router.config.providers['osm']; route.region_priorities['sg_west_tile8']=9
    route.industry_priorities['ready_mix_concrete_manufacturer']=8
    route.combined_priorities['sg_west_tile8:ready_mix_concrete_manufacturer']=7
    scope=CollectionScope(country_code='SG',region='sg_west_tile8',industries=['ready_mix_concrete_manufacturer'])
    task=next(t for t in router.plan(scope).tasks if t.provider=='osm')
    assert task.priority==7 and task.priority_rule=='region_industry'
    route.combined_priorities['sg_west_tile8:concrete_products_manufacturer']=6
    scope=scope.model_copy(update={'industries':['ready_mix_concrete_manufacturer','concrete_products_manufacturer']})
    task=next(t for t in router.plan(scope).tasks if t.provider=='osm')
    assert 'priority_conflict' in task.blocked_reasons


def test_legacy_operation_collision_is_safe_conflict(stores):
    from verdantrock_leads.lead_collection.errors import LeadError
    from verdantrock_leads.review import apply_action
    service, proposed=relation(stores)
    operation=str(uuid4())
    with Session(stores['engine']) as session, session.begin():
        legacy=session.get(ACRACandidate,stores['candidate_id'])
        apply_action(session,legacy.review_id,'note','Existing reviewer','Existing independent note',
            operation_id=operation,evidence_note='Non JSON legacy evidence note')
    cmd=command(proposed,'reject').model_copy(update={'operation_id':operation})
    with pytest.raises(LeadError,match='operation_conflict'):
        service.review_relationship(cmd)


def test_registry_cannot_relabel_restricted_provider_contents(stores):
    from verdantrock_leads.lead_collection.errors import LeadError
    with Session(stores['engine']) as session,session.begin():
        row=session.get(ACRACandidate,stores['candidate_id'])
        dto=json.loads(row.dto_json); rights=json.loads(row.rights_json)
        dto['provider_id']='google_places';rights['provider_id']='google_places'
        row.dto_json=json.dumps(dto);row.rights_json=json.dumps(rights)
    with pytest.raises(LeadError,match='rights_denied'):
        app(stores).query(query(provider='sg_acra'))


def test_invalid_database_errors_are_safe(stores,tmp_path):
    from verdantrock_leads.lead_collection.errors import LeadError
    bad=tmp_path/'bad.sqlite3';bad.write_text('NOT A DATABASE SECRET EXAMPLE')
    svc=app({**stores,'database':bad})
    with pytest.raises(LeadError,match='database_unavailable'):
        svc.query(query())


def test_independent_evidence_cannot_be_name_only_or_another_pair(stores):
    from verdantrock_leads.lead_collection.contracts import RelationshipEvidence
    from verdantrock_leads.lead_collection.errors import LeadError
    service,proposed=relation(stores)
    with pytest.raises(ValueError):
        RelationshipEvidence(**{**evidence(proposed).model_dump(),'kind':'name_similarity'})
    with pytest.raises(ValueError):
        RelationshipEvidence(**{**evidence(proposed).model_dump(),'url':'https://www.google.com/maps'})
    with pytest.raises(LeadError,match='independent_evidence_required'):
        service.review_relationship(command(proposed,'confirm',evidence=evidence(proposed).model_copy(update={'uen':'202612346B'})))


def test_expired_relationship_grant_blocks_confirm_but_allows_withdrawal(stores):
    from verdantrock_leads.lead_collection.errors import LeadError
    service,proposed=relation(stores)
    with Session(stores['engine']) as session,session.begin():
        item=session.scalar(select(ReviewItem).where(ReviewItem.source_record_id==proposed['relationship_id']))
        data=json.loads(item.evidence_json);data['permission']['expires_at']='2020-01-01T00:00:00Z'
        item.evidence_json=json.dumps(data)
    with pytest.raises(LeadError,match='rights_denied'):
        service.review_relationship(command(proposed,'confirm',evidence=evidence(proposed)))
    assert service.review_relationship(command(proposed,'reject'))['status']=='rejected'


def test_sales_export_needs_independent_approvals_and_approved_field(stores,tmp_path):
    from verdantrock_leads.models import CompanyVerification
    from verdantrock_leads.enrichment.service import EnrichmentService
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    from verdantrock_leads.enrichment.models import FieldEvidence
    with Session(stores['engine']) as session,session.begin():
        svc=ACRAService(session,stores['config']);candidate_id=stores['candidate_id']
        company_id=svc.promote(candidate_id,'Fixture reviewer','Admit isolated registry fixture')
        svc.review(candidate_id,'industry','confirmed','Fixture reviewer','Independent fixture products','https://example.invalid/products')
        svc.review(candidate_id,'production','confirmed','Fixture reviewer','Independent fixture production','https://example.invalid/production')
        EnrichmentService(session).verify_company(company_id,'existence','confirmed','Fixture reviewer',
            'Independent fixture existence','https://example.invalid/identity')
        svc.review(candidate_id,'sales','confirmed','Fixture reviewer','Explicit fixture sales approval','https://example.invalid/approval')
        e=session.scalar(select(FieldEvidence).where(FieldEvidence.company_id==company_id))
        EvidenceManager(session).decide(e.evidence_id,'accept','Fixture reviewer','Permitted registry company name')
    result=app(stores).export(query(provider='sg_acra'),tmp_path/'approved-sales.csv',mode='sales')
    assert result['exported_records']==1


def test_execution_receipt_keeps_unknown_total_separate_from_zero():
    from verdantrock_leads.lead_collection.contracts import ExecutionReceipt
    payload=dict(execution_id=str(uuid4()),task_id=str(uuid4()),plan_id=str(uuid4()),scope_hash='a'*64,
        authorization_id='fixture-only',status='partial',actual_requests=1,processed_records=20,synthetic=True)
    assert ExecutionReceipt(**payload).known_total_records is None
    with pytest.raises(ValueError):ExecutionReceipt(**payload,mode='dry_run')


def test_unified_registration_review_delegates_independent_dimensions_and_undo(stores):
    from verdantrock_leads.lead_collection.contracts import RegistrationReviewCommand
    svc=app(stores,allow_writes=True)
    cmd=RegistrationReviewCommand(candidate_id=stores['candidate_id'],action='confirm',dimension='industry',
        expected_revision='0',operation_id=str(uuid4()),actor='Fixture reviewer',reason='Independent fixture reviewed',
        evidence_url='https://example.invalid/products',rights_status='permitted',rights_basis='ISOLATED FIXTURE ONLY')
    result=svc.review_registration(cmd)
    assert result['industry_confirmation']=='confirmed'
    assert result['production_confirmation']=='unknown' and result['sales_approval']=='pending'
    assert svc.review_registration(cmd)['replayed'] is True
    view=svc.query(query(provider='sg_acra')).items[0]
    assert view.revision==result['revision']
    undo=cmd.model_copy(update={'action':'undo','operation_id':str(uuid4()),'expected_revision':result['revision']})
    assert svc.review_registration(undo)['industry_confirmation']=='unknown'
    assert svc.query(query(provider='sg_acra')).items[0].confirmations['industry']=='unknown'


def test_registration_confirmation_cannot_use_registry_or_unlicensed_evidence(stores):
    from verdantrock_leads.lead_collection.contracts import RegistrationReviewCommand
    from verdantrock_leads.lead_collection.errors import LeadError
    base=dict(candidate_id=stores['candidate_id'],action='confirm',dimension='production',expected_revision='0',
        operation_id=str(uuid4()),actor='Fixture reviewer',reason='Source code only is insufficient')
    with pytest.raises(ValueError):
        RegistrationReviewCommand(**base,evidence_url='https://data.gov.sg/datasets/test/view')
    with pytest.raises(LeadError,match='independent_evidence_required'):
        app(stores,allow_writes=True).review_registration(RegistrationReviewCommand(**base))


def test_tightened_osm_field_policy_blocks_reading_existing_contents(stores):
    from verdantrock_leads.lead_collection.errors import LeadError
    service=app(stores)
    # Simulate a newly loaded restrictive company policy, not source content.
    service.maps.field_policies={'osm': {'odbl': []}}
    with pytest.raises(LeadError,match='rights_denied'):
        service.query(query(provider='osm'))
    assert service.query(query(provider='sg_acra')).total==1


def test_tightened_registry_configuration_blocks_old_grant_export(stores,tmp_path):
    from verdantrock_leads.lead_collection.errors import LeadError
    service=app(stores)
    service.registry.config.rights.crm_storage='denied'
    assert service.query(query(provider='sg_acra')).items[0].fields=={}
    with pytest.raises(LeadError,match='rights_denied'):
        service.export(query(provider='sg_acra'),tmp_path/'revoked.csv')


def test_current_rights_ceiling_does_not_restrict_existing_verified_a_shard_to_legacy_c(stores):
    # The legacy config only lists C; verified batch imports also retained A/B.
    a_dataset='d_8575e84912df3c28995b8e6e0e05205a'
    with Session(stores['engine']) as session,session.begin():
        candidate=session.get(ACRACandidate,stores['candidate_id'])
        dto=json.loads(candidate.dto_json);rights=json.loads(candidate.rights_json)
        dto['dataset_id']=a_dataset;rights['dataset_id']=a_dataset
        dto['facts']['company_name']['source_url']=f'https://data.gov.sg/datasets/{a_dataset}/view'
        candidate.dto_json=json.dumps(dto);candidate.rights_json=json.dumps(rights)
    page=app(stores).query(query(provider='sg_acra'))
    assert page.total==1 and page.items[0].fields['company_name']=='SYNTHETIC CONCRETE PTE. LTD.'
