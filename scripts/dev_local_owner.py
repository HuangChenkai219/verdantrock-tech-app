"""Windows-account bootstrap for the registered, offline DEV_LOCAL workspace."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
import re
import secrets
import sqlite3
from uuid import uuid4

import d4_workspaces as workspaces
from verdantrock_leads.lead_collection.contracts import fingerprint
from verdantrock_leads.management.identity import FixtureIdentityAdapter
from verdantrock_leads.management.owner_runtime import current_windows_sid_sha256
from verdantrock_leads.management.service import ManagementService, digest


ISSUER = 'https://dev-local.verdantrock.invalid/windows-owner/v1'
OWNER_KEY = 'dev-local-windows-owner-v1'
SESSION_LIFETIME = timedelta(days=7)


def _binding(service, con):
    rows = con.execute(
        "SELECT * FROM objects WHERE kind='owner_identity' ORDER BY natural_key LIMIT 2"
    ).fetchall()
    if not rows:
        return None
    if len(rows) != 1 or rows[0]['natural_key'] != OWNER_KEY:
        raise workspaces.WorkspaceError('unexpected_owner_identity')
    return service._row(rows[0])


def owner_employee(service, con):
    """Return the bound employee for existing DEV_LOCAL API composition."""
    binding = _binding(service, con)
    if binding is None:
        return None
    value = binding['value']
    employee = service.get(value['employee_id'], con=con)
    data = employee['value']
    if (binding['owner'] != employee['id'] or employee['kind'] != 'employee'
            or value.get('revoked') is not False or data.get('issuer') != ISSUER
            or data.get('subject') != value.get('workspace_sid_binding')
            or data.get('role') != 'admin' or data.get('enabled') is not True):
        raise workspaces.WorkspaceError('dev_local_owner_identity_invalid')
    return employee


class DevLocalOwner:
    def __init__(self, directory, *, read_only=False):
        from d24_environment import registered
        if not registered(directory):
            raise workspaces.WorkspaceError('dev_local_owner_workspace_required')
        self.directory = directory
        try:
            sid_hash = current_windows_sid_sha256()
        except (OSError, ValueError):
            raise workspaces.WorkspaceError('dev_local_windows_identity_unavailable') from None
        if not re.fullmatch(r'[a-f0-9]{64}', sid_hash):
            raise workspaces.WorkspaceError('dev_local_windows_identity_unavailable')
        self.subject = fingerprint(dict(issuer=ISSUER, workspace=directory.name, sid_sha256=sid_hash))
        self.service = ManagementService(workspaces.safe_path(directory / 'management.sqlite3'),
                                         isolated_root=directory, read_only=read_only)

    def _current(self, con):
        employee = owner_employee(self.service, con)
        if employee and not secrets.compare_digest(employee['value']['subject'], self.subject):
            raise workspaces.WorkspaceError('dev_local_owner_windows_user_mismatch')
        return employee

    def enrolled(self):
        with self.service.connect() as con:
            return self._current(con) is not None

    def _backup(self):
        backup_dir = workspaces.safe_path(workspaces.base_path() / 'dev-local-owner-backups' / self.directory.name[5:])
        backup_dir.mkdir(parents=True, exist_ok=True)
        path = workspaces.safe_path(backup_dir / (str(uuid4()) + '.sqlite3'))
        with path.open('xb'):
            pass
        with (closing(sqlite3.connect(self.service.path.as_uri() + '?mode=ro', uri=True)) as source,
              closing(sqlite3.connect(path)) as backup):
            source.backup(backup)
            if backup.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
                raise workspaces.WorkspaceError('dev_local_owner_backup_invalid')

    def _enroll(self, con):
        employees = workspaces.read_json(self.directory / 'd14b-employees.json')
        if 'admin' not in employees or not set(employees) <= workspaces.ROLES:
            raise workspaces.WorkspaceError('dev_local_owner_legacy_accounts_invalid')
        rows = {role: self.service.get(identity, con=con) for role, identity in employees.items()}
        for role, row in rows.items():
            data = row['value']
            if (row['kind'] != 'employee' or data.get('issuer') != FixtureIdentityAdapter.issuer
                    or data.get('subject') != self.directory.name + '-' + role or data.get('role') != role):
                raise workspaces.WorkspaceError('dev_local_owner_legacy_accounts_invalid')
        admin = rows.pop('admin')
        if admin['value'].get('enabled') is not True:
            raise workspaces.WorkspaceError('dev_local_owner_legacy_accounts_invalid')
        # Retain the actor UUID and references to the historical fixture employee.
        # Retire old interactive fixture identities and their bearer sessions.
        for row in rows.values():
            if row['value'].get('enabled'):
                self.service._update(con, row, row['value'] | {'enabled': False})
        self.service._update(con, admin, admin['value'] | dict(
            issuer=ISSUER, subject=self.subject, display_name='DEV_LOCAL · Windows Owner'))
        key = fingerprint(dict(issuer=ISSUER, subject=self.subject))
        con.execute('UPDATE objects SET natural_key=? WHERE id=?', (key, admin['id']))
        con.execute('UPDATE sessions SET revoked=1 WHERE revoked=0')
        binding = self.service._insert(con, 'owner_identity', admin['id'], dict(
            employee_id=admin['id'], workspace_sid_binding=self.subject, revoked=False), OWNER_KEY)
        self.service._audit(con, admin['id'], binding['id'], 'dev_local_owner_enrolled')
        return self.service.get(admin['id'], con=con)

    def _reusable(self, con, employee, config, now):
        token = config.get('token')
        if not employee or not isinstance(token, str) or not 32 <= len(token) <= 256:
            return False
        row = con.execute('SELECT * FROM sessions WHERE token_hash=?', (digest(token),)).fetchone()
        return bool(row and not row['revoked'] and row['employee_id'] == employee['id']
                    and row['expires_at'] == config.get('expires_at') and row['expires_at'] > now.isoformat())

    def reusable(self, config):
        with self.service.connect() as con:
            return self._reusable(con, self._current(con), config, datetime.now(timezone.utc))

    def require_existing(self, config):
        with self.service.connect() as con:
            employee = self._current(con)
            if not self._reusable(con, employee, config, datetime.now(timezone.utc)):
                raise workspaces.WorkspaceError('dev_local_existing_owner_session_required')
            return employee

    def recover_existing_session(self, config, *, expected_owner):
        """Resume a bound Windows Owner using a new session, preserving all old rows."""
        with self.service.connect(True) as con:
            employee = self._current(con)
            if not employee or employee['id'] != expected_owner:
                raise workspaces.WorkspaceError('dev_local_enrolled_owner_required')
            now = datetime.now(timezone.utc)
            if self._reusable(con, employee, config, now):
                return None
            token = config.get('token')
            if not isinstance(token, str) or not 32 <= len(token) <= 256:
                raise workspaces.WorkspaceError('dev_local_expired_session_required')
            last = con.execute('SELECT employee_id,expires_at,revoked FROM sessions WHERE token_hash=?',
                               (digest(token),)).fetchone()
            if (not last or last['revoked'] or last['employee_id'] != expected_owner
                    or last['expires_at'] != config.get('expires_at')):
                raise workspaces.WorkspaceError('dev_local_expired_session_required')
            try:
                expiry = datetime.fromisoformat(last['expires_at'])
                if expiry.tzinfo is None or expiry > now:
                    raise ValueError
            except (ValueError, TypeError):
                raise workspaces.WorkspaceError('dev_local_expired_session_required') from None
            return self._issue_session(con, employee, now, 'dev_local_owner_session_recovered')

    def _issue_session(self, con, employee, now, action):
        token = secrets.token_urlsafe(48)
        expires_at = (now + SESSION_LIFETIME).isoformat()
        con.execute('INSERT INTO sessions VALUES(?,?,?,0)', (digest(token), employee['id'], expires_at))
        self.service._audit(con, employee['id'], employee['id'], action)
        return dict(token=token, expires_at=expires_at)

    def session(self, config):
        if self.reusable(config):
            return {key: config[key] for key in ('token', 'expires_at')}
        if not self.enrolled():
            self._backup()
        with self.service.connect(True) as con:
            employee = self._current(con) or self._enroll(con)
            now = datetime.now(timezone.utc)
            if self._reusable(con, employee, config, now):
                return {key: config[key] for key in ('token', 'expires_at')}
            con.execute('UPDATE sessions SET revoked=1 WHERE employee_id=? AND revoked=0', (employee['id'],))
            return self._issue_session(con, employee, now, 'dev_local_owner_session')
