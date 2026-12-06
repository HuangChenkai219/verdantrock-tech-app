"""Local historical directory display, independent of business use and scoring."""

from datetime import datetime

from ..b2b_sources.acra.isolated_candidates import CandidateError
from ..worker.collection_live import _verified_decision
from ..worker.contracts import WorkerError
from ..worker.sg_bca import (
    BcaLookupDecision, CATALOGUE_THROUGH, DATASET_ID, DECISION_ACTION, DECISION_KIND,
    EVIDENCE_KIND, LICENCE, SOURCE, lookup_execution_id, verified_directory_evidence,
)


def _subject_uen(store, candidate_id):
    try:
        detail = store.detail(candidate_id)
        now = store.clock()
        fields = detail['fields']
        if (detail['id'] == candidate_id and detail['status'] == 'evidence_usable'
                and detail['candidate_receipt']['committed'] is True
                and detail['evidence']['source_receipt_id'] and detail['evidence']['snapshot_id']
                and fields['entity_type_description'] == 'Local Company'
                and fields['entity_status_description'] == 'Live Company'
                and all(now < datetime.fromisoformat(detail[key])
                        for key in ('review_expires_at', 'content_expires_at'))):
            return fields['uen']
    except (CandidateError, KeyError, TypeError, ValueError):
        return None
    return None


def project_directory_history(management, verify_owner, principal, row, candidate_store):
    """Return only rights-usable projections for the same enterprise and original Owner."""
    if (candidate_store is None or 'SG' not in principal.countries or principal.role != 'admin'
            or row.get('country_code') != 'SG' or row.get('synthetic') is not False
            or not row.get('enterprise_id') or not row.get('candidate_id')):
        return None
    enterprise = row['enterprise_id']
    recent = []
    with management.connect() as con:
        owner = verify_owner(con)
        if not owner or owner['id'] != principal.employee_id:
            return None
        stored = con.execute("""SELECT * FROM objects WHERE kind=? AND owner=?
            AND json_extract(value,'$.enterprise_id')=? ORDER BY created_at DESC,id DESC LIMIT 21""",
            (EVIDENCE_KIND, owner['id'], enterprise)).fetchall()
        for saved in stored[:20]:
            value = verified_directory_evidence(con, management, saved)
            if value is None:
                continue
            try:
                decision_payload, actor = _verified_decision(con, management, DECISION_KIND,
                    value['authorization_operation_id'], DECISION_ACTION)
                decision = BcaLookupDecision.model_validate(decision_payload['decision'])
                source = value['source']
                if (actor != owner['id'] or str(decision.owner_id) != actor
                        or decision.synthetic or str(decision.evidence_enterprise) != enterprise
                        or decision_payload != decision.review_payload()
                        or str(decision.operation_id) != value['authorization_operation_id']
                        or lookup_execution_id(decision.worker_authority, decision.operation_id) != value['execution_id']
                        or value.get('candidate_id') != (
                            str(decision.evidence_candidate_id) if decision.evidence_candidate_id else None)
                        or source['dataset_id'] != DATASET_ID or source['url'] != SOURCE
                        or source['licence'] != LICENCE or source['catalogue_through'] != CATALOGUE_THROUGH
                        or source['version_binding'] != 'catalogue_date_unpinned'
                        or value['current_eligibility_attested'] is not False
                        or value['business_activity_attested'] is not False
                        or any(item['uen_no'] != decision.uen for item in value['rows'])):
                    continue
                recent.append((saved['id'], value, decision.uen))
            except (WorkerError, KeyError, TypeError, ValueError):
                continue
    resolved, observations = {}, []
    for record_id, value, uen in recent:
        candidate = value.get('candidate_id') or row['candidate_id']
        if candidate not in resolved:
            resolved[candidate] = _subject_uen(candidate_store, candidate)
        if resolved[candidate] != uen:
            continue
        observations.append(dict(id=record_id, accessed_at=value['source']['accessed_at'],
            entries=[{key: item[key] for key in ('workhead', 'grade', 'expiry_date')} for item in value['rows']],
            possibly_truncated=value['possibly_truncated'],
            descriptor_projection_verified=value['descriptor_projection_verified']))
    if not observations:
        return None
    return dict(kind='historical_registration', catalogue_through=CATALOGUE_THROUGH, source_url=SOURCE,
        licence_url=LICENCE, version_binding='catalogue_date_unpinned', current_eligibility_attested=False,
        business_activity_attested=False, observations=observations, partial=len(stored) > 20)
