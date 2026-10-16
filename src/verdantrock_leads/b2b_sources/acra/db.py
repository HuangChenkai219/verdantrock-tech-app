"""Additive staging schema; no fictitious business locations or map records."""
from uuid import uuid4
from sqlalchemy import String,Text,Integer,ForeignKey,UniqueConstraint
from sqlalchemy.orm import Mapped,mapped_column
from ...models import Base


def identifier() -> str:return str(uuid4())


class ACRARun(Base):
    __tablename__='acra_runs'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=identifier)
    authorization_id: Mapped[str]=mapped_column(String(100),unique=True)
    authorization_json: Mapped[str]=mapped_column(Text)
    plan_json: Mapped[str]=mapped_column(Text)
    status: Mapped[str]=mapped_column(String(40))
    started_at: Mapped[str]=mapped_column(String(80))
    ended_at: Mapped[str | None]=mapped_column(String(80))
    statistics_json: Mapped[str]=mapped_column(Text,default='{}')
    error_code: Mapped[str | None]=mapped_column(String(80))


class ACRACall(Base):
    __tablename__='acra_calls'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=identifier)
    run_id: Mapped[str]=mapped_column(ForeignKey('acra_runs.id'),index=True)
    sequence: Mapped[int]=mapped_column(Integer)
    operation: Mapped[str]=mapped_column(String(30))
    dataset_id: Mapped[str | None]=mapped_column(String(100))
    parameters_json: Mapped[str]=mapped_column(Text)
    status: Mapped[str]=mapped_column(String(40))
    http_status: Mapped[int | None]=mapped_column(Integer)
    response_bytes: Mapped[int]=mapped_column(Integer,default=0)
    started_at: Mapped[str]=mapped_column(String(80))
    ended_at: Mapped[str | None]=mapped_column(String(80))
    __table_args__=(UniqueConstraint('run_id','sequence',name='uq_acra_call_sequence'),)


class ACRACandidate(Base):
    __tablename__='acra_candidates'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=identifier)
    uen: Mapped[str]=mapped_column(String(20),unique=True)
    dto_json: Mapped[str]=mapped_column(Text)
    rights_json: Mapped[str]=mapped_column(Text)
    assessment_json: Mapped[str]=mapped_column(Text)
    suspected_links_json: Mapped[str]=mapped_column(Text,default='[]')
    company_id: Mapped[str | None]=mapped_column(ForeignKey('companies.internal_id'),unique=True)
    review_id: Mapped[str | None]=mapped_column(ForeignKey('review_queue.id'))
    status: Mapped[str]=mapped_column(String(40),default='staged')
    industry_confirmation: Mapped[str]=mapped_column(String(20),default='unknown')
    production_confirmation: Mapped[str]=mapped_column(String(20),default='unknown')
    factory_confirmation: Mapped[str]=mapped_column(String(20),default='unknown')
    sales_approval: Mapped[str]=mapped_column(String(20),default='pending')
    created_at: Mapped[str]=mapped_column(String(80))
    last_seen_at: Mapped[str]=mapped_column(String(80))


class ACRAObservation(Base):
    __tablename__='acra_observations'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=identifier)
    candidate_id: Mapped[str]=mapped_column(ForeignKey('acra_candidates.id'),index=True)
    run_id: Mapped[str | None]=mapped_column(ForeignKey('acra_runs.id'))
    fingerprint: Mapped[str]=mapped_column(String(64),unique=True)
    dto_json: Mapped[str]=mapped_column(Text)
    rights_json: Mapped[str]=mapped_column(Text)
    assessment_json: Mapped[str]=mapped_column(Text)
    observed_at: Mapped[str]=mapped_column(String(80))


class ACRAAction(Base):
    __tablename__='acra_actions'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=identifier)
    candidate_id: Mapped[str]=mapped_column(ForeignKey('acra_candidates.id'),index=True)
    action: Mapped[str]=mapped_column(String(30))
    actor: Mapped[str]=mapped_column(String(120))
    reason: Mapped[str]=mapped_column(Text)
    evidence_url: Mapped[str | None]=mapped_column(String(1000))
    before_json: Mapped[str]=mapped_column(Text)
    after_json: Mapped[str]=mapped_column(Text)
    reverses_id: Mapped[str | None]=mapped_column(ForeignKey('acra_actions.id'))
    created_at: Mapped[str]=mapped_column(String(80))
