"""Observed OSM field completeness; no inferred truth probability or sales value."""
from datetime import datetime, timezone
from .types import Candidate


def assess_osm(candidate: Candidate, assessment: dict, industry_review: str,
               existence_review: str) -> dict:
    updated = candidate.metadata.get("timestamp")
    age = None
    if updated:
        try:
            value = datetime.fromisoformat(updated.replace("Z","+00:00"))
            age = max(0,(datetime.now(timezone.utc)-value).days)
        except (ValueError,TypeError):
            pass
    known_contacts = [name for name in ("website","phone","email") if getattr(candidate,name)]
    relevant = assessment.get("status") in {"matched","review"}
    return {"source_record_id":candidate.source_record_id,"company_name":candidate.company_name,
            "industry_match_confidence":assessment.get("match_score") if relevant else None,
            "rule_match_score":assessment.get("match_score"),"industry_match_status":assessment.get("status","unknown"),
            "industry_category":assessment.get("industry_category"),"evidence":assessment.get("evidence",[]),
            "identity_status":"source_element_identified_company_not_verified",
            "coordinate_kind":candidate.metadata.get("coordinate_kind"),
            "address_observed":bool(candidate.address),"contact_observed_count":len(known_contacts),
            "contact_not_observed":[x for x in ("website","phone","email") if x not in known_contacts],
            "source_updated_at":updated,"source_age_days":age,"source_license":candidate.source_license,
            "industry_review":industry_review,"existence_review":existence_review,
            "contact_review":"unknown","purchase_need_review":"unknown",
            "truth_confidence_index":None,"business_value_score":None}
