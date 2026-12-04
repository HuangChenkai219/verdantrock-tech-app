"""Read current, audited Owner projection decisions for Singapore website facts."""

import json
from datetime import datetime, timezone
from uuid import UUID

from ..api.auth import ApiError
from ..lead_collection.bridges import session_at
from ..lead_collection.contracts import fingerprint
from ..lead_collection.errors import LeadError
from ..models import Company
from .fusion import WebsiteCollectionScope, project_website_evidence
from .models import WebsitePermission


RIGHTS = 'fusion_website_projection_review'
REVIEW = 'fusion_website_projection_reviewed'


class WebsiteEvidenceAccess:
    """A projection decision can never authorize transport or a CRM write."""

    def __init__(self, management, database, *, verify_owner, clock=None):
        self.management = management
        self.database = database
        self.verify_owner = verify_owner
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def _owner(self, con, principal):
        self.management._actor(con, principal, admin=True)
        owner = self.verify_owner(con)
        if not owner or owner['id'] != principal.employee_id or 'SG' not in principal.countries:
            raise ApiError('owner_session_required', 401)

    def review_projection(self, principal, key, scope: WebsiteCollectionScope, *, revoke=False):
        """Record an external rights decision through a trusted native command only."""
        try:
            scope = WebsiteCollectionScope.model_validate(scope.model_dump())
            grant = scope.permission.grant
            if (str(UUID(scope.enterprise_id)) != scope.enterprise_id or str(UUID(grant.dataset_id)) != grant.dataset_id
                    or grant.reviewer != principal.employee_id or grant.countries != ['SG']
                    or set(grant.identity_kinds) != {'legal_entity'}
                    or grant.crm_storage == 'permitted' or grant.csv_export == 'permitted'):
                raise ValueError('website_projection_scope')
        except ValueError:
            raise ApiError('website_projection_scope', 422) from None

        payload = dict(scope=scope.model_dump(mode='json'), revoked=revoke)
        with self.management.connect() as con:
            self._owner(con, principal)

        def work(con, _):
            self._owner(con, principal)
            if not revoke:
                try:
                    with session_at(self.database) as session:
                        company = session.get(Company, scope.enterprise_id)
                        site = session.get(WebsitePermission, grant.dataset_id)
                        if (company is None or grant.reviewed_at.tzinfo is None
                                or grant.expires_at is None or grant.expires_at.tzinfo is None):
                            raise ValueError('website_projection_scope')
                        scope.check(company, site, self.clock())
                except (ValueError, LeadError):
                    raise ApiError('website_projection_scope', 422) from None
            for event in ('UPDATE', 'DELETE'):
                con.execute(f'''CREATE TRIGGER IF NOT EXISTS fusion_website_projection_no_{event.lower()}
                    BEFORE {event} ON objects WHEN OLD.kind='{RIGHTS}'
                    BEGIN SELECT RAISE(ABORT,'website projection review is immutable'); END''')
            row = self.management._insert(con, RIGHTS, principal.employee_id, payload, key)
            return dict(id=row['id'], **payload)

        return self.management._command(principal, key, None, REVIEW, None, payload, work, admin=True)

    def project(self, enterprise_id):
        now = self.clock()
        with self.management.connect() as con:
            rows = con.execute('''SELECT * FROM objects WHERE kind=?
                AND json_extract(value,'$.scope.enterprise_id')=? ORDER BY rowid DESC''',
                (RIGHTS, enterprise_id)).fetchall()
            if not rows or not (owner := self.verify_owner(con)):
                return []
            scopes = {}
            seen = set()
            for row in rows:
                try:
                    value = json.loads(row['value'])
                    scope = WebsiteCollectionScope.model_validate(value['scope'])
                    grant = scope.permission.grant
                    if grant.dataset_id in seen:
                        continue
                    # The newest revision controls even if revoked, expired or malformed.
                    seen.add(grant.dataset_id)
                    if (row['revision'] != 0 or row['owner'] != owner['id'] or value['revoked'] is not False
                            or grant.reviewer != owner['id'] or grant.expires_at is None
                            or not grant.reviewed_at <= now < grant.expires_at):
                        continue
                    command = con.execute('SELECT digest,result FROM commands WHERE actor=? AND operation_id=?',
                        (row['owner'], row['natural_key'])).fetchone()
                    audited = con.execute("SELECT 1 FROM audit WHERE target=? AND actor=? AND action=? AND result='success'",
                        (row['id'], row['owner'], REVIEW)).fetchone()
                    if (command and audited and json.loads(command['result']) == dict(id=row['id'], **value)
                            and command['digest'] == fingerprint(dict(action=REVIEW, target=None, revision=None, payload=value))):
                        scopes[grant.dataset_id] = scope
                except (KeyError, TypeError, ValueError):
                    return []
            if not scopes:
                return []
            try:
                with session_at(self.database) as session:
                    observations = project_website_evidence(session, enterprise_id,
                        {site_id: scope.permission for site_id, scope in scopes.items()}, now=now)
            except LeadError:
                return []
            return [fact for fact in observations if fact.source_url in scopes[fact.permission_id].pages]
