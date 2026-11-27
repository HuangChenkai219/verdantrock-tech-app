"""A separate one-shot B Metadata diagnostic. No database or download operations."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field

from ..models import SafeModel
from .adapter import ACRAError, parse_metadata
from .filtered_download import CANDIDATE_COLUMNS
from .filtered_transport import FilteredDownloadClient, FilteredDownloadError
from .network_environment import environment_snapshot, network_permission

DATASET = 'd_3a3807c023c61ddfba947dc069eb53f2'
ENDPOINT = f'https://api-production.data.gov.sg/v2/public/api/datasets/{DATASET}/metadata'


class MetadataAuthorization(SafeModel):
    kind: Literal['acra_metadata_network_diagnostic_v1']
    authorization_id: str = Field(pattern=r'^acra_network_task5_2_(?:10|11)_[a-f0-9-]{36}$')
    execution_id: UUID
    operation_id: UUID
    request_id: UUID
    dataset_id: Literal['d_3a3807c023c61ddfba947dc069eb53f2']
    maximum_requests: Literal[1] = 1
    issued_at: datetime
    valid_until: datetime
    reference: str = Field(min_length=15, max_length=1000, repr=False)


def metadata_plan() -> dict:
    return dict(method='GET', endpoint=ENDPOINT, dataset_id=DATASET, operation='metadata',
        maximum_requests=1, maximum_response_bytes=65536, connect_timeout_seconds=10,
        read_timeout_seconds=20, tls_validation=True, retries=0, redirects=False,
        initiate_requests=0, poll_requests=0, csv_downloads=0, enterprise_persistence=False)


def new_authorization(*, reference: str, task: Literal['5_2_10', '5_2_11'] = '5_2_10') -> MetadataAuthorization:
    current = datetime.now(timezone.utc)
    return MetadataAuthorization(kind='acra_metadata_network_diagnostic_v1',
        authorization_id=f'acra_network_task{task}_' + str(uuid4()),
        execution_id=uuid4(), operation_id=uuid4(), request_id=uuid4(), dataset_id=DATASET,
        issued_at=current, valid_until=current + timedelta(hours=24), reference=reference)


def validate_authorization(value) -> MetadataAuthorization:
    try:
        grant = MetadataAuthorization.model_validate(value.model_dump(mode='json')
            if isinstance(value, MetadataAuthorization) else value)
        current = datetime.now(timezone.utc)
        if (grant.issued_at.tzinfo is None or grant.valid_until.tzinfo is None
                or not grant.issued_at <= current < grant.valid_until
                or grant.valid_until - grant.issued_at > timedelta(hours=24)):
            raise ValueError
        return grant
    except (TypeError, ValueError):
        raise ValueError('metadata_authorization_scope') from None


def _write(path: Path, value: dict, *, exclusive: bool = False) -> None:
    text = json.dumps(value, ensure_ascii=False, indent=2)
    if exclusive:
        with path.open('x', encoding='utf-8') as output:
            output.write(text)
            output.flush()
            os.fsync(output.fileno())
    else:
        temporary = path.with_name(path.name + '.' + str(uuid4()) + '.tmp')
        with temporary.open('x', encoding='utf-8') as output:
            output.write(text)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)


def metadata_evidence(payload: dict) -> dict:
    """Reuse the current parser and retain only the nine approved schema fields."""
    try:
        schema = parse_metadata(payload, DATASET)
        data = payload['data']
        if (type(payload.get('code')) is not int or payload['code'] != 0 or payload.get('errorMsg')
                or data['name'] != "ACRA Information on Corporate Entities ('B')"
                or data.get('format', '').casefold() != 'csv'
                or schema.release_at is None or set(schema.columns) != set(CANDIDATE_COLUMNS)):
            raise ValueError
        fields = {}
        for field, identity in schema.columns.items():
            mapping = data['columnMetadata']['metaMapping'][identity]
            if mapping.get('name') != CANDIDATE_COLUMNS[field]:
                raise ValueError
            dtype = mapping.get('dataType')
            dtype = (dtype if type(dtype) is int and 0 <= dtype <= 100 else
                dtype.casefold() if isinstance(dtype, str) and dtype.casefold() in
                {'text', 'date', 'datetime', 'number', 'integer', 'string', 'boolean'} else None)
            if dtype == 'boolean':
                raise ValueError
            fields[field] = dict(metadata_id=identity, column_name=CANDIDATE_COLUMNS[field], data_type=dtype)
        return dict(dataset_id=DATASET, source_version=schema.release_at.isoformat(),
            necessary_field_count=9, fields=fields, source_provider='data.gov.sg/ACRA',
            source_url='https://data.gov.sg/datasets/' + DATASET + '/view')
    except (ACRAError, KeyError, AttributeError, TypeError, ValueError):
        raise FilteredDownloadError('metadata_schema') from None


def execute_metadata_diagnostic(authorization, directory: str | Path, *, session=None,
        synthetic: bool = False, explicitly_authorized_environment: bool = False,
        environ=None) -> dict:
    """Network policy gate, exclusive claim, durable reservation, exactly one attempt."""
    from ...multi_source.types import ProviderError,legacy_network_client
    if legacy_network_client(session):raise ProviderError('worker_execution_required')
    auth = validate_authorization(authorization)
    if (session is not None or environ is not None) and not synthetic:
        raise ValueError('injected_transport_requires_test_mode')
    if synthetic and session is None:
        raise ValueError('synthetic_transport_required')
    identity = dict(authorization_id=auth.authorization_id, execution_id=str(auth.execution_id),
                    operation_id=str(auth.operation_id), request_id=str(auth.request_id),
                    operation='metadata', stage='metadata_diagnostic')
    result = dict(**identity, synthetic=synthetic, status='failed', actual_requests=0,
        http_status=None, response_bytes=0, metadata_connectivity_passed=False,
        returned_enterprises=None, stored_enterprises=0, evidence=None, diagnostic=None,
        error_code=None, cost_estimate_usd='0')
    permission = network_permission(environ, explicitly_authorized=explicitly_authorized_environment)
    if permission != 'explicitly_authorized':
        result.update(status='blocked_environment' if permission == 'prohibited' else
            'environment_permission_unconfirmed', error_code='network_environment_prohibited'
            if permission == 'prohibited' else 'network_environment_unconfirmed')
        return result
    if not synthetic:
        environment = environment_snapshot()
        # Existing transport deliberately has trust_env=False. Never silently
        # bypass a configured proxy or private CA requirement in this diagnostic.
        if (not environment['certifi_file_exists'] or
            any(v for k, v in environment['proxy_environment_present'].items() if k.casefold() != 'no_proxy') or
            any(v['present'] for v in environment['ca_environment'].values())):
            result.update(status='blocked_environment', error_code='proxy_or_ca_policy_requires_review')
            return result
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    try:
        _write(root / 'claimed.json', dict(**identity, claimed_at=datetime.now(timezone.utc).isoformat()), exclusive=True)
    except FileExistsError:
        raise ValueError('metadata_trial_already_claimed') from None
    _write(root / 'authorization.json', auth.model_dump(mode='json'), exclusive=True)
    _write(root / 'execution.json', dict(**identity, plan=metadata_plan(), synthetic=synthetic), exclusive=True)

    def reserve(operation, parameters):
        if operation != 'metadata' or parameters or (root / 'call.json').exists():
            raise FilteredDownloadError('request_limit')
        receipt = dict(**identity, status='reserved', http_status=None, response_bytes=0,
            started_at=datetime.now(timezone.utc).isoformat(), synthetic=synthetic)
        _write(root / 'call.json', receipt, exclusive=True)
        return str(auth.request_id)

    def finish(ticket, **values):
        receipt = json.loads((root / 'call.json').read_text(encoding='utf-8'))
        if ticket != receipt['request_id']:
            raise ValueError('request_receipt_mismatch')
        receipt.update(values, ended_at=datetime.now(timezone.utc).isoformat())
        _write(root / 'call.json', receipt)

    client = FilteredDownloadClient(reserve=reserve, finish=finish, session=session,
                                   dataset_id=DATASET, maximum_requests=1)
    try:
        payload = client.metadata()
        result.update(evidence=metadata_evidence(payload), status='metadata_validated',
                      metadata_connectivity_passed=True)
    except FilteredDownloadError as error:
        result.update(error_code=error.code, diagnostic=error.diagnostic)
    except KeyboardInterrupt:
        result.update(status='cancelled', error_code='cancelled')
    finally:
        if session is None:
            client.session.close()
    if (root / 'call.json').exists():
        receipt = json.loads((root / 'call.json').read_text(encoding='utf-8'))
        result.update(actual_requests=1, http_status=receipt['http_status'],
            response_bytes=receipt['response_bytes'], elapsed_seconds=receipt['elapsed_seconds'])
    _write(root / 'result.json', result, exclusive=True)
    return result
