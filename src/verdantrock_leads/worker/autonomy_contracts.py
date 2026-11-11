"""Closed D18 offline commands. Identity and storage paths never come from clients."""
from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from pydantic import Field, field_validator, model_validator

from ..b2b_sources.models import SafeModel

Identifier = Annotated[str, Field(min_length=1, max_length=100)]
Reason = Annotated[str, Field(min_length=3, max_length=500)]


class CollectionSchedule(SafeModel):
    enabled: bool = False
    timezone: str = Field(default='UTC', max_length=80)
    local_times: list[Annotated[str, Field(pattern=r'^\d\d:\d\d:\d\d$')]] = Field(min_length=1, max_length=24)

    @field_validator('timezone')
    @classmethod
    def zone(cls, value):
        try: ZoneInfo(value)
        except (ValueError, KeyError): raise ValueError('invalid_timezone') from None
        return value

    @field_validator('local_times')
    @classmethod
    def times(cls, values):
        if len(values) != len(set(values)): raise ValueError('duplicate_time')
        for value in values:
            h, m, s = map(int, value.split(':'))
            if h > 23 or m > 59 or s > 59: raise ValueError('invalid_time')
        return sorted(values)


class CountryTarget(SafeModel):
    country_code: str = Field(pattern=r'^[A-Z]{2}$')
    regions: list[Identifier] = Field(default_factory=list, max_length=20)


class TaskDefinition(SafeModel):
    name: str = Field(min_length=1, max_length=100)
    targets: list[CountryTarget] = Field(min_length=1, max_length=20)
    industry_id: Identifier
    keyword_ids: list[Identifier] = Field(default_factory=list, max_length=100)
    provider_ids: list[Identifier] = Field(min_length=1, max_length=10)
    target_new_valid: int = Field(ge=1, le=100000)
    max_requests: int = Field(ge=0, le=100000)
    max_cost_microusd: int = Field(ge=0, le=1000000000)
    daily_max_requests: int = Field(ge=0, le=100000)
    daily_max_cost_microusd: int = Field(ge=0, le=1000000000)
    schedule: CollectionSchedule

    @model_validator(mode='after')
    def unique(self):
        for values in ([t.country_code for t in self.targets], self.keyword_ids, self.provider_ids,
                       *[t.regions for t in self.targets]):
            if len(values) != len(set(values)): raise ValueError('duplicate_selection')
        if self.daily_max_requests > self.max_requests or self.daily_max_cost_microusd > self.max_cost_microusd:
            raise ValueError('invalid_daily_budget')
        return self


class OfflineGrant(SafeModel):
    employee_id: Identifier
    countries: list[Annotated[str, Field(pattern=r'^[A-Z]{2}$')]] = Field(min_length=1, max_length=50)
    provider_ids: list[Identifier] = Field(min_length=1, max_length=10)
    valid_from: datetime
    valid_until: datetime
    max_requests: int = Field(ge=0, le=100000)
    daily_max_requests: int = Field(ge=0, le=100000)
    max_cost_microusd: int = Field(ge=0, le=1000000000)
    daily_max_cost_microusd: int = Field(ge=0, le=1000000000)
    maximum_runs: int = Field(ge=1, le=100000)
    reason: Reason

    @model_validator(mode='after')
    def scope(self):
        if not self.valid_from.tzinfo or not self.valid_until.tzinfo or self.valid_until <= self.valid_from:
            raise ValueError('invalid_validity')
        if len(set(self.countries)) != len(self.countries) or len(set(self.provider_ids)) != len(self.provider_ids):
            raise ValueError('duplicate_selection')
        if self.daily_max_requests > self.max_requests or self.daily_max_cost_microusd > self.max_cost_microusd:
            raise ValueError('invalid_daily_budget')
        return self


class TaskAction(SafeModel):
    reason: Reason = 'Employee requested control'
    schedule: CollectionSchedule | None = None


class ReasonBody(SafeModel):
    reason: Reason


class EmergencyBody(ReasonBody):
    provider: str = Field(default='*', pattern=r'^(\*|fixture|fixture_b|sg_acra|osm|overture|google_places)$')
    stopped: bool
