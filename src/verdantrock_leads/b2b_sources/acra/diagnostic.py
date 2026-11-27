"""One authorized C/23951 search. Enterprise data is validated only in memory."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from time import monotonic
from typing import Literal
from uuid import uuid4

from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..adapter import field_allowed
from .adapter import ACRAAdapter, ACRAError, rights_for
from .config import ACRAConfig
from .db import ACRACall, ACRARun
from .models import DatasetSchema
from .service import Authorization, config_hash, now
from .transport import BoundedClient

DATASET_ID = 'd_c0650f23e94c42e7a20921f4c5b75c24'
# Pinned to the previous authorized metadata and query. No guessed fallback.
FIELD_IDS = {
    'uen': 'c_322p00t869opgquhk4es1e16t',
    'company_name': 'c_6teomwettcmj27g70qaoq0srp',
    'entity_type': 'c_crjobozp0qz4yl77zs7zqt3l0',
    'registration_status': 'c_1yr6lbxgepj56ioj2hbmb6rxn',
    'incorporation_date': 'c_4i4rsvlzwpshzto7u5zdibind',
    'primary_ssic_code': 'c_7t001n9rq4ae7j4jg7a6mr8eq',
    'primary_ssic_description': 'c_ahn670c1he79spam4ldmovx54',
    'secondary_ssic_code': 'c_nbmsl7mvhhluozkg8faylzxg',
    'secondary_ssic_description': 'c_ah4a3pjnq5n589o9em5mmlk8t',
}


class DiagnosticAuthorization(Authorization):
    """Separate immutable request scope; old three-call authorization is invalid."""
    scope: Literal['task5_2_1_single_primary_diagnostic'] = 'task5_2_1_single_primary_diagnostic'
    maximum_requests: Literal[1] = 1
    maximum_records: Literal[1] = 1
    request_hash: str = Field(pattern=r'^[a-f0-9]{64}$')
    enterprise_persistence: Literal[False] = False


class NoSortDiagnosticAuthorization(DiagnosticAuthorization):
    """Task 5.2.2 scope cannot reuse a Task 5.2.1 authorization."""
    scope: Literal['task5_2_2_single_primary_no_sort'] = 'task5_2_2_single_primary_no_sort'


def diagnostic_plan(config: ACRAConfig, schema: DatasetSchema, *, sort_enabled: bool=True) -> dict:
    """Offline fixed plan. Never discover metadata or change query field order."""
    if (schema.dataset_id != DATASET_ID or schema.columns != FIELD_IDS
            or list(schema.columns) != list(FIELD_IDS)
            or config.dataset('C').dataset_id != DATASET_ID
            or config.pilot.code != '23951' or config.ssic_version != '2025'):
        raise ValueError('diagnostic_scope_invalid')
    params = ACRAAdapter(config).search_parameters(schema, side='primary', code='23951', limit=1,
                                                  offset=0, sort_enabled=sort_enabled)
    request = dict(method='GET', endpoint='https://data.gov.sg/api/action/datastore_search', parameters=params)
    digest = sha256(json.dumps(request, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    base_hash = config_hash(config)
    scoped_hash = (base_hash if sort_enabled else sha256(json.dumps({
        'base_config_hash': base_hash, 'diagnostic_scope': 'task5_2_2_single_primary_no_sort',
        'sort_enabled': False}, sort_keys=True, separators=(',', ':')).encode()).hexdigest())
    return dict(mode='single_request_diagnostic', config_hash=scoped_hash, request_hash=digest,
                **request, maximum_requests=1, maximum_records=1, automatic_pagination=False,
                retries=0, enterprise_persistence=False, metadata_requests=0,
                schema_evidence='previous_authorized_metadata; datastore compatibility unconfirmed')


def execute_diagnostic(engine, config: ACRAConfig, schema: DatasetSchema,
                       authorization: DiagnosticAuthorization, *, session=None, credential=None,
                       sort_enabled: bool=True) -> dict:
    """Claim once, GET once, persist aggregate diagnostics only. No staging call."""
    from ...multi_source.types import ProviderError,legacy_network_client
    if legacy_network_client(session):raise ProviderError('worker_execution_required')
    plan = diagnostic_plan(config, schema, sort_enabled=sort_enabled)
    grant = rights_for(config, DATASET_ID)
    if not all(getattr(grant, field) == 'permitted' for field in ('commercial_internal', 'b2b_prospecting', 'retention')):
        raise ValueError('diagnostic_rights_denied')
    # Revalidate even when callers mutate a Pydantic instance or supply a legacy authorization.
    authorization_type = DiagnosticAuthorization if sort_enabled else NoSortDiagnosticAuthorization
    authorization = authorization_type.model_validate(authorization.model_dump(mode='json'))
    if (authorization.config_hash != plan['config_hash'] or authorization.request_hash != plan['request_hash']
            or authorization.issued_at > datetime.now(timezone.utc) or not authorization.actor.strip()):
        raise ValueError('authorization_scope_invalid')
    run_id = str(uuid4()); started = monotonic()
    try:
        with Session(engine) as s, s.begin():
            if s.scalar(select(ACRARun.id).where(ACRARun.authorization_id == authorization.authorization_id)):
                raise ValueError('authorization_already_claimed')
            s.add(ACRARun(id=run_id, authorization_id=authorization.authorization_id,
                         authorization_json=authorization.model_dump_json(), plan_json=json.dumps(plan),
                         status='claimed', started_at=now(), statistics_json='{}'))
    except IntegrityError:
        raise ValueError('authorization_already_claimed') from None

    def reserve(operation, dataset_id, params):
        if operation != 'search' or dataset_id != DATASET_ID or params != plan['parameters']:
            raise ACRAError('dataset_scope')
        with Session(engine) as s, s.begin():
            if s.scalar(select(func.count()).select_from(ACRACall).where(ACRACall.run_id == run_id)):
                raise ACRAError('request_limit')
            ticket = str(uuid4())
            s.add(ACRACall(id=ticket, run_id=run_id, sequence=1, operation='search', dataset_id=dataset_id,
                           parameters_json=json.dumps(params), status='reserved', started_at=now(), response_bytes=0))
            return ticket

    def finish(ticket, code, status, size):
        with Session(engine) as s, s.begin():
            call = s.get(ACRACall, ticket)
            call.status = code; call.http_status = status; call.response_bytes = size; call.ended_at = now()

    client = BoundedClient(config, reserve=reserve, finish=finish, session=session, credential=credential)
    result = dict(run_id=run_id, authorization_id=authorization.authorization_id,
                  status='failed', actual_requests=0, http_status=None, error_code=None,
                  search_connectivity_passed=False, returned_records=None, valid_permitted_records=None,
                  has_more=None, stored_enterprise_records=0, cost_estimate_usd='0', mode=plan['mode'])
    try:
        payload = client.get('search', DATASET_ID, params=plan['parameters'])
        records, stats = ACRAAdapter(config).parse_page(payload, schema, side='primary', code='23951',
            limit=1, offset=0, observed_at=datetime.now(timezone.utc))
        allowed_columns = set(schema.columns.values()) | {'_id'}
        if (any(field['id'] not in allowed_columns for field in payload['result']['fields'])
                or any(not isinstance(row, dict) or set(row) - allowed_columns for row in payload['result']['records'])):
            raise ACRAError('schema_changed')
        if stats['invalid']:
            raise ACRAError('response_format')
        permitted = sum(field_allowed(record, grant, 'company_name', 'crm') for record in records)
        if permitted != len(records):
            raise ValueError('diagnostic_rights_denied')
        result.update(status='validated_search_response', search_connectivity_passed=True,
                      returned_records=stats['returned'], valid_permitted_records=permitted,
                      has_more=stats['has_more'], personal_scope_excluded=stats['personal_scope_excluded'],
                      inactive_excluded=stats['inactive_excluded'], invalid_records=stats['invalid'])
        # Only counts leave this scope. No names, UENs, descriptions, DTOs or URLs.
        del payload, records
    except ACRAError as error:
        result['error_code'] = error.code
        if error.diagnostics is not None:
            result['error_diagnostics'] = error.diagnostics
    except KeyboardInterrupt:
        result.update(status='cancelled', error_code='cancelled')
    except Exception:
        result['error_code'] = 'internal_error'
    result.update(actual_requests=client.requests, http_status=client.http_statuses[-1] if client.http_statuses else None,
                  response_bytes=client.received_bytes, duration_seconds=round(monotonic() - started, 3))
    with Session(engine) as s, s.begin():
        run = s.get(ACRARun, run_id)
        run.status = result['status']; run.error_code = result['error_code']; run.ended_at = now()
        run.statistics_json = json.dumps(result)
    return result
