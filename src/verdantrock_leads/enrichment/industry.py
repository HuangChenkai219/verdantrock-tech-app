"""Published business assertions, separate from human verification and factory identity."""
import re
from pathlib import Path
from ..cleaning import affirmed_claim_clauses, contains_phrase
from ..config import load_config


def assess_business(text: str,config=None) -> dict:
    config=config or load_config(Path(__file__).resolve().parents[3]/'config')
    clauses=affirmed_claim_clauses(text)

    def matches(keywords):
        return any(contains_phrase(clause,term) for terms in keywords.values() for term in terms for clause in clauses)

    explicit=[industry.id for industry in config.industries if matches(industry.keywords)]
    candidates=explicit or [industry.id for industry in config.industries if matches(industry.weak_keywords)]
    sentences=re.split(r'[.!?\n]+',text)
    equipment=bool(re.search(r'\b(?:equipment|machinery|batching machines?)\b|搅拌设备|机械|peralatan',text,re.I))
    manufacture=any(re.search(r'\bwe\s+(?:manufacture|produce|are\s+(?:a\s+)?manufacturer)\b|\bour\s+production\b|kami\s+mengeluarkan|我们生产|本公司生产',s,re.I)
                    and not re.search(r'\b(?:not|never|no|do not)\b|不生产',s,re.I) for s in sentences)
    # Only an explicit first-party operation statement supports a facility claim.
    factory=any(re.search(r'\bwe\s+(?:own|operate)\s+(?:our\s+|a\s+|the\s+)?(?:\w+\s+){0,2}(?:factory|plant|facility)\b|我们运营.*厂|本公司拥有.*厂',s,re.I)
                and not re.search(r'\b(?:not|customers?|equipment|proposed|planned)\b',s,re.I) for s in sentences)
    if equipment:role='equipment_supplier'
    elif manufacture:role='manufacturer'
    elif re.search(r'\b(?:distributor|dealer|trading|wholesale|we sell)\b|经销|pengedar',text,re.I):role='distributor'
    elif re.search(r'\b(?:contractor|construction service|repair|renovation)\b|装修|维修|kontraktor',text,re.I):role='contractor_or_service'
    elif re.search(r'\b(?:retail|store|shop)\b|零售|kedai',text,re.I):role='retailer'
    else:role='unknown'
    return {'industry_candidates':candidates,'product_candidates':explicit,
            'industry_status':'machine_supported' if explicit and role=='manufacturer' else 'needs_review',
            'role':role,'factory_status':'published_claim' if factory and role=='manufacturer' else 'unknown',
            'factory_location':'unknown','human_verified':False,
            'evidence_rules':(['explicit_first_party_manufacture'] if manufacture else [])+(['explicit_first_party_facility_operation'] if factory else [])}
