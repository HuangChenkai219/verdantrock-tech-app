"""Project live, reviewed website fields without fetching or copying content."""

from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
import re
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..b2b_sources.models import RightsGrant, SafeModel
from ..models import Company
from .contacts import valid_email
from .evidence import EvidenceManager
from .http import validate_url
from .models import CompanyFact, FieldEvidence, Proposal, WebsitePermission


class WebsiteProjectionPermission(SafeModel):
    """Server-owned grant for an exact WebsitePermission, without collection authority."""

    grant: RightsGrant
    retention_days: int = Field(ge=1, le=365)


class WebsiteFieldObservation(SafeModel):
    evidence_id: str
    field_name: str
    field_value: str = Field(repr=False)
    source_url: str = Field(repr=False)
    observed_at: datetime
    verification_status: Literal['approved'] = 'approved'
    business_location_id: str | None
    permission_id: str
    expires_at: datetime


def _utc(value: datetime) -> datetime:
    # SQLite SQLAlchemy round trips UTC without retaining the tzinfo.
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _current_expiry(permission, company, site, evidence, now):
    grant = permission.grant
    if (grant.provider_id != 'official_website' or grant.product_id != 'company_public_profile'
            or grant.dataset_id != site.id or site.company_id != company.internal_id
            or grant.contract_reference != site.rights_basis or grant.license_url != site.terms_url
            or company.country_code not in grant.countries or 'legal_entity' not in grant.identity_kinds
            or evidence.field_name not in grant.fields or grant.restricted_for_marketing
            or grant.reviewed_at > now or grant.expires_at is None
            or any(value != 'permitted' for value in (grant.commercial_internal, grant.b2b_prospecting, grant.retention))
            or site.identity_status != 'human_confirmed' or evidence.rights_basis != site.rights_basis
            or evidence.verified_at is None or not evidence.reviewer):
        return None
    observed = _utc(evidence.observed_at)
    if not observed <= _utc(evidence.verified_at) <= now:
        return None
    expires = min(_utc(grant.expires_at), observed + timedelta(days=permission.retention_days))
    return expires if expires > now else None


def _business_value(evidence, company, site):
    host = urlsplit(validate_url(site.website_url)).hostname
    source = urlsplit(validate_url(evidence.source_url)).hostname
    if not host or not source or host.removeprefix('www.') != source.removeprefix('www.'):
        return False
    if evidence.field_name == 'website':
        value_host = urlsplit(validate_url(evidence.field_value)).hostname
        return bool(value_host and value_host.removeprefix('www.') == host.removeprefix('www.'))
    if evidence.field_name == 'email':
        return valid_email(evidence.field_value, host)
    if evidence.field_name == 'phone':
        # Current pilot display permits reviewed Singapore fixed lines only.
        return company.country_code == 'SG' and bool(re.fullmatch(r'\+656[0-9]{7}', evidence.field_value))
    return True


def project_website_evidence(
    session: Session,
    company_id: str,
    permissions: Mapping[str, WebsiteProjectionPermission],
    *,
    now: datetime | None = None,
) -> list[WebsiteFieldObservation]:
    """Read reviewed current facts only, with finite rights and no raw-Company fallback."""
    if not permissions or not (company := session.get(Company, company_id)):
        return []
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError('timezone_required')
    rows = session.execute(select(CompanyFact, FieldEvidence, WebsitePermission)
        .join(FieldEvidence, FieldEvidence.evidence_id == CompanyFact.evidence_id)
        .join(WebsitePermission, WebsitePermission.id == FieldEvidence.permission_id)
        .where(CompanyFact.company_id == company_id, FieldEvidence.company_id == company_id,
               FieldEvidence.source_provider == 'official_website', FieldEvidence.verification_status == 'approved',
               CompanyFact.field_name == FieldEvidence.field_name, CompanyFact.field_value == FieldEvidence.field_value)
        .order_by(FieldEvidence.field_name, FieldEvidence.evidence_id)).all()
    manager = EvidenceManager(session)
    results = []
    for fact, evidence, site in rows:
        permission = permissions.get(site.id)
        if not permission or fact.scope != (evidence.business_location_id or 'company'):
            continue
        expires_at = _current_expiry(permission, company, site, evidence, now)
        if not expires_at:
            continue
        try:
            proposal = Proposal(**{key: getattr(evidence, key) for key in Proposal.model_fields})
            manager._validate(proposal)
            if not _business_value(evidence, company, site):
                continue
        except ValueError:
            continue
        results.append(WebsiteFieldObservation(evidence_id=evidence.evidence_id, field_name=evidence.field_name,
            field_value=evidence.field_value, source_url=evidence.source_url, observed_at=_utc(evidence.observed_at),
            business_location_id=evidence.business_location_id, permission_id=site.id, expires_at=expires_at))
    return results
