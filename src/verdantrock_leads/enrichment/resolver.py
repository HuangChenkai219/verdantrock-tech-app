"""Identity corroboration never merges companies or plants automatically."""
from rapidfuzz.fuzz import ratio
from ..cleaning import normalize_name,normalize_match_text
from .extractor import Page


def assess_identity(name: str,country: str,pages: list[Page],*,address=None,phone=None) -> dict:
    normalized=normalize_name(name)
    all_orgs=[o for p in pages for o in p.organizations]
    orgs=[o for o in all_orgs
          if isinstance(claim := o.get('legalName') or o.get('name'), str)
          and normalized and normalize_name(claim)==normalized]
    explicit_countries={a.get('addressCountry') for o in orgs if isinstance((a:=o.get('address')),dict) and isinstance(a.get('addressCountry'),str)}
    country_alias={'Malaysia':'MY','malaysia':'MY','United States':'US','Singapore':'SG'}
    countries={country_alias.get(c,c.upper()) for c in explicit_countries}
    if countries and country not in countries:return {'status':'country_conflict','confidence':0.0,'signals':['structured_country_conflict'],'entity_action':'identity_unresolved'}
    names=[o.get('legalName') or o.get('name') for o in orgs]+[p.title for p in pages]
    score=max((ratio(normalized,normalize_name(n)) for n in names if isinstance(n,str)),default=0)
    combined=normalize_match_text(' '.join(p.text for p in pages)) if len(orgs)==len(all_orgs) else ''
    signals=[]
    if score>=90:signals.append('organization_name_match')
    if address and len(normalize_match_text(address))>=8 and normalize_match_text(address) in combined:signals.append('existing_address_match')
    if phone and any(phone==o.get('telephone') for o in orgs):signals.append('existing_phone_match')
    if country in countries:signals.append('structured_country_match')
    supported='organization_name_match' in signals and any(s in signals for s in ('existing_phone_match','existing_address_match')) and len(pages)>=2
    return {'status':'machine_supported' if supported else 'needs_review','confidence':0.95 if supported else min(0.7,score/150),
            'signals':signals,'entity_action':'existing_company_new_source' if supported else 'identity_unresolved',
            'human_verified':False,'facility_identity':'unknown'}


def resolve_candidate(country: str,company,*,location_id=None) -> str:
    if company is None:return 'new_entity_requires_review'
    if country!=company.country_code:return 'different_country_do_not_merge'
    if location_id and all(x.id!=location_id for x in company.locations):return 'new_factory_requires_review'
    return 'existing_company'
