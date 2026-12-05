"""ACRA C observation identities, distinct from official releases and old hashes."""
from datetime import datetime, timezone
from decimal import Decimal
from enum import StrEnum
from hashlib import sha256
import json
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from .filtered_transport import DATASET_ID, _strict_json, download_body


MODE = 'acra_c_observed_v1'
REVISION = 'acra-c-exact-json-v1'
COLUMNS = tuple(download_body(live_company_only=True)['columnNames'])


class VersionConfidence(StrEnum):
    OFFICIAL = 'official_version'
    OBSERVED = 'observed_metadata_stable'
    CONTENT = 'content_snapshot_only'
    UNAVAILABLE = 'unavailable'

    @property
    def permits_candidate(self):
        return self in {self.OFFICIAL, self.OBSERVED}


def canonical(value):
    if type(value) in {int, Decimal}:
        number = Decimal(value)
        if not number.is_finite():
            raise ValueError('metadata_nonfinite')
        sign, digits, exponent = number.as_tuple()
        if not any(digits):
            return '0'
        coefficient = ''.join(map(str, digits))
        trimmed = coefficient.rstrip('0')
        exponent += len(coefficient) - len(trimmed)
        return ('-' if sign else '') + trimmed + (f'e{exponent}' if exponent else '')
    if isinstance(value, list):
        return '[' + ','.join(map(canonical, value)) + ']'
    if isinstance(value, dict):
        return '{' + ','.join(canonical(key) + ':' + canonical(value[key]) for key in sorted(value)) + '}'
    if value is None or type(value) in {str, bool}:
        return json.dumps(value, ensure_ascii=False)
    raise ValueError('metadata_number_format')


def digest(value):
    return sha256(canonical(value).encode('utf-8')).hexdigest()


def utc_time(value):
    if not isinstance(value, str):
        raise ValueError('metadata_update_time')
    # datetime truncates excess decimal digits. Preserve exact observable time
    # by rejecting a precision not supported by the persisted UTC type.
    import re
    if not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)', value):
        raise ValueError('metadata_update_time')
    try:
        return datetime.fromisoformat(value).astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError):
        raise ValueError('metadata_update_time') from None


def observe(raw, *, profile=None, dataset=None):
    from ...worker.acra_metadata import fingerprint_metadata

    payload = _strict_json(raw, parse_float=Decimal)
    proof = fingerprint_metadata(raw, list(profile.columns if profile else COLUMNS),
                                 payload=payload, digest=digest, profile=profile, dataset=dataset)
    data = payload['data']
    updated = utc_time(data.get('lastUpdatedAt'))
    normalized = {**data, 'lastUpdatedAt': updated}
    # Preserve every unknown property, including the outer envelope. A change
    # in an unclassified attribute cannot be silently discarded.
    revision = 'acra-collection-exact-json-v1' if profile or dataset else REVISION
    proof.update(last_updated_utc=updated, schema_revision=revision,
                 release_observation_sha256=digest({'revision': revision, 'response': {**payload, 'data': normalized}}))
    return proof


def compare_observations(before, after):
    groups = (
        ('dataset_identity_changed', ('dataset_id', 'dataset_name', 'format')),
        ('dataset_manager_changed', ('managed_by',)),
        ('release_time_changed', ('last_updated_utc',)),
        ('projection_changed', ('projected_schema_sha256',)),
        ('full_schema_changed', ('full_source_schema_sha256',)),
        ('release_properties_changed', ('release_observation_sha256',)),
    )
    for reason, fields in groups:
        if any(before[key] != after[key] for key in fields):
            return reason
    return 'identical' if before['raw_metadata_sha256'] == after['raw_metadata_sha256'] else 'serialization_only'


class ObservedSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True, extra='forbid')

    snapshot_id: UUID
    schema_revision: Literal['acra-c-exact-json-v1'] = REVISION
    version_confidence: Literal[VersionConfidence.OBSERVED] = VersionConfidence.OBSERVED
    official_dataset_version: str | int | None = None
    dataset_id: Literal[DATASET_ID] = DATASET_ID
    last_updated_at: str
    last_updated_utc: str
    metadata_before_sha256: str
    metadata_after_sha256: str
    release_observation_sha256: str
    full_schema_sha256: str
    projection_schema_sha256: str
    csv_sha256: str
    csv_size_bytes: int = Field(gt=0, le=2097152)
    downloaded_at: str
    row_count: int = Field(ge=0, le=20)
    execution_id: UUID
    operation_id: UUID
    plan_id: UUID
    file_call_id: UUID
    usage_id: int
    owner_scope_sha256: str
    worker_scope_sha256: str
    rights_grant_revision: str
    evidence_expiry_at: str


class CollectionObservedSnapshot(ObservedSnapshot):
    """Isolated collection-mode receipt with explicit scope provenance."""
    schema_revision: Literal['acra-collection-exact-json-v1'] = 'acra-collection-exact-json-v1'
    dataset_id: str = Field(pattern=r'^d_[a-f0-9]{32}$')
    shard: str
    batch_id: UUID
    code: str = Field(pattern=r'^[0-9]{5}$')
    side: Literal['primary', 'secondary']


class WideProjectionSnapshot(ObservedSnapshot):
    schema_revision: Literal['acra-collection-wide-csv-v1'] = 'acra-collection-wide-csv-v1'
    dataset_id: str = Field(pattern=r'^d_[a-f0-9]{32}$')
    shard: str
    batch_id: UUID
    csv_size_bytes: int = Field(gt=0, le=64 * 1024 * 1024)
    row_count: int = Field(ge=0, le=5_000)
