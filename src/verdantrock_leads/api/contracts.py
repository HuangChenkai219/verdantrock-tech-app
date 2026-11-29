"""HTTP-only contracts: no credentials, arbitrary source paths or ORM objects."""
from pathlib import Path
from typing import Any, Generic, Literal, TypeVar

from pydantic import Field
from ..b2b_sources.models import SafeModel
from ..lead_collection.contracts import CollectionScope, PlanLimits, RelationshipEvidence
from ..worker.contracts import DailySchedule
from ..b2b_sources.acra.version_binding import FixedSelection
from ..lead_collection.overture_bridge import OvertureMapPermission
from ..lead_collection.provider_protocol import ProviderQuery

API_VERSION = 'lead-http.v1'
T = TypeVar('T')


class ApiSettings(SafeModel):
    mode: Literal['production','development'] = 'production'
    isolated_root: Path | None = None
    database: Path | None = None
    osm_database: Path | None = None
    worker_database: Path | None = None
    config_dir: Path = Path('config')
    host: Literal['127.0.0.1','::1','localhost'] = '127.0.0.1'
    port: int = Field(default=8765, ge=1024, le=65535)
    overture_map_permission: OvertureMapPermission | None = None
    review_writes: bool = False
    test_ingress: bool = False


class Envelope(SafeModel, Generic[T]):
    api_version: Literal['lead-http.v1'] = API_VERSION
    data: T
    request_id: str


class Page(SafeModel, Generic[T]):
    items: list[T]
    limit: int
    offset: int
    total: int | None = None
    next_offset: int | None = None
    partial: bool = False


class LogPage(Page[dict]):
    next_after_id: int | None = None


class ErrorDetail(SafeModel):
    code: str
    fields: list[str] = Field(default_factory=list)


class ErrorEnvelope(SafeModel):
    api_version: Literal['lead-http.v1'] = API_VERSION
    error: ErrorDetail
    request_id: str


class LeadResource(SafeModel):
    id: str
    revision: str
    entity_id: str | None = None
    candidate_id: str | None = None
    company_id: str | None = None
    kind: str
    provider: str
    source_record_id: str | None = None
    source_version: str | None = None
    country_code: str | None = None
    region: str | None = None
    fields: dict[str,str] = Field(default_factory=dict)
    registration: dict[str,str | None] | None = None
    industries: list[str] = Field(default_factory=list)
    geometry: dict | None = None
    review_status: str
    confirmations: dict[str,str]
    source_url: str | None = None
    source_license: str | None = None
    attribution: str
    allowed_fields: list[str] = Field(default_factory=list)
    blocked_fields: list[str] = Field(default_factory=list)
    map_display: Literal['blocked','permitted'] = 'blocked'
    synthetic: bool
    storage_scope: Literal['business','synthetic_test','isolated_business'] = 'business'
    persistence: dict = Field(default_factory=dict)


class MapPlace(LeadResource):
    address: str | None = None
    address_type: Literal['registered_address','operating_place','production_facility','unknown'] = 'unknown'
    coordinate_accuracy: str = 'unknown'
    relationship_id: str | None = None
    relationship_status: str | None = None


class RegistrationReviewBody(SafeModel):
    action: Literal['confirm','reject','defer','undo']
    dimension: Literal['industry','production','factory','sales']
    reason: str = Field(min_length=1,max_length=1000)
    evidence_url: str | None = None
    rights_status: Literal['permitted','unknown','denied','contract_required'] = 'unknown'
    rights_basis: str = Field(default='',max_length=500)


class RelationshipReviewBody(SafeModel):
    action: Literal['confirm','reject','defer','undo']
    reason: str = Field(min_length=1,max_length=1000)
    evidence: RelationshipEvidence | None = None


class PlanBody(SafeModel):
    scope: CollectionScope
    provider: str = Field(pattern=r'^[a-z0-9_-]{1,60}$')
    handler: Literal['offline_fixture','local_query','provider','offline_compiled']
    schedule: DailySchedule
    limits: PlanLimits = Field(default_factory=lambda:PlanLimits(max_requests=0))
    timeout_seconds: int = Field(default=60,ge=1,le=3600)
    fixture_steps: int = Field(default=3,ge=1,le=100)
    step_delay_seconds: float = Field(default=0,ge=0,le=20,allow_inf_nan=False)
    acra_selection: FixedSelection | None = None
    compiled_query: ProviderQuery | None = None
    compile_hash: str | None = None


class EmptyBody(SafeModel):
    pass


class PlanResource(SafeModel):
    plan_id: str
    revision: str
    definition_revision: int
    spec: PlanBody
    scope_hash: str
    enabled: bool
    next_run_at: str
    authorization_id: str | None = None
    last_attempt_at: str | None = None
    last_success_at: str | None = None
    execution_mode: Literal['isolated_only'] = 'isolated_only'


class RunResource(SafeModel):
    execution_id: str
    plan_id: str
    revision: str
    scope_hash: str
    authorization_id: str | None = None
    status: Literal['queued','running','completed','partial','blocked','waiting','needs_reconciliation',
        'closed_unresolved','failed','cancelled','skip_unchanged','paused']
    created_at: str
    started_at: str | None = None
    ended_at: str | None = None
    heartbeat_at: str | None = None
    cancel_requested: bool
    pause_requested: bool = False
    paused_at: str | None = None
    checkpoint: dict[str,int]
    source_version: str | None = None
    error_code: str | None = None
    receipt: dict[str,Any] | None = None
    provider_execution: dict[str,Any] | None = None
