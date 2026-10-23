"""CRM v1 DTOs. No source permissions or employee roles are accepted from clients."""
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

Text = Annotated[str, Field(min_length=1, max_length=300)]
Country = Annotated[str, Field(pattern=r'^[A-Z]{2}$')]

class Dto(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

class ContactWrite(Dto):
    id: UUID | None = None
    name: Text
    email: str = Field(default='', max_length=254)
    phone: str = Field(default='', max_length=80)
    title: str = Field(default='', max_length=150)

class CustomerWrite(Dto):
    name: Text
    country_code: Country
    owner_id: UUID
    registration_id: str = Field(default='', max_length=80)
    website: str = Field(default='', max_length=500)
    address: str = Field(default='', max_length=1000)
    industry: str = Field(default='', max_length=150)
    status: Literal['prospect','active','inactive'] = 'prospect'
    notes: str = Field(default='', max_length=5000)
    contacts: list[ContactWrite] = Field(default_factory=list, max_length=50)

class FollowupWrite(Dto):
    customer_id: UUID
    content: str = Field(min_length=1, max_length=5000)
    due_at: AwareDatetime
    status: Literal['planned','completed'] = 'planned'
    followed_at: AwareDatetime | None = None
    owner_id: UUID | None = None
    method: Literal['phone','email','visit','meeting','other'] = 'other'
    next_plan: str = Field(default='', max_length=5000)
    next_due_at: AwareDatetime | None = None

class OpportunityWrite(Dto):
    owner_id: UUID | None = None
    customer_id: UUID
    title: Text
    amount: Decimal = Field(default=Decimal('0'),ge=0,le=Decimal('999999999999.99'),max_digits=14,decimal_places=2,allow_inf_nan=False)
    currency: str = Field(default='SGD',pattern=r'^[A-Z]{3}$')
    stage: Literal['prospecting','qualified','proposal','negotiation','won','lost'] = 'prospecting'
    close_reason: str = Field(default='', max_length=1000)
    notes: str = Field(default='', max_length=5000)
    expected_close_at: AwareDatetime | None = None

class ExportWrite(Dto):
    country_code: Country
    kind: Literal['customers','followups','opportunities'] = 'customers'
    limit: int = Field(default=500,ge=1,le=1000)
    customer_id: UUID | None = None

class LeadLinkPreview(Dto):
    lead_id: UUID

class LeadLinkWrite(Dto):
    lead_id: UUID
    customer_id: UUID | None = None
    owner_id: UUID | None = None
    confirmed: bool
    reason: str = Field(min_length=1,max_length=1000)

class UnlinkWrite(Dto):
    reason: str = Field(min_length=1,max_length=1000)
