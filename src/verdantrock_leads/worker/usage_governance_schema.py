"""Opt-in, additive extension of the owning Worker SQLite schema."""

MODE_KEY = 'usage_governance_v1'
INACTIVE = 'disabled'

SCHEMA = (
    """CREATE TABLE usage_budget_limits (
        dimension TEXT NOT NULL, bucket TEXT NOT NULL, limits_json TEXT NOT NULL,
        PRIMARY KEY(dimension,bucket))""",
    """CREATE TABLE usage_budget_prices (
        provider TEXT NOT NULL, sku TEXT NOT NULL, version TEXT NOT NULL,
        upper_microusd INTEGER NOT NULL CHECK(upper_microusd>=0), review_sha256 TEXT NOT NULL,
        PRIMARY KEY(provider,sku,version))""",
    """CREATE TABLE usage_budget_regions (
        country TEXT NOT NULL, region TEXT NOT NULL, parent TEXT,
        PRIMARY KEY(country,region),
        FOREIGN KEY(country,parent) REFERENCES usage_budget_regions(country,region))""",
    """CREATE TABLE usage_request_context (
        usage_id INTEGER PRIMARY KEY REFERENCES provider_usage(id),
        operation_id TEXT NOT NULL UNIQUE, operation_sha256 TEXT NOT NULL,
        request_key TEXT NOT NULL UNIQUE, country TEXT NOT NULL, grant_revision TEXT NOT NULL,
        binding_json TEXT NOT NULL, price_review_sha256 TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN
            ('RESERVED','SEND_INTENT','HANDED_OFF','CONFIRMED','UNKNOWN','RELEASED','SETTLED')),
        handed_off INTEGER NOT NULL DEFAULT 0 CHECK(handed_off IN (0,1)),
        outcome TEXT, confirmed_microusd INTEGER CHECK(confirmed_microusd>=0),
        billed_microusd INTEGER CHECK(billed_microusd>=0))""",
    """CREATE TABLE usage_request_buckets (
        usage_id INTEGER NOT NULL REFERENCES usage_request_context(usage_id),
        dimension TEXT NOT NULL, bucket TEXT NOT NULL, limits_json TEXT NOT NULL,
        PRIMARY KEY(usage_id,dimension,bucket),
        FOREIGN KEY(dimension,bucket) REFERENCES usage_budget_limits(dimension,bucket))""",
    """CREATE INDEX usage_bucket_lookup ON usage_request_buckets(dimension,bucket,usage_id)""",
    """CREATE TABLE usage_request_events (
        usage_id INTEGER NOT NULL REFERENCES usage_request_context(usage_id),
        state TEXT NOT NULL, observed_at TEXT NOT NULL, evidence_json TEXT NOT NULL,
        PRIMARY KEY(usage_id,state))""",
    """CREATE INDEX usage_fact_run_lookup ON provider_usage(run_id,id)""",
)

WRITE_GUARDS = (
    """CREATE TRIGGER usage_governed_insert BEFORE INSERT ON provider_usage
        WHEN d263_reservation_writer() IS NOT 1
        BEGIN SELECT RAISE(ABORT,'usage_governed_writer_required'); END""",
    """CREATE TRIGGER usage_governed_update BEFORE UPDATE ON provider_usage
        BEGIN SELECT RAISE(ABORT,'usage_fact_immutable'); END""",
    """CREATE TRIGGER usage_governed_delete BEFORE DELETE ON provider_usage
        BEGIN SELECT RAISE(ABORT,'usage_fact_immutable'); END""",
)
