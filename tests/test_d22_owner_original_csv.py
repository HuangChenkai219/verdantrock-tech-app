"""The real Owner CSV path requires the original bytes, not just receipt metadata."""

from hashlib import sha256
from contextlib import contextmanager

import pytest

from verdantrock_leads.lead_collection import acra_csv


@pytest.fixture
def original(tmp_path, monkeypatch):
    content = b'original bytes of an isolated test registration\n'
    registration = dict(acra_csv.registered_asset(), size=len(content), sha256=sha256(content).hexdigest())
    monkeypatch.setattr(acra_csv, 'registered_asset', lambda: registration)
    metadata = {key: registration[key] for key in ('dataset_id', 'source_url', 'source_version', 'license_url', 'downloaded_at')}
    metadata['classification'] = 'real_official_csv'
    payload = dict(synthetic=False, metadata=metadata, bytes=len(content), file_sha256=registration['sha256'])
    slot = tmp_path / 'owner-csv' / (registration['sha256'] + '.csv')
    slot.parent.mkdir()
    return tmp_path, slot, content, payload


def test_declared_asset_without_original_bytes_is_rejected(original):
    from verdantrock_leads.lead_collection.owner_csv import require_original_asset

    workspace, _, _, payload = original
    with pytest.raises(ValueError, match='owner_original_csv_unavailable'):
        require_original_asset(workspace, payload)


def test_only_original_exact_bytes_match_and_synthetic_needs_no_file(original):
    from verdantrock_leads.lead_collection.owner_csv import require_original_asset

    workspace, slot, content, payload = original
    slot.write_bytes(content)
    require_original_asset(workspace, payload)
    slot.write_bytes(b'x' + content[1:])
    with pytest.raises(ValueError, match='owner_original_csv_mismatch'):
        require_original_asset(workspace, payload)
    require_original_asset(workspace, {'synthetic': True})


def test_material_validation_still_requires_independent_registered_metadata(original):
    from verdantrock_leads.lead_collection.owner_csv import require_original_asset

    workspace, slot, content, payload = original
    slot.write_bytes(content)
    payload['metadata']['source_version'] = '2026-11-20'
    with pytest.raises(ValueError, match='csv_registered_metadata_mismatch'):
        require_original_asset(workspace, payload)


def test_explicit_local_original_path_does_not_need_a_staged_copy(original):
    from verdantrock_leads.lead_collection.owner_csv import require_original_asset

    workspace, slot, content, payload = original
    original_file = workspace / 'operator-original.csv'
    original_file.write_bytes(content)
    reference = slot.parent / 'original-path.txt'
    reference.write_text(str(original_file), encoding='utf-8')
    require_original_asset(workspace, payload)
    assert not slot.exists()
    reference.write_text(original_file.name, encoding='utf-8')
    with pytest.raises(ValueError, match='owner_original_csv_path_invalid'):
        require_original_asset(workspace, payload)


def test_final_owner_csv_ingress_requires_original_in_the_admission_guard(monkeypatch):
    from verdantrock_leads.lead_collection.business_ingress import BusinessIngress
    from verdantrock_leads.lead_collection.owner_csv import OwnerCsvReception

    target = object.__new__(BusinessIngress)
    target.source = object.__new__(OwnerCsvReception)

    @contextmanager
    def guard(*, verify_original=False):
        if verify_original:
            raise ValueError('owner_original_csv_unavailable')
        yield

    monkeypatch.setattr(target.source, 'admission_guard', guard)
    monkeypatch.setattr(target, '_persist', lambda *args, **kwargs: pytest.fail('target write was reached'))
    with pytest.raises(ValueError, match='owner_original_csv_unavailable'):
        target.persist(None, execution_id='run', plan_id='plan', actor='fixture', countries=['SG'])
