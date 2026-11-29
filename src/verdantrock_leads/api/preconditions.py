"""Parse the typed operational write headers used by the local desktop."""
import re
from uuid import UUID

from .auth import ApiError


def operation_preconditions(request, *, revision_pattern=r'[a-f0-9]{64}|0|[a-f0-9-]{36}', needs_revision=True):
    supplied=request.headers.get('idempotency-key')
    revision=request.headers.get('if-match')
    if not supplied or needs_revision and not revision:
        raise ApiError('precondition_required',428)
    try:
        operation=str(UUID(supplied))
    except ValueError:
        raise ApiError('invalid_input',422) from None
    if operation!=supplied or revision and not re.fullmatch('"(?:'+revision_pattern+')"',revision):
        raise ApiError('invalid_input',422)
    return operation,revision[1:-1] if revision else None
