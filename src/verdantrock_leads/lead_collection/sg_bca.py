"""Bounded BCA directory query and evidence projection for a future authorized Worker."""

from dataclasses import dataclass
from datetime import date, datetime
import json
import re

from ..b2b_sources.acra.adapter import valid_uen
from .acra_datastore_schema import official_base_schema


DATASET_ID = 'd_dcda79be4aded5f9e769b8e23ff69b47'
ENDPOINT = 'https://data.gov.sg/api/action/datastore_search'
FIELDS = ('uen_no', 'workhead', 'grade', 'expiry_date')
MAXIMUM_RECORDS = 10
MAXIMUM_RESPONSE_BYTES = 262144


@dataclass(frozen=True)
class ContractorRegistration:
    uen_no: str
    workhead: str
    grade: str
    expiry_date: date


@dataclass(frozen=True)
class DirectoryPage:
    records: tuple[ContractorRegistration, ...]
    possibly_truncated: bool


def _require_uen(uen):
    if type(uen) is not str or not uen.isascii() or not valid_uen(uen):
        raise ValueError('bca_invalid_uen')


def request_plan(uen: str) -> dict:
    """Prepare one exact lookup without granting execution rights."""
    _require_uen(uen)
    return dict(method='GET', endpoint=ENDPOINT, parameters=dict(
        resource_id=DATASET_ID, limit=MAXIMUM_RECORDS, offset=0, fields=','.join(FIELDS),
        filters=json.dumps({'uen_no': uen}, separators=(',', ':'))),
        maximum_requests=1, maximum_records=MAXIMUM_RECORDS, maximum_response_bytes=MAXIMUM_RESPONSE_BYTES,
        retries=0, redirects=False, pagination=False, can_execute=False)


def _unique_object(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError('bca_invalid_response')
    return value


def _reject_constant(_):
    raise ValueError('bca_invalid_response')


def validate_response(raw: bytes, *, uen: str) -> DirectoryPage:
    """Return dated directory observations, without retaining response metadata."""
    _require_uen(uen)
    if type(raw) is not bytes or not 0 < len(raw) <= MAXIMUM_RESPONSE_BYTES:
        raise ValueError('bca_response_limit')
    try:
        value = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    except (UnicodeError, ValueError, RecursionError):
        raise ValueError('bca_invalid_response') from None
    if not official_base_schema(value) or value['success'] is not True:
        raise ValueError('bca_invalid_response')
    result = value['result']
    records = result['records']
    if result['resource_id'] != DATASET_ID or len(records) > MAXIMUM_RECORDS:
        raise ValueError('bca_response_scope')
    field_names = [descriptor.get('id') for descriptor in result['fields']]
    columns = set(FIELDS)
    if any(type(name) is not str for name in field_names):
        raise ValueError('bca_response_fields')
    returned = set(field_names)
    if len(field_names) != len(returned) or returned - {'_id'} != columns:
        raise ValueError('bca_response_fields')
    limit = result.get('limit', MAXIMUM_RECORDS)
    total = result.get('total')
    if (not len(records) <= limit <= MAXIMUM_RECORDS or ('offset' in result and
            (type(result['offset']) is not int or result['offset'] != 0)) or
            (total is not None and total < len(records))):
        raise ValueError('bca_response_scope')

    projected = []
    seen = set()
    for row in records:
        if set(row) - {'_id'} != columns or ('_id' in row and ('_id' not in returned or type(row['_id']) is not int)):
            raise ValueError('bca_response_fields')
        if row['uen_no'] != uen:
            raise ValueError('bca_response_scope')
        workhead, grade, expiry = (row[key] for key in ('workhead', 'grade', 'expiry_date'))
        if (type(workhead) is not str or not re.fullmatch(r'[A-Z]{2}[0-9]{2}[A-Z]?', workhead)
                or type(grade) is not str or not re.fullmatch(r'(?:[A-Z][0-9]|Single Grade)', grade)
                or type(expiry) is not str or not re.fullmatch(r'[0-9]{2}/[0-9]{2}/[0-9]{4}', expiry)):
            raise ValueError('bca_record_format')
        try:
            expiry_date = datetime.strptime(expiry, '%d/%m/%Y').date()
        except ValueError:
            raise ValueError('bca_record_format') from None
        observation = ContractorRegistration(uen, workhead, grade, expiry_date)
        if observation in seen:
            raise ValueError('bca_duplicate_record')
        seen.add(observation)
        projected.append(observation)
    # A bounded directory page cannot attest live registration or full history.
    return DirectoryPage(tuple(projected), len(records) == limit or (total is not None and total > len(records)))
