"""Independent evidence preparation; no proposals, admission or network effects."""
from __future__ import annotations

from .models import FIELDS
from ..search_planning.catalog import stable_id


def independent_verification_tasks(identity_id: str,company_id: str | None) -> list[dict]:
    """Map a staged identity to existing Task4 fields without inventing values."""
    templates=[
        ('legal_identity',('company_name','country_code'),'Current legal identity and UEN'),
        ('official_business',('industry_category','business_role'),'Independent official business evidence'),
        ('products',('products',),'Actual products and services'),
        ('production',('business_role',),'Current manufacturing versus supply or contracting'),
        ('factory',('factory_evidence',),'Verifiable production facility; registry address is not factory proof'),
        ('website',('website',),'Official website identity and reuse rights'),
        ('business_contacts',('phone','email'),'Public company phone or business mailbox with lawful reuse'),
    ]
    assert all(set(fields)<=set(FIELDS) for _,fields,_ in templates)
    return [dict(id=stable_id('independent_review',identity_id+':'+kind),kind=kind,description=description,
        identity_id=identity_id,company_id=company_id,fields=list(fields),status='pending_independent_evidence',
        proposed_values=None,source_url=None,rights_status='unknown',
        workflow='acra review, then explicit admission and Task4 enrich propose/submit/decide',
        admission_target_available=company_id is not None,field_evidence_write_ready=False,
        evidence_blocker='independent_evidence_and_rights_review_required',automatic_crawling=False)
        for kind,fields,description in templates]
