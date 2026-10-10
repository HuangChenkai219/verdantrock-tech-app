"""Separate source-data confidence from industry relevance and commercial value."""
import json
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Company, CompanyVerification, IndustryAssessment, SourceRecord


KNOWN_LICENSES = {"CDLA-Permissive-2.0", "Apache-2.0", "CC0-1.0"}


def license_status(source: SourceRecord | None) -> str:
    if source is None:
        return "unknown"
    licenses = [source.source_license]
    if source.source_metadata_json:
        try:
            metadata = json.loads(source.source_metadata_json)
            licenses = [item.get("license") for item in metadata if isinstance(item, dict)] or licenses
        except (ValueError, TypeError):
            return "unknown"
    if any(not value for value in licenses):
        return "unknown"
    return "known_overture_places" if all(value in KNOWN_LICENSES for value in licenses) else "needs_license_review"


def _age_score(value: datetime | None) -> int | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    days = max(0, (datetime.now(timezone.utc) - value).days)
    return 100 if days <= 90 else 75 if days <= 365 else 50 if days <= 730 else 25


def evaluate_company(session: Session, company: Company) -> dict:
    sources = session.scalars(select(SourceRecord).where(SourceRecord.company_id == company.internal_id)).all()
    source = max(sources, key=lambda row: row.extracted_at) if sources else None
    license_states = [license_status(row) for row in sources]
    combined_license_status = ("unknown" if not sources or "unknown" in license_states else
                               "needs_license_review" if "needs_license_review" in license_states else
                               "known_overture_places")
    verification = session.get(CompanyVerification, company.internal_id)
    assessment = None
    if source:
        assessment = session.scalar(select(IndustryAssessment).where(
            IndustryAssessment.source_provider == source.source_provider,
            IndustryAssessment.source_record_id == source.source_record_id)
            .order_by(IndustryAssessment.measured_at.desc()))
    location = company.locations[0] if company.locations else None
    industry_score = assessment.score if assessment else company.match_score
    industry_status = assessment.status if assessment else "legacy_unverified"
    identity = 45 if source and company.company_name else None
    if identity is not None:
        identity += 15 if company.website_domain else 0
        identity += 10 if location and location.address else 0
        identity += 10 if len(sources) >= 2 else 0
    geo = None
    if location:
        geo = 40 + (20 if location.address else 0) + (20 if location.region else 0) + (20 if location.city else 0)
    contact = 33 * sum(bool(value) for value in (company.website, company.phone, company.email))
    source_trust = 60 if source and source.source_provider == "overture" else None
    freshness = _age_score(source.source_updated_at if source else None)
    overture_existence = (round(source.source_confidence * 100) if source and
                          source.source_confidence is not None else None)
    human_existence = (100 if verification and verification.existence == "confirmed" else
                       0 if verification and verification.existence == "rejected" else None)
    weighted = [(identity, 35), (source_trust, 20), (overture_existence, 25), (human_existence, 20)]
    known_weight = sum(weight for value, weight in weighted if value is not None)
    truth = (round(sum(value * weight for value, weight in weighted if value is not None) / known_weight)
             if known_weight else None)
    return {"internal_id": company.internal_id, "company_name": company.company_name,
            "industry_match_confidence": industry_score, "industry_match_status": industry_status,
            "business_value_score": None, "identity_confidence": identity,
            "geo_completeness": geo, "contact_completeness": contact,
            "contact_not_observed": [name for name, value in
                                     (("website", company.website), ("phone", company.phone), ("email", company.email))
                                     if not value],
            "source_trust": source_trust, "freshness": freshness,
            "overture_existence_signal": overture_existence,
            "truth_confidence_index": truth, "truth_confidence_evidence_coverage": known_weight,
            "human_review": {key: getattr(verification, key) if verification else "unknown"
                             for key in ("industry_relevance", "existence", "contact", "purchase_need")},
            "license_status": combined_license_status,
            "sales_export_eligible": bool(source and combined_license_status == "known_overture_places" and
                                          verification and verification.industry_relevance == "confirmed" and
                                          verification.existence == "confirmed")}


def quality_report(session: Session) -> dict:
    companies = session.scalars(select(Company).order_by(Company.company_name)).all()
    items = [evaluate_company(session, company) for company in companies]
    return {"company_count": len(items),
            "industry_confirmed": sum(x["human_review"]["industry_relevance"] == "confirmed" for x in items),
            "existence_confirmed": sum(x["human_review"]["existence"] == "confirmed" for x in items),
            "contact_confirmed": sum(x["human_review"]["contact"] == "confirmed" for x in items),
            "purchase_need_confirmed": sum(x["human_review"]["purchase_need"] == "confirmed" for x in items),
            "unknown_license": sum(x["license_status"] != "known_overture_places" for x in items),
            "sales_export_eligible": sum(x["sales_export_eligible"] for x in items),
            "companies": items}
