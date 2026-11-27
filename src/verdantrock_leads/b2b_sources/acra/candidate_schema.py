"""Opt-in migration for the dedicated candidate fixture database only."""

REVISION = 'acra_candidate0001'
SCHEMA = (
    """CREATE TABLE acra_c_candidate_schema (revision TEXT PRIMARY KEY, authority_id TEXT NOT NULL)""",
    """CREATE TABLE acra_c_candidate_receipts (
         execution_id TEXT PRIMARY KEY, receipt_id TEXT NOT NULL UNIQUE, binding_sha256 TEXT NOT NULL,
         body TEXT NOT NULL)""",
    """CREATE TABLE acra_c_candidate_cases (
         id TEXT PRIMARY KEY REFERENCES review_queue(id), candidate_id TEXT NOT NULL REFERENCES acra_candidates(id),
         execution_id TEXT NOT NULL REFERENCES acra_c_candidate_receipts(execution_id), observation_id TEXT UNIQUE,
         received_at TEXT NOT NULL, content_expires_at TEXT NOT NULL, review_expires_at TEXT NOT NULL,
         revision TEXT NOT NULL DEFAULT '0', UNIQUE(execution_id,candidate_id))""",
    """CREATE INDEX acra_c_cases_expiry ON acra_c_candidate_cases(content_expires_at)""",
    """CREATE TABLE acra_c_retention_events (
         id TEXT PRIMARY KEY, created_at TEXT NOT NULL, code TEXT NOT NULL, counts_json TEXT NOT NULL)""",
    """CREATE TRIGGER acra_c_candidate_receipt_no_update BEFORE UPDATE ON acra_c_candidate_receipts
         BEGIN SELECT RAISE(ABORT,'immutable candidate receipt'); END""",
    """CREATE TRIGGER acra_c_candidate_receipt_no_delete BEFORE DELETE ON acra_c_candidate_receipts
         BEGIN SELECT RAISE(ABORT,'immutable candidate receipt'); END""",
)
