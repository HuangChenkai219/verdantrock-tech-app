"""Bounded proposals and additive field provenance tables."""
from datetime import datetime
from typing import Literal
from uuid import uuid4
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import String, Text, Float, ForeignKey, DateTime, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from ..models import Base, utcnow


FIELDS = ('company_name','website','country_code','region','city','address','phone','email',
          'industry_category','products','business_role','factory_evidence')


class Proposal(BaseModel):
    model_config = ConfigDict(extra='forbid', hide_input_in_errors=True)
    company_id: str
    business_location_id: str | None = None
    field_name: Literal['company_name','website','country_code','region','city','address','phone','email',
                        'industry_category','products','business_role','factory_evidence']
    field_value: str = Field(min_length=1,max_length=1000)
    source_provider: str
    source_url: str = Field(max_length=1000)
    observed_at: datetime = Field(default_factory=utcnow)
    license_status: Literal['permitted','unknown','denied'] = 'unknown'
    rights_basis: str = Field(min_length=1,max_length=1000)
    permission_id: str | None = None
    reviewer: str | None = Field(default=None,max_length=120)
    confidence: float = Field(ge=0,le=1)
    notes: str = Field(default='',max_length=1000)


class FieldEvidence(Base):
    __tablename__='field_evidence'
    evidence_id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    fingerprint: Mapped[str]=mapped_column(String(64),unique=True)
    company_id: Mapped[str]=mapped_column(ForeignKey('companies.internal_id'),index=True)
    business_location_id: Mapped[str | None]=mapped_column(ForeignKey('business_locations.id'))
    field_name: Mapped[str]=mapped_column(String(80))
    field_value: Mapped[str]=mapped_column(Text)
    source_provider: Mapped[str]=mapped_column(String(80))
    source_url: Mapped[str]=mapped_column(String(1000))
    observed_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)
    verified_at: Mapped[datetime | None]=mapped_column(DateTime(timezone=True))
    verification_status: Mapped[str]=mapped_column(String(30),default='pending')
    confidence: Mapped[float]=mapped_column(Float)
    license_status: Mapped[str]=mapped_column(String(30))
    rights_basis: Mapped[str]=mapped_column(Text)
    permission_id: Mapped[str | None]=mapped_column(ForeignKey('website_permissions.id'))
    reviewer: Mapped[str | None]=mapped_column(String(120))
    notes: Mapped[str]=mapped_column(Text,default='')


class CompanyFact(Base):
    __tablename__='company_facts'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    company_id: Mapped[str]=mapped_column(ForeignKey('companies.internal_id'),index=True)
    scope: Mapped[str]=mapped_column(String(36),default='company')
    field_name: Mapped[str]=mapped_column(String(80))
    field_value: Mapped[str]=mapped_column(Text)
    evidence_id: Mapped[str]=mapped_column(ForeignKey('field_evidence.evidence_id'))
    updated_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)
    __table_args__=(UniqueConstraint('company_id','scope','field_name',name='uq_company_fact_scope'),)


class FieldAction(Base):
    __tablename__='field_actions'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    operation_id: Mapped[str]=mapped_column(String(100),unique=True)
    evidence_id: Mapped[str]=mapped_column(ForeignKey('field_evidence.evidence_id'),index=True)
    action: Mapped[str]=mapped_column(String(30))
    actor: Mapped[str]=mapped_column(String(120))
    reason: Mapped[str]=mapped_column(Text)
    before_json: Mapped[str]=mapped_column(Text)
    after_json: Mapped[str]=mapped_column(Text)
    reverses_action_id: Mapped[str | None]=mapped_column(ForeignKey('field_actions.id'))
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)


class WebsitePermission(Base):
    __tablename__='website_permissions'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    company_id: Mapped[str]=mapped_column(ForeignKey('companies.internal_id'),index=True)
    website_url: Mapped[str]=mapped_column(String(1000))
    discovery_provider: Mapped[str]=mapped_column(String(80))
    identity_status: Mapped[str]=mapped_column(String(30),default='pending')
    access_status: Mapped[str]=mapped_column(String(30),default='unknown')
    storage_status: Mapped[str]=mapped_column(String(30),default='unknown')
    rights_basis: Mapped[str]=mapped_column(Text,default='')
    terms_url: Mapped[str | None]=mapped_column(String(1000))
    actor: Mapped[str | None]=mapped_column(String(120))
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)
    __table_args__=(UniqueConstraint('company_id','website_url',name='uq_website_company_url'),)


class EnrichmentRun(Base):
    __tablename__='enrichment_runs'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    company_id: Mapped[str]=mapped_column(ForeignKey('companies.internal_id'),index=True)
    status: Mapped[str]=mapped_column(String(40))
    started_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)
    ended_at: Mapped[datetime | None]=mapped_column(DateTime(timezone=True))
    metrics_json: Mapped[str]=mapped_column(Text,default='{}')


class WebsiteAction(Base):
    __tablename__='website_actions'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    website_id: Mapped[str]=mapped_column(ForeignKey('website_permissions.id'),index=True)
    action: Mapped[str]=mapped_column(String(40))
    actor: Mapped[str]=mapped_column(String(120))
    reason: Mapped[str]=mapped_column(Text)
    before_json: Mapped[str]=mapped_column(Text)
    after_json: Mapped[str]=mapped_column(Text)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)
