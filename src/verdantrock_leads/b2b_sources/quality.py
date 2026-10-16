"""Aggregate retained lawful records using read-only SQLite connections.

No Google content, derived Google labels, raw enterprise fields or new labels
are written. Observed industrial tags are distinguished from human proof.
"""
import json
from pathlib import Path
import sqlite3
from collections import Counter
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from ..search_planning.rules import readonly
from ..multi_source.service import database_path
from ..multi_source.types import Candidate
from ..multi_source.evaluation import overlap


def quality_report(config,providers) -> dict:
    from ..quality import quality_report as central_quality
    from ..enrichment.service import EnrichmentService
    main=database_path(config);osm_path=Path(providers.providers['osm'].options['database'])
    if not main.is_file():raise ValueError('Formal database unavailable')
    # SQLAlchemy relationships/established sales policy remain read-only too.
    engine=create_engine('sqlite://',creator=lambda:sqlite3.connect(main.resolve().as_uri()+'?mode=ro',uri=True))
    try:
        with Session(engine) as session:
            quality=central_quality(session)
            sales=EnrichmentService(session).sales_rows()
    finally:engine.dispose()
    with readonly(main) as con:
        con.row_factory=sqlite3.Row
        companies=[dict(r) for r in con.execute('SELECT * FROM companies')]
        source_records=con.execute('SELECT source_provider,count(*) FROM source_records GROUP BY source_provider').fetchall()
        google=con.execute("SELECT count(*) FROM provider_identifiers WHERE provider='google_places'").fetchone()[0]
        evidence=con.execute('SELECT field_name,license_status,verification_status,count(*) FROM field_evidence GROUP BY 1,2,3').fetchall()
        production=con.execute("SELECT count(DISTINCT company_id) FROM field_evidence WHERE field_name='factory_evidence' AND license_status='permitted' AND verification_status='approved'").fetchone()[0]
        reviews=dict(con.execute('SELECT status,count(*) FROM review_queue GROUP BY status'))
    central=dict(entity_candidates=len(companies),registered_entities_human_verified=None,
        production_evidence_approved=production,factory_evidence_approved=production,
        contact_fields_observed={f:sum(bool(r.get(f)) for r in companies) for f in ('website','phone','email')},
        field_presence_is_not_verification=True,
        industry_human_confirmed=quality['industry_confirmed'],existence_human_confirmed=quality['existence_confirmed'],
        contacts_human_confirmed=quality['contact_confirmed'],purchase_need_human_confirmed=quality['purchase_need_confirmed'],
        sales_export_eligible=quality['sales_export_eligible'],enrichment_export_eligible=len({r['company_id'] for r in sales}),
        license_states=dict(Counter(x['license_status'] for x in quality['companies'])),
        review_items=reviews,field_evidence=[dict(field=f,license=l,verification=v,count=n) for f,l,v,n in evidence],
        source_counts={p:n for p,n in source_records})
    osm_records=[];industry=Counter();exists=Counter();facility=0;industrial_product=0;licences=Counter()
    target_candidates=0;target_production=0;match_states=Counter()
    if osm_path.is_file():
        with readonly(osm_path) as con:
            for raw,review,existence in con.execute('SELECT content_json,industry_review,existence_review FROM osm_records'):
                candidate=Candidate.model_validate_json(raw)
                if candidate.metadata.get('synthetic'):raise ValueError('Synthetic record detected in formal OSM dataset')
                osm_records.append(candidate);industry[review]+=1;exists[existence]+=1;licences[candidate.source_license or 'unknown']+=1
                tags=candidate.metadata.get('tags',{})
                assessment=con.execute('SELECT assessment_json FROM osm_assessments WHERE source_record_id=? ORDER BY measured_at DESC LIMIT 1',
                    (candidate.source_record_id,)).fetchone()
                status=json.loads(assessment[0]).get('status','unknown') if assessment else 'unknown'
                match_states[status]+=1;target_candidates+=status in {'matched','review'}
                signal=tags.get('man_made')=='works' or tags.get('industrial') in {'factory','cement','concrete'}
                facility+=signal
                industrial_product+=signal and bool(tags.get('product'))
                target_production+=signal and bool(tags.get('product')) and status in {'matched','review'}
    independent=[Candidate(source_provider='overture',source_record_id=r['internal_id'],country_code=r['country_code'],
        company_name=r['company_name'],website=r['website']) for r in companies]
    osm=dict(element_candidates=len(osm_records),legal_entity_count=None,
        target_industry_candidates=target_candidates,industry_match_states=dict(match_states),target_production_tag_signals=target_production,
        facility_tag_signals=facility,production_product_tag_signals=industrial_product,independent_production_confirmed=None,
        contact_fields_observed={f:sum(bool(getattr(x,f)) for x in osm_records) for f in ('website','phone','email')},
        industry_review=dict(industry),existence_review=dict(exists),license_states=dict(licences),
        central_sales_export_eligible=0,export_scope='independent ODbL only; no proprietary CRM merge',
        attribution='© OpenStreetMap contributors',license_url='https://www.openstreetmap.org/copyright')
    return dict(status='retained_real_data_only',formal_companies=central,osm=osm,
        google=dict(place_ids_retained=google,enterprise_count=None,industry_quality='not_evaluated_restricted_content'),
        suspected_duplicates=overlap(osm_records,independent),
        commercial_suppliers=dict(real_queries=0,real_records=None,status='not_enabled_not_verified'),
        network_requests=0,accuracy=None,recall=None,limitations=['Map elements are not legal entities',
            'Unknown contact means not observed, not absent','No complete labeled region sample or recall estimate',
            'Tag evidence and approved publication evidence do not independently verify current factory operation'])
