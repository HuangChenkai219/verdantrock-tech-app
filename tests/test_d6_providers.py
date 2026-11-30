"""D6 controlled offline adapters: synthetic evidence, never Provider requests."""
import json
from hashlib import sha256
from uuid import UUID

import pyarrow as pa
import pyarrow.parquet as pq
import pytest


def query(provider='osm', **changes):
    from verdantrock_leads.lead_collection.provider_protocol import ProviderQuery
    value = dict(provider=provider, country_code='SG', region='Singapore',
                 bbox=(103.6, 1.2, 104.0, 1.5), industry='ready_mix',
                 industry_priority=1, provider_priority=10,
                 purposes=['place_discovery'], queries=[dict(language='en', terms=['concrete'], exclusions=['retail'])],
                 configuration_hash='a' * 64, query_id='10000000-0000-4000-8000-000000000001')
    value.update(changes)
    return ProviderQuery.model_validate(value)


def test_two_independent_sources_preserve_provenance_and_never_merge_colocation():
    from verdantrock_leads.lead_collection.provider_protocol import run_offline_query
    osm = run_offline_query(query(), 'd6.sg.osm.v1')
    ov = run_offline_query(query('overture'), 'd6.sg.overture.v1')
    assert [r.source_record_id for r in osm.records] == ['node/960001', 'node/960002']
    assert len(ov.records) == 1
    assert osm.duplicates == 1 and osm.network_requests == ov.network_requests == 0
    assert len({r.id for r in [*osm.records, *ov.records]}) == 3
    assert osm.records[0].fields['address'] == osm.records[1].fields['address']
    assert all(r.synthetic and r.source_version and r.observed_at.tzinfo for r in [*osm.records, *ov.records])
    assert osm.records[0].rights.storage_partition == 'odbl'
    assert ov.records[0].rights.crm_storage == 'unknown'
    assert all(not r.permitted_destinations or 'sales' not in r.permitted_destinations for r in osm.records)
    assert UUID(osm.records[0].id)


def test_actual_keyword_exclusion_bbox_and_source_version_filter():
    from verdantrock_leads.lead_collection.provider_protocol import run_offline_query, OfflineProviderError
    result = run_offline_query(query(queries=[dict(language='zh', terms=['混凝土'], exclusions=['retail'])]), 'd6.sg.osm.v1')
    assert [r.source_record_id for r in result.records] == ['node/960001']
    assert not run_offline_query(query(bbox=(103.6, 1.2, 103.65, 1.25)), 'd6.sg.osm.v1').records
    with pytest.raises(OfflineProviderError, match='source_version_changed'):
        run_offline_query(query(source_version='other'), 'd6.sg.osm.v1')


@pytest.mark.parametrize('fixture', ['../../data/leads.sqlite3', 'https://untrusted.invalid/x', 'd6.sg.acra.v1'])
def test_fixture_scope_cannot_become_arbitrary_path_url_or_different_provider(fixture):
    from verdantrock_leads.lead_collection.provider_protocol import run_offline_query, OfflineProviderError
    with pytest.raises(OfflineProviderError, match='fixture_scope'):
        run_offline_query(query(), fixture)


def test_budget_excess_fails_without_partial_batch():
    from verdantrock_leads.lead_collection.provider_protocol import run_offline_query, OfflineProviderError
    with pytest.raises(OfflineProviderError, match='record_limit'):
        run_offline_query(query(budget=dict(max_records=1)), 'd6.sg.osm.v1')
    with pytest.raises(OfflineProviderError, match='byte_limit'):
        run_offline_query(query(budget=dict(max_bytes=1024)), 'd6.sg.osm.v1')


def test_acra_filtered_csv_adapter_retains_registry_scope_and_synthetic_flag():
    from verdantrock_leads.lead_collection.provider_protocol import run_offline_query
    # The ACRA fixture uses a projected registry filter, without map keywords.
    result = run_offline_query(query('sg_acra', purposes=['registry_identity'], queries=[]), 'd6.sg.acra.v1')
    assert result.strategy == 'projected_filtered_csv' and result.network_requests == 0
    assert len(result.records) == 1
    row = result.records[0]
    assert row.kind == 'registry_candidate' and row.synthetic
    assert row.source_record_id == '209912345A'
    assert row.geometry is None and row.rights.crm_storage == 'unknown'


def parquet_bytes():
    table = pa.Table.from_pylist([
        dict(id='inside', bbox=dict(xmin=103.8, xmax=103.8, ymin=1.3, ymax=1.3), names=dict(primary='Synthetic Concrete')),
        dict(id='outside', bbox=dict(xmin=100.0, xmax=100.0, ymin=5.0, ymax=5.0), names=dict(primary='Outside')),
    ])
    sink = pa.BufferOutputStream()
    pq.write_table(table, sink, row_group_size=1)
    return sink.getvalue().to_pybytes()


def test_non_spatial_stac_uses_verified_local_regional_parquet_and_rowgroup_bbox():
    from verdantrock_leads.multi_source.overture_controlled.local_locator import VerifiedRegionalParquet, select_local_records
    raw = parquet_bytes()
    asset = VerifiedRegionalParquet(asset_id='trusted-sg', release='2026-09-23.1',
        official_url='https://overturemaps-us-west-2.s3.amazonaws.com/release/2026-09-23.1/theme=places/type=place/part-00000.parquet',
        sha256=sha256(raw).hexdigest(), byte_size=len(raw), country_code='SG',
        region_bbox=(99.0, 1.0, 105.0, 6.0), synthetic=True)
    result = select_local_records(asset, raw, bbox=(103.6, 1.2, 104.0, 1.5), max_bytes=65536, max_records=5)
    assert [r['id'] for r in result['records']] == ['inside']
    assert result['row_groups_read'] == [0] and result['network_requests'] == 0
    assert result['strategy'] == 'verified_local_regional_parquet'


def test_locator_rejects_wrong_digest_untrusted_url_and_wildcard_without_reading_remote():
    from verdantrock_leads.multi_source.overture_controlled.local_locator import VerifiedRegionalParquet, select_local_records, LocatorError
    from pydantic import ValidationError
    value = dict(asset_id='trusted-sg', release='2026-09-23.1',
        official_url='https://evil.invalid/global.parquet', sha256='a' * 64,
        byte_size=12, country_code='SG', region_bbox=(103.6, 1.2, 104.0, 1.5), synthetic=True)
    with pytest.raises(ValidationError):
        VerifiedRegionalParquet(**value)
    value['official_url'] = 'https://overturemaps-us-west-2.s3.amazonaws.com/release/2026-09-23.1/theme=places/type=place/part-00000.parquet'
    with pytest.raises(LocatorError, match='asset_changed'):
        select_local_records(VerifiedRegionalParquet(**value), b'notparquet', bbox=(103.6, 1.2, 104.0, 1.5))


def test_overture_runner_executes_local_parquet_route_and_respects_total_byte_budget():
    from verdantrock_leads.lead_collection.provider_protocol import run_offline_query, OfflineProviderError
    result = run_offline_query(query('overture'), 'd6.sg.overture.v1')
    assert result.strategy == 'verified_local_regional_parquet'
    assert result.bytes_read > 2000
    with pytest.raises(OfflineProviderError, match='byte_limit'):
        run_offline_query(query('overture', budget=dict(max_bytes=2048)), 'd6.sg.overture.v1')


def test_offline_my_source_is_distinct_and_query_mutation_cannot_bypass_validation():
    from verdantrock_leads.lead_collection.provider_protocol import run_offline_query
    from pydantic import ValidationError
    result = run_offline_query(query(country_code='MY', region='Kuala Lumpur', bbox=(101.6, 3.0, 101.8, 3.3)), 'd6.my.osm.v1')
    assert [r.source_record_id for r in result.records] == ['node/960101']
    altered = query()
    altered.bbox = (float('nan'), 0, 104, 2)
    with pytest.raises(ValidationError):
        run_offline_query(altered, 'd6.sg.osm.v1')


def test_compiler_canonical_scope_uses_fixed_sg_tile_without_losing_inputs():
    from verdantrock_leads.lead_collection.provider_protocol import run_offline_query
    selected = query(region='sg_west_tile8', industry='ready_mix_concrete_manufacturer',
                     bbox=(103.7261308, 1.3299809, 103.8469117, 1.40041635),
                     queries=[dict(language='en', terms=['ready mix concrete'], exclusions=['retail'])])
    result = run_offline_query(selected, 'd6.sg.osm.v1')
    assert len(result.records) == 2
    assert all(r.region == 'sg_west_tile8' and r.industry == 'ready_mix_concrete_manufacturer' for r in result.records)


def test_network_disabled_even_for_permitted_offline_execution(monkeypatch):
    import requests
    import socket
    from verdantrock_leads.lead_collection.provider_protocol import run_offline_query
    def reject(*args, **kwargs):
        pytest.fail('offline Provider attempted network')
    monkeypatch.setattr(requests.sessions.Session, 'request', reject)
    monkeypatch.setattr(socket, 'create_connection', reject)
    assert len(run_offline_query(query('overture'), 'd6.sg.overture.v1').records) == 1
    assert len(run_offline_query(query(), 'd6.sg.osm.v1').records) == 2


def test_locator_applies_scan_decode_and_regional_limits_before_returning_rows():
    from verdantrock_leads.multi_source.overture_controlled.local_locator import VerifiedRegionalParquet, select_local_records, LocatorError
    raw = parquet_bytes()
    asset = VerifiedRegionalParquet(asset_id='sg', release='2026-09-23.1',
        official_url='https://overturemaps-us-west-2.s3.amazonaws.com/release/2026-09-23.1/theme=places/type=place/part-0.parquet',
        sha256=sha256(raw).hexdigest(), byte_size=len(raw), country_code='SG', region_bbox=(99, 1, 105, 6), synthetic=True)
    with pytest.raises(LocatorError, match='decode_limit'):
        select_local_records(asset, raw, bbox=(103.6, 1.2, 104, 1.5), max_decoded_bytes=1)
    with pytest.raises(LocatorError, match='scan_limit'):
        select_local_records(asset, raw, bbox=(99, 1, 105, 6), max_scanned=1)
    with pytest.raises(LocatorError, match='regional_scope'):
        select_local_records(asset, raw, bbox=(98, 1, 105, 6))


def test_unsupported_google_fixture_is_a_fixed_diagnostic_with_no_paid_fallback():
    from verdantrock_leads.lead_collection.provider_protocol import run_offline_query, OfflineProviderError
    with pytest.raises(OfflineProviderError) as caught:
        run_offline_query(query('google_places'), 'd6.sg.google.v1')
    assert caught.value.code == 'fixture_scope'


def test_locator_official_compressed_part_name_is_supported_but_globs_and_queries_are_denied():
    from verdantrock_leads.multi_source.overture_controlled.local_locator import VerifiedRegionalParquet
    from pydantic import ValidationError
    base = dict(asset_id='sg', release='2026-09-23.1', sha256='a' * 64,
                byte_size=12, country_code='SG', region_bbox=(103.6, 1.2, 104, 1.5), synthetic=True)
    prefix = 'https://overturemaps-us-west-2.s3.amazonaws.com/release/2026-09-23.1/theme=places/type=place/'
    assert VerifiedRegionalParquet(official_url=prefix+'part-00000-a1b2-c000.zstd.parquet', **base)
    for name in ['*.parquet', '../part-00000.parquet', 'part-0.parquet?token=secret', 'part-0.parquet#x']:
        with pytest.raises(ValidationError):
            VerifiedRegionalParquet(official_url=prefix+name, **base)
