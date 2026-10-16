"""Audited human review operations; source assertions remain distinct."""
import csv
import json
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Company, CompanyVerification, IndustryAssessment, ReviewAction, ReviewItem, SourceRecord, utcnow


DIMENSIONS = ("industry_relevance", "existence", "contact", "purchase_need")
VALUES = ("unknown", "confirmed", "rejected")
UNKNOWN = {key: "unknown" for key in DIMENSIONS}


def _linked_company(session: Session, item: ReviewItem) -> Company | None:
    source = session.scalar(select(SourceRecord).where(
        SourceRecord.source_provider == item.source_provider,
        SourceRecord.source_record_id == item.source_record_id))
    if source:return session.get(Company, source.company_id)
    if item.source_provider=='sg_acra' and item.candidate_company_id:
        from .b2b_sources.acra.service import approved_link
        registration=approved_link(session,item.candidate_company_id)
        if registration and registration.uen==item.source_record_id:
            return session.get(Company,item.candidate_company_id)
    return None


def _snapshot(session: Session, item: ReviewItem) -> dict[str, str]:
    linked = _linked_company(session, item)
    verification = session.get(CompanyVerification, linked.internal_id) if linked else None
    if verification:
        return {key: getattr(verification, key) for key in DIMENSIONS}
    latest = session.scalar(select(ReviewAction).where(ReviewAction.review_id == item.id)
                            .order_by(ReviewAction.created_at.desc(), ReviewAction.id.desc()))
    return json.loads(latest.new_verification_json) if latest else dict(UNKNOWN)


def review_detail(session: Session, review_id: str) -> dict:
    item = session.get(ReviewItem, review_id)
    if not item:
        raise ValueError(f"Review item not found: {review_id}")
    company = _linked_company(session, item)
    source = session.scalar(select(SourceRecord).where(
        SourceRecord.source_provider == item.source_provider,
        SourceRecord.source_record_id == item.source_record_id))
    original = json.loads(item.evidence_json)
    fallback = original if isinstance(original, dict) else {}
    source_metadata = json.loads(source.source_metadata_json) if source and source.source_metadata_json else fallback.get("source_metadata")
    assessment = session.scalar(select(IndustryAssessment).where(
        IndustryAssessment.source_provider == item.source_provider,
        IndustryAssessment.source_record_id == item.source_record_id)
        .order_by(IndustryAssessment.measured_at.desc()))
    actions = session.scalars(select(ReviewAction).where(ReviewAction.review_id == review_id)
                              .order_by(ReviewAction.created_at, ReviewAction.id)).all()
    return {"review_id": item.id, "status": item.status, "reason": item.reason,
            "source_provider": item.source_provider, "source_record_id": item.source_record_id,
            "company_id": company.internal_id if company else None,
            "candidate_company_id": item.candidate_company_id,
            "company_name": company.company_name if company else fallback.get("company_name"),
            "industry_category": company.industry_category if company else None,
            "legacy_match_score": company.match_score if company else None,
            "source_version": source.source_version if source else fallback.get("source_version"),
            "source_dataset": source.source_dataset if source else fallback.get("source_dataset") or (
                source_metadata[0].get("dataset") if source_metadata else None),
            "source_license": source.source_license if source else fallback.get("source_license"),
            "source_url": source.source_url if source else fallback.get("source_url"),
            "source_taxonomy": json.loads(source.taxonomy_json) if source and source.taxonomy_json else fallback.get("taxonomy"),
            "source_metadata": source_metadata,
            "original_evidence": original,
            "industry_assessment": ({"score": assessment.score, "status": assessment.status,
                                     "role": assessment.role, "industry_category": assessment.industry_category,
                                     "lead_priority": assessment.lead_priority,
                                     "rule_hash": assessment.rule_hash,
                                     "evidence": json.loads(assessment.evidence_json)} if assessment else None),
            "verification": _snapshot(session, item),
            "history": [{"action_id": row.id, "operation_id": row.operation_id, "action": row.action,
                         "actor": row.actor, "reason": row.reason, "evidence_url": row.evidence_url,
                         "evidence_note": row.evidence_note, "created_at": row.created_at.isoformat(),
                         "prior_status": row.prior_status, "new_status": row.new_status,
                         "reverses_action_id": row.reverses_action_id} for row in actions]}


def apply_action(session: Session, review_id: str, action: str, actor: str, reason: str,
                 *, evidence_url: str | None = None, evidence_note: str | None = None,
                 operation_id: str | None = None, expected_status: str | None = None,
                 dimension: str | None = None, value: str | None = None,
                 target_action_id: str | None = None) -> ReviewAction:
    item = session.get(ReviewItem, review_id)
    if not item:
        raise ValueError(f"Review item not found: {review_id}")
    if not actor or not actor.strip() or not reason or not reason.strip():
        raise ValueError("actor and reason are required")
    operation_id = operation_id or str(uuid4())
    if session.scalar(select(ReviewAction.id).where(ReviewAction.operation_id == operation_id)):
        raise ValueError(f"Duplicate operation_id: {operation_id}")
    if expected_status is not None and item.status != expected_status:
        raise ValueError(f"Status conflict: expected {expected_status}, found {item.status}")
    if evidence_url:
        parsed = urlparse(evidence_url)
        if parsed.scheme != "https" or not parsed.hostname or len(evidence_url) > 1000:
            raise ValueError("evidence_url must be a public HTTPS URL")
    prior_status = item.status
    prior = _snapshot(session, item)
    next_state = dict(prior)
    reverses = None
    if action == "relevant":
        item.status = "confirmed_related"
        next_state["industry_relevance"] = "confirmed"
    elif action == "irrelevant":
        item.status = "rejected"
        next_state["industry_relevance"] = "rejected"
    elif action == "defer":
        item.status = "deferred"
        next_state["industry_relevance"] = "unknown"
    elif action == "verify":
        if dimension not in DIMENSIONS or value not in VALUES:
            raise ValueError("Invalid verification dimension or value")
        next_state[dimension] = value
        if dimension == "industry_relevance":
            item.status = {"confirmed": "confirmed_related", "rejected": "rejected",
                           "unknown": "deferred"}[value]
    elif action == "note":
        if not evidence_url and not evidence_note:
            raise ValueError("A note needs an evidence URL or text")
    elif action == "undo":
        last = session.scalar(select(ReviewAction).where(ReviewAction.review_id == review_id)
                              .order_by(ReviewAction.created_at.desc(), ReviewAction.id.desc()))
        if not last or last.action == "undo":
            raise ValueError("No reversible latest action")
        if target_action_id and last.id != target_action_id:
            raise ValueError("Target action is no longer latest")
        if prior != json.loads(last.new_verification_json):
            raise ValueError("Verification changed since this action; cannot undo across later decisions")
        item.status = last.prior_status
        next_state = json.loads(last.prior_verification_json)
        reverses = last.id
    else:
        raise ValueError(f"Unknown review action: {action}")
    linked = _linked_company(session, item)
    if linked:
        verification = session.get(CompanyVerification, linked.internal_id)
        if verification is None:
            verification = CompanyVerification(company_id=linked.internal_id)
            session.add(verification)
        for key, item_value in next_state.items():
            setattr(verification, key, item_value)
        verification.updated_at = utcnow()
        if item.source_provider=='sg_acra':
            from .b2b_sources.acra.service import approved_link
            registration=approved_link(session,linked.internal_id)
            if registration:registration.industry_confirmation=next_state['industry_relevance']
    event = ReviewAction(operation_id=operation_id, review_id=review_id, action=action,
                         actor=actor.strip(), reason=reason.strip(), evidence_url=evidence_url,
                         evidence_note=evidence_note, prior_status=prior_status,
                         new_status=item.status, prior_verification_json=json.dumps(prior),
                         new_verification_json=json.dumps(next_state), reverses_action_id=reverses)
    session.add(event)
    session.flush()
    return event


REVIEW_EXPORT_FIELDS = ["review_id", "status", "reason", "company_name", "company_id",
                        "source_provider", "source_record_id", "source_version", "source_license",
                        "industry_category", "legacy_match_score", "industry_relevance", "existence",
                        "contact", "purchase_need", "operation_id", "action", "actor",
                        "review_reason", "evidence_url", "evidence_note", "expected_status",
                        "dimension", "value", "target_action_id", "assessment_score",
                        "assessment_status", "assessment_role", "assessment_industry",
                        "assessment_evidence_json"]


def export_reviews(session: Session, output: Path, csv_cell, status: str | None = None) -> int:
    query = select(ReviewItem).order_by(ReviewItem.created_at, ReviewItem.id)
    if status:
        query = query.where(ReviewItem.status == status)
    items = session.scalars(query).all()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=REVIEW_EXPORT_FIELDS)
        writer.writeheader()
        for item in items:
            detail = review_detail(session, item.id)
            row = {key: detail.get(key) for key in REVIEW_EXPORT_FIELDS}
            row.update(detail["verification"])
            row["expected_status"] = item.status
            if detail["industry_assessment"]:
                assessment = detail["industry_assessment"]
                row.update({"assessment_score": assessment["score"],
                            "assessment_status": assessment["status"],
                            "assessment_role": assessment["role"],
                            "assessment_industry": assessment["industry_category"],
                            "assessment_evidence_json": json.dumps(assessment["evidence"], ensure_ascii=False)})
            writer.writerow({key: csv_cell(value) for key, value in row.items()})
    return len(items)


def import_reviews(session: Session, path: Path) -> int:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"operation_id", "review_id", "action", "actor", "review_reason", "expected_status"}
        if not reader.fieldnames or not required <= set(reader.fieldnames):
            raise ValueError(f"Missing required import columns: {sorted(required)}")
        rows = list(reader)
    operations = [row["operation_id"].strip() for row in rows]
    review_ids = [row["review_id"].strip() for row in rows]
    if not all(operations) or len(set(operations)) != len(operations):
        raise ValueError("Duplicate or empty operation_id in import")
    if not all(review_ids) or len(set(review_ids)) != len(review_ids):
        raise ValueError("Duplicate or empty review_id in import")
    for row in rows:
        if not row["expected_status"].strip():
            raise ValueError("expected_status is required for conflict detection")
        apply_action(session, row["review_id"].strip(), row["action"].strip(),
                     row["actor"].strip(), row["review_reason"].strip(),
                     evidence_url=row.get("evidence_url") or None,
                     evidence_note=row.get("evidence_note") or None,
                     operation_id=row["operation_id"].strip(),
                     expected_status=row["expected_status"].strip(),
                     dimension=row.get("dimension") or None, value=row.get("value") or None,
                     target_action_id=row.get("target_action_id") or None)
    return len(rows)
