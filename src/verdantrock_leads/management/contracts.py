"""Strict management inputs, additive to lead-http.v1. No executable source URLs."""
from datetime import datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from ..api.auth import Principal
from ..b2b_sources.models import SafeModel
from ..lead_collection.contracts import CollectionScope, LeadQuery
from ..worker.contracts import DailySchedule

Role = Literal['admin', 'researcher', 'sales', 'readonly']
Provider = Literal['sg_acra', 'osm', 'overture', 'google_places']


class EmployeeWrite(SafeModel):
    issuer: str = Field(pattern=r'^https://[^\s?#@]{1,200}$')
    subject: str = Field(min_length=1, max_length=200)
    display_name: str = Field(min_length=1, max_length=100)
    role: Role
    countries: list[str] = Field(min_length=1, max_length=50)
    enabled: bool = True

    @field_validator('countries')
    @classmethod
    def country_scope(cls, values):
        if not all(len(v)==2 and v.isascii() and v.isalpha() and v.isupper() for v in values) or len(values)!=len(set(values)):
            raise ValueError('invalid_country_scope')
        return values


class ProfileWrite(SafeModel):
    display_name: str = Field(min_length=1, max_length=100)
    locale: Literal['zh-CN','en','ms'] = 'zh-CN'
    theme: Literal['system','light','dark'] = 'system'
    timezone: str = Field(default='Asia/Singapore', max_length=80)

    @field_validator('timezone')
    @classmethod
    def zone(cls, value):
        try: ZoneInfo(value)
        except (ValueError, KeyError): raise ValueError('invalid_timezone') from None
        return value


class ConfigBase(SafeModel):
    enabled: bool = True


class CountryConfig(ConfigBase):
    code: str = Field(pattern=r'^[A-Z]{2}$')
    name: str = Field(min_length=1,max_length=100)


class RegionConfig(ConfigBase):
    country_code: str = Field(pattern=r'^[A-Z]{2}$')
    key: str = Field(pattern=r'^[a-zA-Z0-9_-]{1,80}$')
    name: str = Field(min_length=1,max_length=100)
    level: Literal['province','state','city','district']
    parent_id: str | None = Field(default=None,pattern=r'^[a-f0-9-]{36}$')
    bbox: tuple[float,float,float,float] | None = None

    @field_validator('bbox')
    @classmethod
    def bounds(cls,value):
        return LeadQuery(bbox=value).bbox


class IndustryConfig(ConfigBase):
    key: str = Field(pattern=r'^[a-zA-Z0-9_-]{1,80}$')
    name: str = Field(min_length=1,max_length=100)
    priority: int = Field(default=3,ge=1,le=3)


class KeywordConfig(ConfigBase):
    country_code: str = Field(pattern=r'^[A-Z]{2}$')
    industry: str = Field(min_length=1,max_length=80)
    language: str = Field(pattern=r'^[a-z]{2}(-[A-Z]{2})?$')
    terms: list[Annotated[str,Field(min_length=1,max_length=120)]] = Field(min_length=1,max_length=100)
    exclusions: list[Annotated[str,Field(min_length=1,max_length=120)]] = Field(default_factory=list,max_length=100)


class SearchRuleConfig(ConfigBase):
    country_code: str = Field(pattern=r'^[A-Z]{2}$')
    region: str = Field(min_length=1,max_length=80)
    industry: str = Field(min_length=1,max_length=80)
    providers: list[Provider] = Field(min_length=1,max_length=4)


class ProviderConfig(ConfigBase):
    provider: Provider
    country_code: str = Field(pattern=r'^[A-Z]{2}$')
    region: str | None = Field(default=None,max_length=80)
    industry: str | None = Field(default=None,max_length=80)
    priority: int = Field(default=100,ge=0,le=1000)
    purposes: list[Literal['registry_identity','place_discovery','facility_discovery','contact_evidence']] = Field(min_length=1,max_length=4)


class ExecutionPolicyConfig(ConfigBase):
    country_code: str = Field(pattern=r'^[A-Z]{2}$')
    region: str = Field(min_length=1,max_length=80)
    industry: str = Field(min_length=1,max_length=80)
    schedule: DailySchedule
    daily_runs: int = Field(ge=0,le=24)
    requests_per_run: int = Field(ge=0,le=10000)
    requests_per_day: int = Field(ge=0,le=10000)
    budget_microusd: int = Field(ge=0,le=100000000)

    @model_validator(mode='after')
    def limits(self):
        if self.requests_per_run>self.requests_per_day: raise ValueError('invalid_request_limits')
        return self


CONFIG_MODELS = dict(country=CountryConfig,region=RegionConfig,industry=IndustryConfig,
    keyword=KeywordConfig,search_rule=SearchRuleConfig,provider=ProviderConfig,execution_policy=ExecutionPolicyConfig)


class ConfigRef(SafeModel):
    id: UUID
    revision: str = Field(pattern=r'^\d+$')


class ConfigurationWrite(SafeModel):
    kind: Literal['country','region','industry','keyword','search_rule','provider','execution_policy']
    value: dict

    @model_validator(mode='after')
    def typed_value(self):
        self.value=CONFIG_MODELS[self.kind].model_validate(self.value).model_dump(mode='json')
        return self


class ConfigurationBatch(SafeModel):
    items: list[ConfigurationWrite] = Field(min_length=1,max_length=20)


class AuthorizationRequest(SafeModel):
    scope: CollectionScope
    kind: Literal['one_time','standing'] = 'standing'
    valid_from: datetime
    valid_until: datetime
    maximum_requests: int = Field(ge=0,le=10000)
    maximum_daily_requests: int = Field(ge=0,le=10000)
    maximum_cost_microusd: int = Field(ge=0,le=100000000)
    minimum_interval_seconds: int = Field(ge=1,le=31536000)
    source_version: str = Field(min_length=1,max_length=120)
    license_reference: str = Field(min_length=10,max_length=500)

    @model_validator(mode='after')
    def scope_limits(self):
        if self.valid_until<=self.valid_from or self.maximum_daily_requests>self.maximum_requests:
            raise ValueError('invalid_authorization_request')
        if not self.scope.providers or set(self.scope.providers)-{'sg_acra','osm','overture','google_places'}:
            raise ValueError('invalid_provider')
        return self


class ApprovalDecision(SafeModel):
    action: Literal['approve','reject','revoke']
    reason: str = Field(min_length=10,max_length=500)


class ExportRequest(SafeModel):
    mode: Literal['review','sales']
    query: LeadQuery
    expires_in_seconds: int = Field(default=900,ge=60,le=3600)

    @model_validator(mode='after')
    def bounded_scope(self):
        if self.query.country_code is None or self.query.provider not in {'sg_acra','overture'} or self.query.offset:
            raise ValueError('explicit_export_scope_required')
        return self


class LoginCallback(SafeModel):
    state: str = Field(min_length=32,max_length=256,repr=False)
    code: str = Field(min_length=32,max_length=256,repr=False)
