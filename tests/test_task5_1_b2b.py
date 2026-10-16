from datetime import datetime,timezone,timedelta
import pytest


def record(kind='legal_entity'):
    from verdantrock_leads.b2b_sources.models import EnterpriseDTO,FieldFact
    return EnterpriseDTO(provider_id='offline_example',product_id='fixture',dataset_id='synthetic',
        source_record_id=kind,country_code='SG',identity_kind=kind,synthetic=True,
        facts={'company_name':FieldFact(value='Fixture Cement',source_url='https://example.org/fixture',
            observed_at=datetime.now(timezone.utc),evidence_kind='registry')},registration_number='fixture-123')


def grant(**kw):
    from verdantrock_leads.b2b_sources.models import RightsGrant
    data=dict(provider_id='offline_example',product_id='fixture',dataset_id='synthetic',contract_reference='fixture-only',
        license_url='https://example.org/license',countries=['SG'],identity_kinds=['legal_entity'],fields=['company_name'],
        commercial_internal='permitted',b2b_prospecting='permitted',crm_storage='permitted',csv_export='permitted',
        retention='permitted',reviewer='test',reviewed_at=datetime.now(timezone.utc))
    return RightsGrant(**{**data,**kw})


def test_identity_kinds_never_imply_factory_or_existence():
    for kind in ['legal_entity','branch','facility','place']:
        r=record(kind)
        assert r.industry_confirmation=='unknown' and r.existence_confirmation=='unknown'
        assert r.contact_confirmation=='unknown' and r.purchase_need_confirmation=='unknown'


@pytest.mark.parametrize('changes',[{'crm_storage':'unknown'},{'b2b_prospecting':'denied'},
    {'restricted_for_marketing':True},{'retention':'unknown'},{'countries':['MY']},{'product_id':'other'},
    {'expires_at':datetime.now(timezone.utc)-timedelta(days=1)},{'fields':['website']}])
def test_field_rights_fail_closed(changes):
    from verdantrock_leads.b2b_sources.adapter import field_allowed
    assert not field_allowed(record(),grant(**changes),'company_name','crm')


def test_proposals_memory_only_no_synthetic_to_formal():
    from verdantrock_leads.b2b_sources.adapter import prepare_enrichment
    with pytest.raises(ValueError):prepare_enrichment(record(),grant(),company_id='target')
    result=prepare_enrichment(record().model_copy(update={'synthetic':False}),grant(),company_id='target')
    assert result['requires_human_review'] and result['persisted'] is False
    assert result['facts'][0]['source_record_id']=='legal_entity'
    assert result['facts'][0]['source_url']=='https://example.org/fixture'
    assert result['facts'][0]['permission_reference']=='fixture-only'


def test_offline_adapter_not_named_supplier_no_key_leak(monkeypatch):
    from verdantrock_leads.b2b_sources.adapter import OfflineExampleAdapter,connection_preflight,Budget
    from verdantrock_leads.b2b_sources.models import ProviderConnection
    c=ProviderConnection(provider_id='vendor',credential_env='TASK5_1_FIXTURE_KEY',enabled=True)
    monkeypatch.delenv(c.credential_env,raising=False)
    assert connection_preflight(c,Budget())['status']=='missing_credential'
    monkeypatch.setenv(c.credential_env,'sensitive-fixture-value')
    result=connection_preflight(c,Budget())
    assert result['status']=='awaiting_authorization' and 'sensitive-fixture-value' not in str(result)
    assert OfflineExampleAdapter([record()]).search(country_code='SG',max_records=1)[0].synthetic


def test_budget_unknown_price_blocks_and_limit():
    from verdantrock_leads.b2b_sources.adapter import Budget,budget_preview
    assert budget_preview(Budget(),requests=1)['executable'] is False
    assert budget_preview(Budget(unit_microusd=32000),requests=3)['reserved_microusd']==96000
    assert budget_preview(Budget(unit_microusd=32000,spent_microusd=950000),requests=3)['executable'] is False
    with pytest.raises(ValueError):budget_preview(Budget(),requests=4)


def test_catalog_scores_unknown_range_and_permissions_gate():
    from verdantrock_leads.b2b_sources.catalog import load_catalog,score
    catalog=load_catalog('config')
    assert len(catalog.providers)>=6 and sum(x.recommend_investigation for x in catalog.providers)<=3
    fsq=next(x for x in catalog.providers if x.id=='foursquare_api')
    assert fsq.b2b_prospecting=='denied' and score(fsq,catalog.weights)['immediately_integrable'] is False
    for p in catalog.providers:
        s=score(p,catalog.weights)
        assert 0<=s['lower_bound']<=s['upper_bound']<=100
        assert not s['immediately_integrable']
    oc=next(x for x in catalog.providers if x.id=='opencorporates')
    assert score(oc,catalog.weights)['unknown_criteria']


def test_registration_match_is_review_candidate_never_merge():
    from verdantrock_leads.b2b_sources.adapter import duplicate_candidates
    a=record().model_copy(update={'synthetic':False});b=record('facility').model_copy(update={'synthetic':False})
    matches=duplicate_candidates(a,[b])
    assert matches[0]['automatic_merge'] is False and matches[0]['reason']=='shared_registration_requires_identity_review'
