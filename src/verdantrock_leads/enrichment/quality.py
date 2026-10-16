"""Observed enrichment metrics, with unknown business assertions kept separate."""
import json
from sqlalchemy import select
from ..models import CompanyVerification
from .models import EnrichmentRun,WebsitePermission,FieldEvidence,CompanyFact,Proposal


def quality_report(service,osm_facilities=None) -> dict:
    session=service.session;items=service.list_companies();osm_facilities=osm_facilities or []
    latest={}
    for run in session.scalars(select(EnrichmentRun).order_by(EnrichmentRun.started_at,EnrichmentRun.id)):
        latest[run.company_id]=json.loads(run.metrics_json)
    websites=session.scalars(select(WebsitePermission)).all()
    evidence=session.scalars(select(FieldEvidence)).all()
    permitted=[]
    for e in evidence:
        try:service.evidence._validate(Proposal(**{k:getattr(e,k) for k in Proposal.model_fields}))
        except ValueError:continue
        permitted.append(e)
    states=[service.detail(x['company_id'])['human_verification'] for x in items]
    eligible=[x['company_id'] for x,s in zip(items,states) if s['industry_relevance']=='confirmed' and s['existence']=='confirmed']
    return {'candidate_records':len(items)+len(osm_facilities),'central_companies':len(items),'osm_facilities':len(osm_facilities),
        'distinct_legal_entities':'unknown','website_found':len({w.company_id for w in websites}),
        'website_human_confirmed':len({w.company_id for w in websites if w.identity_status=='human_confirmed'}),
        'website_machine_supported':len({w.company_id for w in websites if w.identity_status=='machine_supported'}),
        'websites_accessed':sum(x.get('website_accessed',False) for x in latest.values()),
        'profiles_extracted':sum(x.get('profile_extracted',False) for x in latest.values()),
        'phone_proposals':sum(x.get('phone_count',0) for x in latest.values()),
        'email_proposals':sum(x.get('email_count',0) for x in latest.values()),
        'industry_verified':sum(s['industry_relevance']=='confirmed' for s in states),
        'identity_verified':sum(s['existence']=='confirmed' for s in states),
        'contact_delivery_verified':'unknown','factory_ownership_verified':'unknown','business_value_score':'unknown',
        'human_review_required':len(items)+len(osm_facilities)-len(eligible),
        'source_conflicts':sum(e.verification_status=='conflict' for e in evidence),
        'permitted_persisted_fields':len(permitted),
        'approved_fields':sum(e.verification_status=='approved' for e in evidence),
        'sales_eligible_companies':len({r['company_id'] for r in service.sales_rows()}),
        'requests_latest_runs':sum(x.get('requests',0) for x in latest.values()),
        'run_states':{k:v.get('status') for k,v in latest.items()},
        'metrics_scope':'Latest run per central company; isolated OSM candidates counted separately; no complete-region recall claim'}
