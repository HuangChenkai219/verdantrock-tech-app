"""Synthetic fixtures only; never represent these as real collection results."""
from pathlib import Path
import json
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from verdantrock_leads.config import load_config
from verdantrock_leads.models import Base, Company, PlaceRecord, MatchResult
from verdantrock_leads.storage import persist, add_review, record_assessment
from verdantrock_leads.multi_source.config import load_provider_config
from verdantrock_leads.multi_source.policy import allowed, PolicyError
from verdantrock_leads.multi_source.types import SearchRequest, ProviderError
from verdantrock_leads.multi_source.google_places import GooglePlaces, field_mask
from verdantrock_leads.multi_source.osm import adapt_osm, overpass_query
from verdantrock_leads.multi_source.usage import UsageLedger
from verdantrock_leads.multi_source.evaluation import overlap

ROOT = Path(__file__).resolve().parents[1]


def request(**kwargs):
    return SearchRequest(country_code="MY", region="Kuala Lumpur", bbox=(101.6, 3.0, 101.8, 3.2),
                         queries=["ready mix concrete"], **kwargs)


class FakeTransport:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return next(self.responses)


def test_old_configuration_without_provider_files(tmp_path):
    assert load_provider_config(tmp_path).providers["google_places"].enabled is False
    assert load_config(ROOT / "config").country("MY").name == "Malaysia"


def test_hard_field_policy_cannot_allow_google_company_data():
    assert allowed("google_places", "source_record_id", "identifiers")
    assert not allowed("google_places", "company_name", "central")
    assert not allowed("google_places", "company_name", "log")
    assert not allowed("osm", "company_name", "central")
    assert allowed("osm", "company_name", "odbl")
    assert not allowed("new_unknown", "company_name", "central")


@pytest.mark.parametrize("function", [persist, add_review, record_assessment])
@pytest.mark.parametrize("provider", ["google_places", "osm"])
def test_legacy_storage_rejects_restricted_sources(tmp_path, function, provider):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.sqlite3'}")
    Base.metadata.create_all(engine)
    record = PlaceRecord(source_provider=provider, source_record_id="fixture", source_version="test",
                         company_name="SECRET RAW CONTENT", country_code="MY", latitude=3.1, longitude=101.7)
    with Session(engine) as session, session.begin():
        with pytest.raises(PolicyError):
            if function == persist:
                function(session, record, MatchResult(match_score=50, status="review"))
            elif function == add_review:
                function(session, record, "review", [])
            else:
                function(session, record, MatchResult(match_score=50, status="review"), "hash")
        assert session.scalar(select(Company)) is None


def test_google_pagination_mask_and_no_coordinate_invention(monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "fixture-key")
    transport = FakeTransport([{"places": [{"id": "a"}], "nextPageToken": "tok"},
                               {"places": [{"id": "b"}]}])
    batch = GooglePlaces(transport).search(request())
    assert [c.source_record_id for c in batch.candidates] == ["a", "b"]
    assert batch.candidates[0].latitude is None and batch.candidates[0].company_name is None
    first, second = transport.calls
    assert first[2]["headers"]["X-Goog-FieldMask"] == "places.id,nextPageToken"
    assert second[2]["json"]["pageToken"] == "tok"
    assert {k:v for k,v in first[2]["json"].items() if k != "pageToken"} == {
        k:v for k,v in second[2]["json"].items() if k != "pageToken"}
    assert "locationRestriction" in first[2]["json"]
    assert not batch.exhaustive


def test_google_cap_repeated_tokens_and_bias(monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "fixture-key")
    transport = FakeTransport([{"places": [{"id": "a"}], "nextPageToken": "tok"}])
    batch = GooglePlaces(transport).search(request(max_pages=1, geo_mode="bias"))
    assert batch.truncated and "locationBias" in transport.calls[0][2]["json"]


def test_google_no_key_makes_no_request(monkeypatch, tmp_path):
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    transport = FakeTransport([])
    with pytest.raises(ProviderError, match="missing_api_key"):
        GooglePlaces(transport, dotenv_path=tmp_path / ".env").search(request())
    assert not transport.calls


def test_masks_and_sku_prices():
    assert field_mask("search", "discovery")[1:] == ("text_search_pro", 32000)
    assert field_mask("search", "contacts")[1:] == ("text_search_enterprise", 35000)
    assert field_mask("details", "contacts")[1:] == ("details_enterprise", 20000)
    with pytest.raises(ProviderError):
        field_mask("search", "*")


def test_osm_mapping_and_missing_contact():
    candidate = adapt_osm({"type":"way", "id":123, "version":3,
                          "center":{"lat":3.1,"lon":101.7},
                          "tags":{"name":"Fixture", "man_made":"works", "product":"concrete"}}, "MY", "Kuala Lumpur")
    assert candidate.source_record_id == "way/123"
    assert "concrete_manufacturer" in candidate.taxonomy
    assert candidate.phone is None and candidate.source_license == "ODbL-1.0"
    assert candidate.metadata["coordinate_kind"] == "bbox_center"
    assert 'industrial"="concrete_plant' in overpass_query(request().bbox, 25)


def test_atomic_usage_limits_and_budget(tmp_path):
    ledger = UsageLedger(tmp_path / "usage.sqlite3")
    from verdantrock_leads.multi_source.config import Limits
    limits = Limits(max_requests_per_run=2, max_requests_per_day=3, monthly_budget_usd="0.04")
    ledger.reserve("google_places", "r1", "search", "text_search_pro", 32000, limits)
    with pytest.raises(ProviderError, match="monthly_budget"):
        ledger.reserve("google_places", "r2", "search", "text_search_pro", 32000, limits)
    assert ledger.summary("google_places")["requests"] == 1
    limits.monthly_budget_usd = "1"
    ledger.reserve("google_places", "r1", "search", "text_search_pro", 32000, limits)
    with pytest.raises(ProviderError, match="run_quota"):
        ledger.reserve("google_places", "r1", "search", "text_search_pro", 32000, limits)


def test_cross_source_overlap_is_conservative():
    a = adapt_osm({"type":"node","id":1,"lat":3.1,"lon":101.7,
                   "tags":{"name":"Alpha Concrete", "website":"https://alpha.example"}}, "MY", "Kuala Lumpur")
    b = a.model_copy(update={"source_provider":"overture", "source_record_id":"b"})
    result = overlap([a], [b])
    assert result["possible_overlap"] == 1 and result["auto_merged"] == 0
    with pytest.raises(PolicyError):
        overlap([a.model_copy(update={"source_provider":"google_places"})], [b])


def test_transport_sanitizes_errors_and_reserves_retries(tmp_path):
    from verdantrock_leads.multi_source.http import Transport
    from verdantrock_leads.multi_source.config import Limits
    class BrokenSession:
        def request(self, *args, **kwargs):
            raise RuntimeError("fixture-key SECRET RAW GOOGLE BODY")
    ledger = UsageLedger(tmp_path / "usage.sqlite3")
    transport = Transport(ledger, "google_places", "r1", Limits(retries=1), "test",
                          session=BrokenSession(), sleeper=lambda _:None)
    with pytest.raises(ProviderError) as failure:
        transport.request("POST", "https://example.invalid", operation="search", sku="text_search_pro", cost=32000)
    assert str(failure.value) == "network_error"
    assert ledger.summary()["requests"] == 2
    assert b"SECRET RAW" not in (tmp_path / "usage.sqlite3").read_bytes()


def test_odbl_database_idempotence_and_rejection(tmp_path):
    from verdantrock_leads.multi_source.odbl_store import ODbLStore
    store = ODbLStore(tmp_path / "osm.sqlite3")
    candidate = adapt_osm({"type":"node","id":1,"lat":3.1,"lon":101.7,
                           "tags":{"name":"Concrete Factory","product":"concrete","man_made":"works"}}, "MY", "KL")
    assert store.save(candidate, {"status":"review"}, "hash")
    assert not store.save(candidate, {"status":"review"}, "hash")
    assert len(store.records()) == 1
    with pytest.raises(PolicyError):
        store.save(candidate.model_copy(update={"source_provider":"google_places"}), {}, "hash")


def test_source_service_google_never_persists_content(tmp_path, monkeypatch):
    from verdantrock_leads.multi_source.service import search_source, migrate
    from verdantrock_leads.multi_source.google_places import adapt_google
    from verdantrock_leads.multi_source.types import SearchBatch
    config = load_config(ROOT / "config")
    config.app.database_url = f"sqlite:///{tmp_path / 'formal.sqlite3'}"
    config.app.log_dir = str(tmp_path / "logs")
    migrate(config)
    request_obj = request(profile="contacts")
    candidate = adapt_google({"id":"allowed-id", "displayName":{"text":"SECRET RAW GOOGLE BODY"}}, request_obj)
    class Adapter:
        def search(self, req):
            return SearchBatch(candidates=[candidate], returned=1, queries=1)
    providers = load_provider_config(ROOT / "config")
    providers.providers["google_places"].enabled = True
    result = search_source(config, providers, "google_places", request_obj, adapter=Adapter())
    assert result["industry_candidates"] is None
    assert result["possible_duplicates"] is None
    assert result["has_next_page"] is False
    assert result["permitted_ids_saved"] == 1
    assert b"SECRET RAW" not in (tmp_path / "formal.sqlite3").read_bytes()
    assert all("SECRET RAW" not in p.read_text() for p in (tmp_path / "logs").glob("*.json"))
    second = search_source(config,providers,"google_places",request_obj,adapter=Adapter())
    assert second["permitted_ids_saved"] == 0
    import sqlite3
    with sqlite3.connect(tmp_path/"formal.sqlite3") as con:
        assert con.execute("SELECT count(*) FROM provider_identifiers").fetchone()[0]==1


def test_keyword_extensions_and_equipment_exclusion():
    from verdantrock_leads.classifier import classify
    config = load_config(ROOT / "config")
    record = PlaceRecord(source_provider="overture", source_record_id="fixture", source_version="test",
                         company_name="Cementitious Materials Manufacturer", country_code="MY", latitude=3.1, longitude=101.7)
    def match(name):
        return classify(record.model_copy(update={"company_name":name}), config.industries, config.scoring, config.taxonomy_map, config.roles)
    assert match("Cementitious Materials Manufacturer").industry_category == "slag_and_admixtures"
    assert match("Ready Mix Concrete Equipment Manufacturer").status == "excluded"
    for name in ("Cement Grinding Equipment Manufacturer","Precast Products Equipment Manufacturer",
                 "Dry Mix Mortar Equipment Manufacturer","Concrete Products Equipment Manufacturer"):
        assert match(name).status == "excluded"


def test_old_dry_runner_rejects_google_before_logging(tmp_path):
    from unittest.mock import patch
    from shapely.geometry import box
    from verdantrock_leads.geo import Boundary
    from verdantrock_leads.runner import run
    config = load_config(ROOT / "config")
    config.app.log_dir = str(tmp_path / "logs")
    class Adapter:
        def version(self): return "test"
        def iter_places(self, *args):
            yield PlaceRecord(source_provider="google_places",source_record_id="allowed-id",source_version="test",
                company_name="SECRET RAW GOOGLE BODY",country_code="MY",latitude=3.1,longitude=101.7)
    with patch("verdantrock_leads.runner.fetch_boundary",return_value=Boundary(box(101.6,3,101.8,3.2),"test","test","test")):
        with pytest.raises(RuntimeError):
            run(config,"MY","Kuala Lumpur",dry_run=True,provider=Adapter())
    assert all("SECRET RAW" not in p.read_text() for p in (tmp_path / "logs").glob("*.log"))


def test_google_record_limit_marks_dropped_results(monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY","fixture-key")
    batch = GooglePlaces(FakeTransport([{"places":[{"id":"a"},{"id":"b"}]}])).search(request(max_records=1))
    assert batch.truncated and len(batch.candidates)==1


def test_partial_google_pages_survive_quota_stop(monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY","fixture-key")
    class Transport(FakeTransport):
        def request(self,*args,**kwargs):
            if self.calls: raise ProviderError("run_quota")
            return super().request(*args,**kwargs)
    batch = GooglePlaces(Transport([{"places":[{"id":"a"}],"nextPageToken":"next"}])).search(request())
    assert batch.returned==1 and batch.error_code=="run_quota" and batch.truncated
    assert batch.candidates[0].source_record_id=="a"


def test_unknown_provider_error_cannot_include_raw_content():
    assert str(ProviderError("SECRET RAW GOOGLE BODY")) == "adapter_error"


def test_provider_config_rejects_literal_secrets():
    from verdantrock_leads.multi_source.config import ProviderSpec
    from pydantic import ValidationError
    data=load_provider_config(ROOT / "config").providers["google_places"].model_dump()
    data["options"]["api_key"]="fixture-secret"
    with pytest.raises(ValidationError): ProviderSpec.model_validate(data)


def test_google_details_mask_and_attribution(monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY","fixture-key")
    t=FakeTransport([{"id":"a","displayName":{"text":"Fixture"},"attributions":[{"provider":"fixture"}]}])
    c=GooglePlaces(t).details("a",request(profile="contacts"))
    assert c.company_name=="Fixture" and c.email is None
    assert c.attributions==[{"provider":"fixture"}]
    assert "places." not in t.calls[0][2]["headers"]["X-Goog-FieldMask"]
    assert "Fixture" not in repr(c)


@pytest.mark.parametrize("code",[403,429,500])
def test_http_errors_never_leak_response_content(tmp_path,code):
    from verdantrock_leads.multi_source.http import Transport
    from verdantrock_leads.multi_source.config import Limits
    class Response:
        status_code=code
        headers={}
        def iter_content(self,**kwargs):
            yield b'SECRET RAW GOOGLE BODY'
        def close(self): pass
    class Session:
        def request(self,*args,**kwargs):return Response()
    ledger=UsageLedger(tmp_path/'usage.sqlite3')
    transport=Transport(ledger,'google_places','run',Limits(),'test',session=Session(),sleeper=lambda _:None)
    with pytest.raises(ProviderError) as exc:
        transport.request('GET','https://example.invalid',operation='details',sku='details_pro',cost=17000)
    assert 'SECRET RAW' not in str(exc.value)
    assert ledger.summary()['requests']==1
    assert b'SECRET RAW' not in (tmp_path/'usage.sqlite3').read_bytes()


def test_daily_limit_is_shared_across_runs(tmp_path):
    from verdantrock_leads.multi_source.config import Limits
    ledger=UsageLedger(tmp_path/'usage.sqlite3')
    limits=Limits(max_requests_per_day=1)
    ledger.reserve('osm','a','search','overpass',0,limits)
    with pytest.raises(ProviderError,match='daily_quota'):
        ledger.reserve('osm','b','search','overpass',0,limits)


def test_field_config_can_only_tighten():
    policy={'google_places':{'central':['*']},'overture':{'central':[]}}
    assert not allowed('google_places','company_name','central',policy)
    assert not allowed('overture','company_name','central',policy)


def test_failed_source_is_not_reported_as_zero_overlap(tmp_path):
    from verdantrock_leads.multi_source.service import migrate,compare_sources
    config=load_config(ROOT/'config')
    config.app.database_url=f"sqlite:///{tmp_path/'formal.sqlite3'}"
    migrate(config)
    providers=load_provider_config(ROOT/'config')
    providers.providers['osm'].options['database']=str(tmp_path/'never_downloaded.sqlite3')
    result=compare_sources(config,providers)
    assert result['osm_vs_retained_overture_enterprises']['possible_overlap'] is None
    assert result['osm_vs_retained_overture_enterprises']['status']=='unavailable'


@pytest.mark.parametrize('provider,destination',[('osm','odbl'),('overture','central')])
def test_partial_field_policy_blocks_full_record_write(tmp_path,provider,destination):
    from verdantrock_leads.multi_source.service import migrate,search_source
    from verdantrock_leads.multi_source.types import SearchBatch
    from verdantrock_leads.multi_source.overture import adapt_record
    config=load_config(ROOT/'config')
    config.app.database_url=f"sqlite:///{tmp_path/'formal.sqlite3'}"
    config.app.log_dir=str(tmp_path/'logs')
    migrate(config)
    providers=load_provider_config(ROOT/'config')
    providers.field_policies[provider][destination]=['company_name']
    providers.providers['osm'].options['database']=str(tmp_path/'osm.sqlite3')
    osm=adapt_osm({'type':'node','id':1,'lat':3.1,'lon':101.7,
                  'tags':{'name':'Fixture concrete plant','phone':'FORBIDDEN-PHONE','man_made':'works','product':'concrete'}},'MY','Kuala Lumpur')
    record=PlaceRecord(source_provider='overture',source_record_id='fixture',source_version='test',
        company_name='Fixture concrete plant',phone='FORBIDDEN-PHONE',country_code='MY',latitude=3.1,longitude=101.7)
    class Adapter:
        def search(self,req):return SearchBatch(candidates=[osm if provider=='osm' else adapt_record(record)],returned=1)
    result=search_source(config,providers,provider,request(),adapter=Adapter())
    assert result['error_code']=='field_storage_denied'
    assert b'FORBIDDEN-PHONE' not in (tmp_path/'formal.sqlite3').read_bytes()
    if (tmp_path/'osm.sqlite3').exists():
        assert b'FORBIDDEN-PHONE' not in (tmp_path/'osm.sqlite3').read_bytes()


def test_rate_slots_shared_across_transport_instances(tmp_path):
    from verdantrock_leads.multi_source.config import Limits
    from verdantrock_leads.multi_source.usage import UsageLedger
    ledger=UsageLedger(tmp_path/'usage.sqlite3')
    limits=Limits(min_interval_seconds=2)
    first=ledger.reserve('google_places','run1','search','text_search_ids',0,limits)
    second=ledger.reserve('google_places','run2','search','text_search_ids',0,limits)
    assert ledger.wait_seconds(first) < 1
    assert ledger.wait_seconds(second) > 1


def test_osm_store_rejects_existing_unrelated_database(tmp_path):
    import sqlite3
    from verdantrock_leads.multi_source.odbl_store import ODbLStore
    path=tmp_path/'unrelated.sqlite3'
    with sqlite3.connect(path) as con:con.execute('CREATE TABLE valuable_data(id INTEGER)')
    with pytest.raises(PolicyError,match='odbl_database_must_be_separate'):
        ODbLStore(path)
    with sqlite3.connect(path) as con:
        assert con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()==[('valuable_data',)]


def test_legacy_storage_honours_optional_field_policy(tmp_path):
    engine=create_engine(f"sqlite:///{tmp_path/'test.sqlite3'}")
    Base.metadata.create_all(engine)
    record=PlaceRecord(source_provider='overture',source_record_id='fixture',source_version='test',
        company_name='Fixture Concrete Plant',phone='FORBIDDEN-PHONE',country_code='MY',latitude=3.1,longitude=101.7)
    with Session(engine) as session,session.begin():
        with pytest.raises(PolicyError,match='field_storage_denied'):
            persist(session,record,MatchResult(match_score=50,status='review'),
                    field_policies={'overture':{'central':['company_name']}})


def test_core_config_retains_provider_field_policy():
    config=load_config(ROOT/'config')
    assert config.provider_field_policies['google_places']['central']==[]


def test_osm_quality_does_not_confirm_existence_or_value(tmp_path):
    from verdantrock_leads.multi_source.odbl_store import ODbLStore
    store=ODbLStore(tmp_path/'osm.sqlite3')
    candidate=adapt_osm({'type':'node','id':1,'lat':3.1,'lon':101.7,
        'tags':{'name':'Fixture Concrete','man_made':'works','product':'concrete'}},'MY','Kuala Lumpur')
    store.save(candidate,{'status':'matched','match_score':100},'test')
    report=store.quality_report()
    assert report['pending_human_review']==1 and report['industry_confirmed']==0
    item=report['records'][0]
    assert item['business_value_score'] is None and item['truth_confidence_index'] is None
    assert item['industry_match_confidence']==100 and item['contact_observed_count']==0
