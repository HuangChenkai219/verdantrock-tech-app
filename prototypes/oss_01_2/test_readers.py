"""Offline prototype acceptance; never calls Worker or a business store."""
from pathlib import Path
import pytest
import readers

FIXTURE = Path('src/verdantrock_leads/lead_collection/offline_fixtures/sg_overture.parquet')
BBOX = (103.7, 1.2, 103.9, 1.5)

def test_existing_fixture_agrees_with_original_local_locator():
    expected = readers.original_local(FIXTURE, BBOX)
    actual = readers.arrow_read(FIXTURE, BBOX)
    assert expected == actual
    assert [r['id'] for r in actual] == ['d6-synthetic-overture-1']

@pytest.mark.parametrize('bbox', [(103.8,1.35,103.8,1.35), (99,1,105,6), (101,2,102,3)])
def test_inclusive_boundary_empty_and_all(bbox):
    assert readers.original_local(FIXTURE,bbox) == readers.arrow_read(FIXTURE,bbox)

def test_row_cap_is_rejection_not_silent_truncation():
    with pytest.raises(ValueError,match='record_limit'):
        readers.arrow_read(FIXTURE,(99,1,105,6),limit=1)

def test_decode_cap_rejects():
    with pytest.raises(ValueError,match='decode_limit'):
        readers.arrow_read(FIXTURE,BBOX,max_decoded_bytes=0)

@pytest.mark.parametrize('path',['https://example.invalid/a.parquet','s3://bucket/a.parquet','../outside.parquet'])
def test_remote_and_escape_rejected(path):
    with pytest.raises(ValueError): readers.safe_path(path)

def test_production_database_and_symlink_are_not_inputs(tmp_path):
    with pytest.raises(ValueError): readers.safe_path('data/worker.sqlite')
    fake=tmp_path/'test.parquet'; fake.write_bytes(b'PAR1')
    with pytest.raises(ValueError): readers.safe_path(fake)

def test_no_network_or_database_guard():
    import socket,sqlite3
    readers.offline_guard()
    with pytest.raises(RuntimeError,match='offline_guard'):socket.getaddrinfo('example.invalid',443)
    with pytest.raises(RuntimeError,match='offline_guard'):sqlite3.connect(':memory:')

@pytest.mark.parametrize('path',[
    r'\\server\share\fake.parquet','//server/share/fake.parquet',
    r'\\?\C:\fake.parquet',r'\??\C:\fake.parquet',
    r'C:fake.parquet',r'\root-relative.parquet'])
def test_windows_network_device_paths_rejected_before_resolution(path):
    from unittest.mock import patch
    # Never touch a real UNC path: any attempted resolve fails this test first.
    with patch.object(Path,'resolve',side_effect=AssertionError('filesystem_before_scope')):
        with pytest.raises(ValueError,match='local_parquet_only'):
            readers.safe_path(path)

def test_integrity_audit_allows_only_reviewed_document_outputs():
    from final_audit import unexpected_changes
    assert unexpected_changes(['docs/coverage/BACKEND_UI_GAPS.md','docs/coverage/check-result.json'])==[]
    assert unexpected_changes(['src/verdantrock_leads/worker/service.py'])==['src/verdantrock_leads/worker/service.py']
