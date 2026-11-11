"""Typed budget-only references. These records confer no execution authority."""
from datetime import timezone
import re
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, ValidationError, model_validator

from ..b2b_sources.models import SafeModel
from ..lead_collection.contracts import fingerprint
from ..management.standing_contracts import (
    BudgetTerms, Country, Identifier, Money, Names, Regions, Revision, Subjects, Validity, VersionRef,
)
from ..multi_source.types import ProviderError

DIMENSIONS = frozenset({'company','provider','account','dataset','country','region','employee',
                        'grant','task','run','plan','manual'})
FILTERS = DIMENSIONS | {'grant_revision','usage','operation'}
STATES = {
    'RESERVED': {'SEND_INTENT','UNKNOWN','RELEASED'},
    'SEND_INTENT': {'HANDED_OFF','UNKNOWN','RELEASED'},
    'HANDED_OFF': {'CONFIRMED','UNKNOWN'},
    'UNKNOWN': {'CONFIRMED','RELEASED'},
    'CONFIRMED': {'SETTLED'},
    'RELEASED': set(),
    'SETTLED': set(),
}


def identifier(value):
    if not isinstance(value,str) or not re.fullmatch(r'[a-z0-9][a-z0-9_.:-]{0,79}',value):
        raise ProviderError('invalid_budget_input')
    return value


def uuid_text(value):
    try:
        if str(UUID(value)) == value:
            return value
    except (ValueError,AttributeError,TypeError):
        pass
    raise ProviderError('invalid_budget_input')


def sha256_text(value):
    if not isinstance(value,str) or not re.fullmatch(r'[a-f0-9]{64}',value):
        raise ProviderError('invalid_budget_input')
    return value


def parse(model,value):
    try:
        return model.model_validate(value)
    except ValidationError:
        raise ProviderError('invalid_budget_input') from None


LimitCount = Annotated[int, Field(strict=True,ge=0,le=1_000_000)]


class Limit(SafeModel):
    requests_daily: LimitCount | None = None
    requests_monthly: LimitCount | None = None
    requests_total: LimitCount | None = None
    cost_daily_microusd: Money | None = None
    cost_monthly_microusd: Money | None = None
    cost_total_microusd: Money | None = None
    concurrency: Annotated[int,Field(strict=True,ge=0,le=10000)] | None = None

    @model_validator(mode='after')
    def bounded(self):
        if all(v is None for v in self.model_dump().values()):
            raise ValueError('empty_limit')
        return self


class SyntheticGrant(Validity):
    synthetic: Literal[True]
    id: UUID
    revision: Revision
    policy_revision: Revision
    provider: Identifier
    product: Identifier
    dataset: Identifier
    price_version: Identifier
    regions: Regions
    subjects: Subjects
    publications: Annotated[list[VersionRef],Field(min_length=1,max_length=50)]
    operations: Names
    budget: BudgetTerms

    @classmethod
    def from_standing(cls, snapshot, evidence):
        """Read a D26.2 synthetic snapshot; no Owner decision or execution reference is issued."""
        def verified(value):
            return (value.get('synthetic') is True and value.get('executable') is False
                    and value.get('real_network_enabled') is False and value.get('worker_execution_ref') is None
                    and value.get('schema')=='standing_source_authorization.v1'
                    and value.get('sha256')==fingerprint({k:v for k,v in value.items() if k!='sha256'}))

        if not verified(snapshot) or not verified(evidence) or snapshot.get('status')!='Active':
            raise ProviderError('budget_scope_denied')
        terms=snapshot['terms']
        if (terms['evidence']!={key:evidence[key] for key in ('id','revision','sha256')}
                or snapshot['source']!=evidence['source']):
            raise ProviderError('budget_scope_denied')
        provider,product,dataset=snapshot['source']
        return parse(cls,dict(synthetic=True,id=snapshot['id'],revision=snapshot['revision'],
            policy_revision=snapshot['owner_policy_revision'],provider=provider,product=product,dataset=dataset,
            price_version=evidence['evidence']['price_version'],
            **{key:terms[key] for key in ('regions','subjects','publications','operations','budget','valid_from','valid_until')}))


class BudgetBinding(SafeModel):
    company: Identifier
    provider: Identifier
    product: Identifier
    account: Identifier
    dataset: Identifier
    country: Country
    region: Identifier
    employee: UUID
    role: Literal['admin','researcher']
    task: Identifier
    run: Identifier
    trigger: Literal['manual','automatic']
    plan: Identifier | None = None
    publication_id: UUID
    publication_revision: Revision
    grant: SyntheticGrant

    @model_validator(mode='after')
    def trigger_shape(self):
        if (self.trigger=='automatic') != (self.plan is not None):
            raise ValueError('plan_required_for_automatic')
        return self

    def validate_scope(self, company, now, operation):
        grant=self.grant
        if (self.company!=company or (self.provider,self.product,self.dataset)!=(grant.provider,grant.product,grant.dataset)
                or self.region not in grant.regions.get(self.country, [])
                or (self.employee not in grant.subjects.employees and self.role not in grant.subjects.roles)
                or not any((p.id,p.revision)==(self.publication_id,self.publication_revision) for p in grant.publications)
                or operation not in grant.operations or not grant.valid_from<=now<grant.valid_until):
            raise ProviderError('budget_scope_denied')


def utc(clock):
    value=clock()
    if value.tzinfo is None or value.utcoffset() is None:
        raise ProviderError('invalid_budget_input')
    return value.astimezone(timezone.utc)
