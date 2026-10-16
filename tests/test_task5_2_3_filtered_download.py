"""Offline Filtered Download protocol checks; no official enterprise API calls."""
import csv
from datetime import datetime, timezone
from io import StringIO

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from verdantrock_leads.b2b_sources.acra.adapter import rights_for
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.b2b_sources.acra.db import ACRACandidate, ACRAObservation
from verdantrock_leads.b2b_sources.acra.filtered_download import (
    FilteredDownloadOfflineAdapter, DownloadSafetyError)
from verdantrock_leads.b2b_sources.acra.service import ACRAService
from verdantrock_leads.models import ReviewItem

from test_task5_2_acra_service import setup_db


HEADERS = [
    'uen', 'entity_name', 'entity_type_description', 'entity_status_description',
    'registration_incorporation_date', 'primary_ssic_code', 'primary_ssic_description',
    'secondary_ssic_code', 'secondary_ssic_description',
]


def csv_bytes(*rows, headers=HEADERS):
    stream = StringIO(newline='')
    writer = csv.writer(stream)
    writer.writerow(headers)
    writer.writerows(rows)
    return stream.getvalue().encode('utf-8')


def synthetic_row(*, ssic='23951', uen='202612345A'):
    return [uen, 'SYNTHETIC CONCRETE PTE. LTD.', 'Local Company', 'Live Company',
            '2026-01-02', ssic, 'Manufacture of ready-mix concrete', '', '']


def adapter():
    return FilteredDownloadOfflineAdapter(load_acra('config'))


def test_preview_uses_provisional_dataset_columns_and_blocks_network():
    plan = adapter().preview()
    assert plan['network_ready'] is False and plan['network_requests'] == 0
    assert plan['initiate_url'] == (
        'https://api-open.data.gov.sg/v1/public/api/datasets/'
        'd_c0650f23e94c42e7a20921f4c5b75c24/initiate-download')
    assert plan['poll_url'].endswith('/d_c0650f23e94c42e7a20921f4c5b75c24/poll-download')
    assert plan['method'] == 'GET' and plan['body']['columnNames'] == HEADERS
    assert plan['body']['filters'] == [
        {'columnName': 'primary_ssic_code', 'type': 'EQ', 'value': '23951'},
        {'columnName': 'entity_type_description', 'type': 'EQ', 'value': 'Local Company'},
    ]
    assert plan['max_download_bytes'] == 2097152 and plan['max_rows'] == 10
    assert plan['server_projection_confirmed'] is False
    assert plan['server_filter_semantics_confirmed'] is False


def test_projected_csv_is_bounded_and_reuses_registry_validation_in_memory():
    content = csv_bytes(synthetic_row())
    records, stats = adapter().validate_csv_chunks(
        (content[:19], content[19:]), observed_at=datetime(2026, 10, 13, tzinfo=timezone.utc))
    assert len(records) == 1 and stats['returned'] == 1
    assert records[0].synthetic is True and records[0].primary_ssic_code == '23951'
    assert records[0].registration_number == '202612345A'
    assert set(records[0].facts) == {'company_name'}
    assert records[0].registered_address is None and 'phone' not in records[0].facts


def test_extra_personal_column_rejected_before_reading_next_chunk():
    sent = []
    def chunks():
        sent.append('header')
        yield csv_bytes(headers=HEADERS + ['street_name'])
        sent.append('body')
        yield b'PRIVATE ADDRESS MUST NOT BE CONSUMED\n'
    with pytest.raises(DownloadSafetyError, match='unsafe_projection'):
        adapter().validate_csv_chunks(chunks(), observed_at=datetime.now(timezone.utc))
    assert sent == ['header']


@pytest.mark.parametrize('payload,code', [
    (lambda: csv_bytes(synthetic_row(ssic='99999')), 'filter_unverified'),
    (lambda: csv_bytes(*[synthetic_row(uen=f'2026123{i:02d}A') for i in range(11)]), 'row_limit'),
    (lambda: csv_bytes(synthetic_row()) + b'X' * 2097152, 'byte_limit'),
    (lambda: b'\xff' + csv_bytes(synthetic_row()), 'invalid_utf8'),
])
def test_filtered_download_rejects_bad_or_oversized_stream(payload, code):
    with pytest.raises(DownloadSafetyError, match=code):
        adapter().validate_csv_chunks([payload()], observed_at=datetime.now(timezone.utc))


def test_personal_entity_is_excluded_by_existing_registry_rule():
    row = synthetic_row()
    row[2] = 'Sole Proprietorship/ Partnership'
    records, stats = adapter().validate_csv_chunks([csv_bytes(row)],
        observed_at=datetime.now(timezone.utc))
    assert records == [] and stats['personal_scope_excluded'] == 1


def test_known_full_shard_length_fails_before_any_streaming():
    offline = adapter()
    with pytest.raises(DownloadSafetyError, match='byte_limit'):
        offline.check_content_length(43_600_000)
    offline.check_content_length(None)


def test_synthetic_projected_record_uses_existing_uen_dedupe_and_review_queue(tmp_path):
    engine, config, _ = setup_db(tmp_path)
    records, _ = FilteredDownloadOfflineAdapter(config).validate_csv_chunks(
        [csv_bytes(synthetic_row())], observed_at=datetime.now(timezone.utc))
    with Session(engine) as session, session.begin():
        service = ACRAService(session, config, allow_synthetic=True)
        grant = rights_for(config, config.dataset('C').dataset_id)
        first = service.stage(records[0], grant, run_id=None)
        second = service.stage(records[0], grant, run_id=None)
        assert first['duplicate'] is False and second['duplicate'] is True
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(ACRACandidate)) == 1
        assert session.scalar(select(func.count()).select_from(ACRAObservation)) == 1
        assert session.scalar(select(func.count()).select_from(ReviewItem)) == 1
    engine.dispose()
