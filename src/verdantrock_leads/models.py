"""Provider-neutral records and database entities."""
from datetime import datetime, timezone
from uuid import uuid4
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, Index
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PlaceRecord(BaseModel):
    source_provider: str
    source_record_id: str
    source_version: str
    source_dataset: str | None = None
    source_license: str | None = None
    source_url: str | None = None
    company_name: str
    country_code: str
    region: str | None = None
    city: str | None = None
    address: str | None = None
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    website: str | None = None
    phone: str | None = None
    email: str | None = None
    basic_category: str | None = None
    taxonomy: list[str] = Field(default_factory=list)
    description: str | None = None
    confidence: float | None = None
    source_metadata: list[dict] = Field(default_factory=list)
    source_updated_at: datetime | None = None
    operating_status: str | None = None


class MatchResult(BaseModel):
    industry_category: str | None = None
    lead_priority: str | None = None
    match_score: int = Field(ge=0, le=100)
    status: str
    evidence: list[str] = Field(default_factory=list)
    role: str = "unknown"
    decision_reason: str | None = None


class Base(DeclarativeBase):
    pass


class Company(Base):
    __tablename__ = "companies"
    internal_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    company_name: Mapped[str] = mapped_column(String(500))
    normalized_name: Mapped[str] = mapped_column(String(500), index=True)
    country_code: Mapped[str] = mapped_column(String(2), index=True)
    region: Mapped[str | None] = mapped_column(String(200))
    city: Mapped[str | None] = mapped_column(String(200))
    website: Mapped[str | None] = mapped_column(String(1000))
    website_domain: Mapped[str | None] = mapped_column(String(300), index=True)
    phone: Mapped[str | None] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(300))
    industry_category: Mapped[str | None] = mapped_column(String(120))
    original_category: Mapped[str | None] = mapped_column(String(200))
    lead_priority: Mapped[str | None] = mapped_column(String(2))
    match_score: Mapped[int] = mapped_column(Integer, default=0)
    verification_status: Mapped[str] = mapped_column(String(40), default="unverified")
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    locations: Mapped[list["BusinessLocation"]] = relationship(back_populates="company")


class BusinessLocation(Base):
    __tablename__ = "business_locations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.internal_id"), index=True)
    address: Mapped[str | None] = mapped_column(String(1000))
    region: Mapped[str | None] = mapped_column(String(200))
    city: Mapped[str | None] = mapped_column(String(200))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    company: Mapped[Company] = relationship(back_populates="locations")
    __table_args__ = (Index("ix_location_coords", "latitude", "longitude"),)


class SourceRecord(Base):
    __tablename__ = "source_records"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.internal_id"), index=True)
    location_id: Mapped[str] = mapped_column(ForeignKey("business_locations.id"))
    source_provider: Mapped[str] = mapped_column(String(80))
    source_record_id: Mapped[str] = mapped_column(String(200))
    source_version: Mapped[str] = mapped_column(String(80))
    source_dataset: Mapped[str | None] = mapped_column(String(100))
    source_license: Mapped[str | None] = mapped_column(String(100))
    source_url: Mapped[str | None] = mapped_column(String(1000))
    original_category: Mapped[str | None] = mapped_column(String(200))
    evidence_json: Mapped[str] = mapped_column(Text, default="[]")
    dedupe_reason: Mapped[str] = mapped_column(String(300))
    extracted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    source_confidence: Mapped[float | None] = mapped_column(Float)
    basic_category: Mapped[str | None] = mapped_column(String(200))
    taxonomy_json: Mapped[str | None] = mapped_column(Text)
    source_metadata_json: Mapped[str | None] = mapped_column(Text)
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    operating_status: Mapped[str | None] = mapped_column(String(80))
    __table_args__ = (UniqueConstraint("source_provider", "source_record_id", name="uq_source_identity"),)


class SearchTask(Base):
    __tablename__ = "search_tasks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    country_code: Mapped[str] = mapped_column(String(2))
    region: Mapped[str] = mapped_column(String(200))
    industry_group: Mapped[str | None] = mapped_column(String(100))
    parameters_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TaskRun(Base):
    __tablename__ = "task_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    task_id: Mapped[str] = mapped_column(ForeignKey("search_tasks.id"))
    status: Mapped[str] = mapped_column(String(30))
    source_provider: Mapped[str] = mapped_column(String(80), default="overture")
    source_version: Mapped[str | None] = mapped_column(String(80))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    metrics_json: Mapped[str] = mapped_column(Text, default="{}")
    error: Mapped[str | None] = mapped_column(Text)


class ReviewItem(Base):
    __tablename__ = "review_queue"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    source_provider: Mapped[str] = mapped_column(String(80))
    source_record_id: Mapped[str] = mapped_column(String(200))
    candidate_company_id: Mapped[str | None] = mapped_column(ForeignKey("companies.internal_id"))
    reason: Mapped[str] = mapped_column(String(500))
    evidence_json: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (UniqueConstraint("source_provider", "source_record_id", "reason", name="uq_review_reason"),)


class CompanyVerification(Base):
    __tablename__ = "company_verifications"
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.internal_id"), primary_key=True)
    industry_relevance: Mapped[str] = mapped_column(String(20), default="unknown")
    existence: Mapped[str] = mapped_column(String(20), default="unknown")
    contact: Mapped[str] = mapped_column(String(20), default="unknown")
    purchase_need: Mapped[str] = mapped_column(String(20), default="unknown")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReviewAction(Base):
    __tablename__ = "review_actions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    operation_id: Mapped[str] = mapped_column(String(100), unique=True)
    review_id: Mapped[str] = mapped_column(ForeignKey("review_queue.id"), index=True)
    action: Mapped[str] = mapped_column(String(40))
    actor: Mapped[str] = mapped_column(String(120))
    reason: Mapped[str] = mapped_column(Text)
    evidence_url: Mapped[str | None] = mapped_column(String(1000))
    evidence_note: Mapped[str | None] = mapped_column(Text)
    prior_status: Mapped[str] = mapped_column(String(30))
    new_status: Mapped[str] = mapped_column(String(30))
    prior_verification_json: Mapped[str] = mapped_column(Text)
    new_verification_json: Mapped[str] = mapped_column(Text)
    reverses_action_id: Mapped[str | None] = mapped_column(ForeignKey("review_actions.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class IndustryAssessment(Base):
    __tablename__ = "industry_assessments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    source_provider: Mapped[str] = mapped_column(String(80))
    source_record_id: Mapped[str] = mapped_column(String(200))
    rule_hash: Mapped[str] = mapped_column(String(64))
    industry_category: Mapped[str | None] = mapped_column(String(120))
    lead_priority: Mapped[str | None] = mapped_column(String(2))
    score: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(30))
    role: Mapped[str] = mapped_column(String(30))
    evidence_json: Mapped[str] = mapped_column(Text)
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (UniqueConstraint("source_provider", "source_record_id", "rule_hash", name="uq_assessment_rule"),)


class ScanJob(Base):
    __tablename__ = "scan_jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    job_key: Mapped[str] = mapped_column(String(64), unique=True)
    country_code: Mapped[str] = mapped_column(String(2))
    region: Mapped[str] = mapped_column(String(200))
    source_version: Mapped[str] = mapped_column(String(80))
    boundary_id: Mapped[str] = mapped_column(String(120))
    boundary_license: Mapped[str] = mapped_column(String(200))
    boundary_url: Mapped[str] = mapped_column(String(1000))
    boundary_wkt: Mapped[str] = mapped_column(Text)
    rule_hash: Mapped[str] = mapped_column(String(64))
    grid_size: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ScanTile(Base):
    __tablename__ = "scan_tiles"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    job_id: Mapped[str] = mapped_column(ForeignKey("scan_jobs.id"), index=True)
    col: Mapped[int] = mapped_column(Integer)
    row: Mapped[int] = mapped_column(Integer)
    bbox_json: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    scanned: Mapped[int] = mapped_column(Integer, default=0)
    inside: Mapped[int] = mapped_column(Integer, default=0)
    matched: Mapped[int] = mapped_column(Integer, default=0)
    new_companies: Mapped[int] = mapped_column(Integer, default=0)
    duplicates: Mapped[int] = mapped_column(Integer, default=0)
    reviews: Mapped[int] = mapped_column(Integer, default=0)
    excluded: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[int] = mapped_column(Integer, default=0)
    decoded_bytes: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("job_id", "col", "row", name="uq_scan_tile"),)
