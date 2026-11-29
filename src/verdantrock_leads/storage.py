"""Transactional, idempotent SQLAlchemy persistence."""
import json
from pathlib import Path
from sqlalchemy import create_engine, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from .dedupe import decide
from .multi_source.policy import require_central, require_fields
from .cleaning import normalize_name, website_domain
from .models import (BusinessLocation, Company, IndustryAssessment, MatchResult,
                     PlaceRecord, ReviewItem, SourceRecord, utcnow)


def make_engine(url: str) -> Engine:
    if not url.startswith("sqlite:///"):
        raise ValueError("Phase one supports SQLite URLs only")
    db_path = Path(url.removeprefix("sqlite:///"))
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url, future=True)
    return engine


def add_review(session: Session, record: PlaceRecord, reason: str,
               evidence: list[str], candidate: Company | None = None, *, field_policies: dict | None = None) -> bool:
    require_central(record.source_provider)
    if field_policies is not None:
        require_fields(record.source_provider,set(record.model_dump()) | {"evidence"},"central",field_policies)
    exists = session.scalar(select(ReviewItem.id).where(
        ReviewItem.source_provider == record.source_provider,
        ReviewItem.source_record_id == record.source_record_id,
        ReviewItem.reason == reason))
    if exists:
        return False
    details = {"company_name": record.company_name, "country_code": record.country_code,
               "region": record.region, "address": record.address,
               "latitude": record.latitude, "longitude": record.longitude,
               "website": record.website, "source_version": record.source_version,
               "source_dataset": record.source_dataset,
               "source_url": record.source_url, "source_license": record.source_license,
               "basic_category": record.basic_category, "taxonomy": record.taxonomy,
               "source_metadata": record.model_dump(mode="json")["source_metadata"],
               "evidence": evidence}
    session.add(ReviewItem(source_provider=record.source_provider, source_record_id=record.source_record_id,
                           candidate_company_id=candidate.internal_id if candidate else None,
                           reason=reason, evidence_json=json.dumps(details)))
    return True


def record_assessment(session: Session, record: PlaceRecord, match: MatchResult, rule_hash: str,
                      *, field_policies: dict | None = None) -> None:
    require_central(record.source_provider)
    if field_policies is not None:
        require_fields(record.source_provider,set(record.model_dump()) | set(match.model_dump()),"central",field_policies)
    existing = session.scalar(select(IndustryAssessment).where(
        IndustryAssessment.source_provider == record.source_provider,
        IndustryAssessment.source_record_id == record.source_record_id,
        IndustryAssessment.rule_hash == rule_hash))
    if existing:
        return
    session.add(IndustryAssessment(source_provider=record.source_provider,
                                   source_record_id=record.source_record_id, rule_hash=rule_hash,
                                   industry_category=match.industry_category,
                                   lead_priority=match.lead_priority, score=match.match_score,
                                   status=match.status, role=match.role,
                                   evidence_json=json.dumps({"evidence": match.evidence,
                                                             "reason": match.decision_reason}, ensure_ascii=False)))


def persist(session: Session, record: PlaceRecord, match: MatchResult, *,
            field_policies: dict | None = None, allow_merge=True) -> str:
    require_central(record.source_provider)
    if field_policies is not None:
        require_fields(record.source_provider,set(record.model_dump()) | set(match.model_dump()),"central",field_policies)
    decision, company, reason = decide(session, record)
    if decision == 'merge' and not allow_merge:
        decision = 'review'
        reason = 'location_match_requires_review'
    if decision == "review":
        add_review(session, record, reason, match.evidence, company, field_policies=field_policies)
        return "review"
    now = utcnow()
    if decision == "same_source":
        source = session.scalar(select(SourceRecord).where(
            SourceRecord.source_provider == record.source_provider,
            SourceRecord.source_record_id == record.source_record_id))
        source.last_seen_at = now
        source.source_version = record.source_version
        source.source_dataset = record.source_dataset
        source.source_license = record.source_license
        source.source_url = record.source_url
        source.source_confidence = record.confidence
        source.basic_category = record.basic_category
        source.taxonomy_json = json.dumps(record.taxonomy, ensure_ascii=False)
        source.source_metadata_json = json.dumps(record.model_dump(mode="json")["source_metadata"], ensure_ascii=False)
        source.source_updated_at = record.source_updated_at
        source.operating_status = record.operating_status
        company.last_seen_at = now
        company.updated_at = now
        return "duplicate"
    if company is None:
        company = Company(company_name=record.company_name, normalized_name=normalize_name(record.company_name),
                          country_code=record.country_code, region=record.region, city=record.city,
                          website=record.website, website_domain=website_domain(record.website), phone=record.phone,
                          email=record.email, industry_category=match.industry_category,
                          original_category=record.basic_category or (record.taxonomy[-1] if record.taxonomy else None),
                          lead_priority=match.lead_priority, match_score=match.match_score,
                          verification_status="unverified")
        session.add(company)
        session.flush()
        outcome = "new"
    else:
        company.last_seen_at = now
        company.updated_at = now
        if match.match_score > company.match_score:
            company.match_score = match.match_score
            company.industry_category = match.industry_category
            company.lead_priority = match.lead_priority
        outcome = "updated"
    location = BusinessLocation(company_id=company.internal_id, address=record.address,
                                region=record.region, city=record.city,
                                latitude=record.latitude, longitude=record.longitude)
    session.add(location)
    session.flush()
    session.add(SourceRecord(company_id=company.internal_id, location_id=location.id,
                             source_provider=record.source_provider, source_record_id=record.source_record_id,
                             source_version=record.source_version, source_dataset=record.source_dataset,
                             source_license=record.source_license, source_url=record.source_url,
                             original_category=record.basic_category or (record.taxonomy[-1] if record.taxonomy else None),
                             evidence_json=json.dumps(match.evidence), dedupe_reason=reason,
                             source_confidence=record.confidence, basic_category=record.basic_category,
                             taxonomy_json=json.dumps(record.taxonomy, ensure_ascii=False),
                             source_metadata_json=json.dumps(record.model_dump(mode="json")["source_metadata"], ensure_ascii=False),
                             source_updated_at=record.source_updated_at,
                             operating_status=record.operating_status))
    return outcome
