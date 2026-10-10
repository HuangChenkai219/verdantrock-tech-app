"""Conservative entity matching. Ambiguous matches are reviewed."""
from rapidfuzz.fuzz import ratio
from sqlalchemy import select
from sqlalchemy.orm import Session
from .cleaning import normalize_name, website_domain
from .models import Company, PlaceRecord, SourceRecord

def decide(session: Session, record: PlaceRecord) -> tuple[str, Company | None, str]:
    existing_source = session.scalar(select(SourceRecord).where(
        SourceRecord.source_provider == record.source_provider,
        SourceRecord.source_record_id == record.source_record_id))
    if existing_source:
        company = session.get(Company, existing_source.company_id)
        return "same_source", company, "same provider and source record ID"
    name = normalize_name(record.company_name)
    if not name:
        return "new", None, "empty normalized name"
    candidates = session.scalars(select(Company).where(Company.country_code == record.country_code,
                                                        Company.normalized_name == name).limit(30)).all()
    for company in candidates:
        if website_domain(record.website) and website_domain(record.website) == company.website_domain:
            return "merge", company, "exact normalized name and website domain"
        for location in company.locations:
            if (abs(location.latitude - record.latitude) < 0.0001 and
                abs(location.longitude - record.longitude) < 0.0001 and
                location.address and record.address and
                ratio(location.address.casefold(), record.address.casefold()) >= 95):
                return "merge", company, "exact normalized name, nearby coordinates and near-exact address"
    if candidates:
        return "review", candidates[0], "same normalized name; distinct location or missing corroboration"
    # Fuzzy matching is advisory only.
    prefix = name[:4]
    possibles = session.scalars(select(Company).where(Company.country_code == record.country_code,
                                                        Company.normalized_name.like(prefix + "%")).limit(30)).all()
    for company in possibles:
        if ratio(company.normalized_name, name) >= 88:
            return "review", company, "high name similarity without reliable corroboration"
    return "new", None, "no corroborated duplicate"
