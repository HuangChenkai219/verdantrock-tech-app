"""Allowlisted CKAN/data.gov.sg diagnostics. Raw messages never leave memory.

An HTTP conflict alone is not evidence of an invalid field, key or index state.
Unknown strings, arbitrary object keys, data and headers are deliberately omitted.
"""
from __future__ import annotations

import json
from typing import Any

MAX_ERROR_BYTES = 8192
FIELD_PATHS = frozenset({'resource_id', 'fields', 'filters', 'sort', 'limit', 'offset', 'q'})
TYPE_CATEGORIES = {
    'Validation Error': 'request_parameters',
    'Authorization Error': 'access_denied',
    'Not Found Error': 'not_found',
    'Search Error': 'query_error',
}
# Exact short messages only. This is a projection to fixed explanations, not a
# regex scrubber which could accidentally retain names, addresses or credentials.
MESSAGE_REASONS = {
    'invalid fields': 'invalid_fields',
    'invalid field name': 'invalid_fields',
    'invalid column name': 'invalid_fields',
    'contains invalid column name': 'invalid_fields',
    'invalid filters': 'invalid_filters',
    'invalid sort': 'invalid_sort',
    'invalid json': 'invalid_json',
    'access denied': 'access_denied',
    'rate limit exceeded': 'rate_limit_exceeded',
    'not found': 'not_found',
}
REASONS = {
    'invalid_fields': ('request_parameters', 'Server reported invalid field selection.'),
    'invalid_filters': ('request_parameters', 'Server reported invalid filters.'),
    'invalid_sort': ('request_parameters', 'Server reported invalid sorting.'),
    'invalid_json': ('request_parameters', 'Server reported invalid JSON.'),
    'access_denied': ('access_denied', 'Server reported access denied.'),
    'rate_limit_exceeded': ('quota', 'Server reported a rate limit.'),
    'not_found': ('not_found', 'Server reported not found; the affected resource is unconfirmed.'),
}
SUGGESTIONS = {
    'request_parameters': 'Compare flagged parameters with the documented schema and actual datastore field IDs/types; do not retry without new authorization.',
    'access_denied': 'Check documented access requirements and optional data.gov.sg key restrictions; this does not establish an invalid key.',
    'quota': 'Check the official quota and wait; no automatic retry or quota increase is permitted.',
    'not_found': 'Verify the configured dataset and query service availability with official evidence.',
    'query_error': 'Obtain official query-service evidence; a query error does not establish an index or server state.',
    'unknown': 'No reliable cause identified. Obtain a bounded error response or an official explanation before changing parameters.',
}
BODY_STATES = frozenset({'parsed', 'empty', 'non_json', 'invalid_json', 'invalid_encoding',
                         'too_large', 'read_timeout', 'read_error', 'not_captured',
                         'unrecognized_structure'})


def safe_diagnostics(value: Any) -> dict:
    """Revalidate before CLI/JSON persistence; accept only fixed, non-personal values."""
    data = value if isinstance(value, dict) else {}
    if data.get('diagnostic_kind') == 'network_transport':
        from .network_errors import safe_network_diagnostics
        return safe_network_diagnostics(data)
    status = data.get('http_status')
    status = status if type(status) is int and 100 <= status <= 599 else None
    api_code = data.get('api_error_code')
    api_code = api_code if type(api_code) is int and 0 <= api_code <= 2147483647 else None
    error_type = data.get('api_error_type')
    error_type = error_type if isinstance(error_type, str) and error_type in TYPE_CATEGORIES else 'unknown'
    reason = data.get('reason')
    reason = reason if isinstance(reason, str) and reason in REASONS else 'unknown'
    category = (REASONS[reason][0] if reason != 'unknown' else TYPE_CATEGORIES.get(error_type)
                or ('quota' if status == 429 else 'access_denied' if status in {401, 403} else 'unknown'))
    kind = data.get('response_kind')
    kind = kind if isinstance(kind, str) and kind in {'ckan_error', 'data_gov_error'} else 'unknown'
    state = data.get('body_state')
    state = state if isinstance(state, str) and state in BODY_STATES else 'not_captured'
    fields = data.get('field_paths')
    fields = sorted({f for f in fields[:8] if isinstance(f, str) and f in FIELD_PATHS}) if isinstance(fields, list) else []
    return dict(http_status=status, api_error_code=api_code, api_error_type=error_type,
                category=category, reason=reason, response_kind=kind, field_paths=fields,
                body_state=state, server_explanation=REASONS[reason][1] if reason != 'unknown' else None,
                suggestion=SUGGESTIONS[category])


def _reason(message: Any) -> str:
    if not isinstance(message, str) or len(message) > 160 or any(ord(c) < 32 for c in message):
        return 'unknown'
    return MESSAGE_REASONS.get(message.strip().rstrip('.').casefold(), 'unknown')


def diagnose_payload(http_status: int, payload: Any) -> dict:
    """Only the documented top-level error envelopes are inspected; never data/results."""
    result = dict(http_status=http_status, body_state='unrecognized_structure')
    if not isinstance(payload, dict):
        return safe_diagnostics(result)
    error = payload.get('error')
    if payload.get('success') is False and isinstance(error, dict):
        result.update(response_kind='ckan_error', body_state='parsed',
                      api_error_type=error.get('__type'), reason=_reason(error.get('message')),
                      field_paths=[f for f in FIELD_PATHS if f in error])
    elif ('errorMsg' in payload or 'name' in payload) and ('code' in payload or 'name' in payload):
        result.update(response_kind='data_gov_error', body_state='parsed',
                      api_error_code=payload.get('code'), api_error_type=payload.get('name'),
                      reason=_reason(payload.get('errorMsg')))
    return safe_diagnostics(result)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate_json_key')
        result[key] = value
    return result


def _reject_nonfinite(value: str) -> None:
    # Python accepts NaN/Infinity by default; these are not valid JSON tokens.
    raise ValueError('nonfinite_json_number')


def diagnose_body(http_status: int, body: bytes | None, *, body_state: str | None = None) -> dict:
    """Strict UTF-8 and bounded JSON; malformed/unrecognized bodies remain unknown."""
    result = dict(http_status=http_status, body_state=body_state or 'empty')
    if body_state is not None or body is None or not body:
        return safe_diagnostics(result)
    if len(body) > MAX_ERROR_BYTES:
        return safe_diagnostics(dict(result, body_state='too_large'))
    try:
        text = body.decode('utf-8', errors='strict')
    except UnicodeError:
        return safe_diagnostics(dict(result, body_state='invalid_encoding'))
    if not text.strip():
        return safe_diagnostics(result)
    if text.lstrip()[:1] not in {'{', '['}:
        return safe_diagnostics(dict(result, body_state='non_json'))
    try:
        payload = json.loads(text, object_pairs_hook=_unique_object, parse_constant=_reject_nonfinite)
    except (ValueError, RecursionError):
        return safe_diagnostics(dict(result, body_state='invalid_json'))
    return diagnose_payload(http_status, payload)
