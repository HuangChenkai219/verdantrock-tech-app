"""Retention for the dedicated Singapore formal website evidence store."""

from contextlib import closing
from datetime import datetime, timedelta, timezone
import sqlite3

from ..cleaning import normalize_match_text


SCHEMA = '''
CREATE TABLE website_retention_sites (
    site_id TEXT PRIMARY KEY REFERENCES website_permissions(id),
    bound_name TEXT NOT NULL,
    source_revision TEXT,
    expires_at TEXT
);
CREATE TABLE website_retention_runs (
    run_id TEXT PRIMARY KEY REFERENCES enrichment_runs(id),
    site_id TEXT NOT NULL REFERENCES website_retention_sites(site_id)
);
CREATE TABLE website_retention_audit (
    id INTEGER PRIMARY KEY, at TEXT NOT NULL, purged_sites INTEGER NOT NULL,
    purged_fields INTEGER NOT NULL
);
'''


def initialize(path):
    with closing(sqlite3.connect(path)) as connection:
        connection.executescript(SCHEMA)


def content_ready(connection, site_id, source_revision, now):
    row = connection.exec_driver_sql('''SELECT source_revision,expires_at FROM website_retention_sites
        WHERE site_id=?''', (site_id,)).fetchone()
    if row and row[0] == source_revision and row[1] is not None:
        expires = datetime.fromisoformat(row[1])
        return expires if now < expires else None
    return None


def record_run(connection, scope, approval, run_id, started_at, now):
    site_id = scope.permission.grant.dataset_id
    review = approval['source_revision']
    until = min(scope.permission.grant.expires_at, started_at + timedelta(days=scope.permission.retention_days))
    existing = connection.exec_driver_sql('SELECT source_revision,expires_at FROM website_retention_sites WHERE site_id=?',
                                          (site_id,)).fetchone()
    if existing is None or until <= now or (existing[0] is not None and not content_ready(connection, site_id, review, now)):
        raise ValueError('website_retention_cleanup_required')
    if existing[1] is not None:
        until = min(until, datetime.fromisoformat(existing[1]))
    connection.exec_driver_sql('UPDATE website_retention_sites SET source_revision=?,expires_at=? WHERE site_id=?',
                               (review, until.astimezone(timezone.utc).isoformat(), site_id))
    connection.exec_driver_sql('INSERT INTO website_retention_runs VALUES (?,?)', (run_id, site_id))


def _purge(connection, site_id, company_id, bound_name):
    # Prior/next snapshots may copy values from another action for this subject.
    connection.execute('DELETE FROM field_actions WHERE evidence_id IN '
                       '(SELECT evidence_id FROM field_evidence WHERE company_id=?)', (company_id,))
    connection.execute('DELETE FROM review_actions WHERE review_id IN (SELECT id FROM review_queue '
                       "WHERE source_provider='company_enrichment' AND source_record_id IN "
                       '(SELECT evidence_id FROM field_evidence WHERE permission_id=?))', (site_id,))
    connection.execute("DELETE FROM review_queue WHERE source_provider='company_enrichment' AND source_record_id IN "
                       '(SELECT evidence_id FROM field_evidence WHERE permission_id=?)', (site_id,))
    connection.execute('DELETE FROM company_facts WHERE evidence_id IN '
                       '(SELECT evidence_id FROM field_evidence WHERE permission_id=?)', (site_id,))
    fields = connection.execute('DELETE FROM field_evidence WHERE permission_id=?', (site_id,)).rowcount
    runs = connection.execute('SELECT run_id FROM website_retention_runs WHERE site_id=?', (site_id,)).fetchall()
    connection.execute('DELETE FROM website_retention_runs WHERE site_id=?', (site_id,))
    connection.executemany('DELETE FROM enrichment_runs WHERE id=?', runs)
    # The isolated shell is for source identity. Read models use surviving facts,
    # so the mirrored columns must never preserve an expired website claim.
    connection.execute('''UPDATE companies SET company_name=?,normalized_name=?,
        website=NULL,website_domain=NULL,phone=NULL,email=NULL,industry_category=NULL
        WHERE internal_id=?''', (bound_name, normalize_match_text(bound_name), company_id))
    connection.execute('UPDATE website_retention_sites SET source_revision=NULL,expires_at=NULL WHERE site_id=?', (site_id,))
    return fields


def sweep(path, now, revisions):
    """Erase expired or superseded content and derived copies in one rollback-safe commit."""
    with closing(sqlite3.connect(path.as_uri() + '?mode=rw', uri=True, timeout=1)) as connection:
        connection.execute('PRAGMA secure_delete=ON')
        connection.execute('PRAGMA temp_store=MEMORY')
        connection.execute('PRAGMA foreign_keys=ON')
        if connection.execute('PRAGMA journal_mode').fetchone()[0] != 'delete':
            raise ValueError('website_retention_journal')
        with connection:
            connection.execute('BEGIN IMMEDIATE')
            live_revisions = revisions(now)
            sites = fields = 0
            for site, company, name, revision, expiry, identity, access, storage in connection.execute('''SELECT r.site_id,w.company_id,
                r.bound_name,r.source_revision,r.expires_at,w.identity_status,w.access_status,w.storage_status
                FROM website_retention_sites r
                JOIN website_permissions w ON w.id=r.site_id WHERE r.source_revision IS NOT NULL''').fetchall():
                if ((identity, access, storage) != ('human_confirmed', 'permitted', 'permitted')
                        or live_revisions.get((company, site)) != revision or now >= datetime.fromisoformat(expiry)):
                    fields += _purge(connection, site, company, name)
                    sites += 1
            if sites:
                connection.execute('INSERT INTO website_retention_audit(at,purged_sites,purged_fields) VALUES (?,?,?)',
                                   (now.isoformat(), sites, fields))
    return dict(state='ready', purged_sites=sites, purged_fields=fields)
