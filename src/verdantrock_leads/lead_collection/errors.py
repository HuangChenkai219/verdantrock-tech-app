"""Stable, content-free application errors shared by CLI and future HTTP facade."""
from functools import wraps
import sqlite3

from sqlalchemy.exc import SQLAlchemyError

CODES = frozenset({
    'internal_error', 'invalid_input', 'not_found', 'read_only', 'protected_database',
    'database_unavailable', 'rights_denied', 'export_denied', 'output_exists',
    'scope_not_configured', 'revision_conflict', 'operation_conflict',
    'independent_evidence_required', 'source_version_changed', 'country_conflict',
    'invalid_relationship', 'no_reversible_action', 'resource_limit',
})


class LeadError(ValueError):
    """Never serialize arbitrary provider, database or user-supplied error text."""

    def __init__(self, code: str):
        self.code = code if code in CODES else 'internal_error'
        super().__init__(self.code)


def safe_boundary(function):
    """Prevent DB statements, malformed source content and raw errors escaping."""
    @wraps(function)
    def call(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except LeadError:
            raise
        except (OSError, sqlite3.DatabaseError, SQLAlchemyError):
            raise LeadError('database_unavailable') from None
        except (ValueError, TypeError, KeyError):
            raise LeadError('invalid_input') from None
    return call
