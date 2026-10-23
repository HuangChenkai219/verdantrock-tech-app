"""Canonical M1 retained-record replay, with transaction-local audit and receipt.

No business master copy or test-row promotion. The trusted source verifier pins
original observations and rights; ACRAService owns candidate/observation writes.
"""
from datetime import datetime,timezone
import json,sqlite3
from pathlib import Path

from sqlalchemy import select,text
from ..b2b_sources.acra.db import ACRACandidate,ACRAObservation,ACRARun
from ..b2b_sources.acra.models import ACRAEnterprise
from ..b2b_sources.acra.service import ACRAService
from .bridges import session_at
from .contracts import fingerprint,stable_id
from .provider_protocol import ProviderBatch


class BusinessIngress:
    @classmethod
    def initialize(cls,database,snapshot_id):
        from ..worker.store import protect
        database=Path(database).resolve();protect(database)
        with session_at(database,write=True) as s:
            if s.execute(text("SELECT 1 FROM sqlite_master WHERE name='business_ingress_meta'")).first():raise ValueError('already_initialized')
            if s.execute(text('SELECT version_num FROM alembic_version')).scalar()!='0007':raise ValueError('schema_version')
            s.execute(text('CREATE TABLE business_ingress_meta(version INTEGER NOT NULL,bound_path TEXT NOT NULL,snapshot_id TEXT NOT NULL)'))
            s.execute(text('INSERT INTO business_ingress_meta VALUES(1,:path,:snapshot)'),dict(path=str(database),snapshot=snapshot_id))
            s.execute(text('CREATE TABLE business_ingress_receipts(execution_id TEXT PRIMARY KEY,receipt_json TEXT NOT NULL)'))
            s.execute(text('CREATE TABLE business_ingress_links(execution_id TEXT NOT NULL REFERENCES business_ingress_receipts(execution_id),candidate_id TEXT NOT NULL REFERENCES acra_candidates(id),source_hash TEXT NOT NULL,evidence_reference TEXT NOT NULL,PRIMARY KEY(execution_id,candidate_id))'))

    def __init__(self,database,source):
        from ..worker.store import protect
        self.database=Path(database).resolve();protect(self.database);self.source=source
        if self.database.parent!=source.root or self.database.name!='leads.sqlite3' or self.database.is_symlink() or self.database.stat().st_nlink!=1:raise ValueError('isolated_target_required')
        with session_at(self.database) as s:self._schema(s)

    def _schema(self,s):
        row=s.execute(text('SELECT version,bound_path,snapshot_id FROM business_ingress_meta')).all()
        if len(row)!=1 or tuple(row[0])!=(1,str(self.database),self.source.snapshot_id):raise ValueError('business_ingress_schema')

    def receipt(self,provider,execution_id):
        if provider!='sg_acra':raise ValueError('real_source_not_admitted')
        with session_at(self.database) as s:
            self._schema(s);row=s.execute(text('SELECT receipt_json FROM business_ingress_receipts WHERE execution_id=:id'),dict(id=execution_id)).first()
            return json.loads(row[0]) if row else None

    def persist(self,batch,*,execution_id,plan_id,actor,countries,guard=None,failpoint=None):
        batch=ProviderBatch.model_validate(batch.model_dump())
        if batch.synthetic or batch.provider!='sg_acra' or batch.strategy!='retained_registry_snapshot':raise ValueError('real_retained_required')
        for row in batch.records:
            if row.country_code not in countries:raise ValueError('country_denied')
            self.source.verify(row)
        digest=fingerprint(batch.model_dump(mode='json'));stamp=datetime.now(timezone.utc).isoformat()
        with session_at(self.database,write=True) as s:
            self._schema(s)
            prior=s.execute(text('SELECT receipt_json FROM business_ingress_receipts WHERE execution_id=:id'),dict(id=execution_id)).first()
            if prior:
                result=json.loads(prior[0])
                if result['content_hash']!=digest or result['plan_id']!=plan_id:raise ValueError('operation_conflict')
                return result
            if guard:guard()
            counts=dict(created=0,new_observations=0,duplicate=0,skipped=batch.rejected,pending_review=0)
            links=[];run_id=stable_id('retained-acra-run',execution_id)
            run=ACRARun(id=run_id,authorization_id='retained:'+execution_id,
                authorization_json=json.dumps(dict(actor=actor,scope='retained_internal_processing_only',source_snapshot=self.source.snapshot_id,not_a_new_source_grant=True)),
                plan_json=json.dumps(dict(plan_id=plan_id,query_id=str(batch.query_id),new_collection=False)),status='running',started_at=stamp)
            s.add(run);s.flush();service=ACRAService(s,self.source.config,allow_synthetic=False)
            for item in batch.records:
                self.source.verify(item)
                record=item.registry;old=s.scalar(select(ACRACandidate).where(ACRACandidate.uen==record.registration_number))
                observations=s.scalars(select(ACRAObservation).where(ACRAObservation.candidate_id==old.id)).all() if old else []
                exact=next((x for x in observations if ACRAEnterprise.model_validate_json(x.dto_json).model_dump(mode='json')==record.model_dump(mode='json')),None)
                if exact:
                    candidate_id=old.id;counts['duplicate']+=1
                else:
                    if old:
                        current=ACRAEnterprise.model_validate_json(old.dto_json)
                        if current.source_version==record.source_version:raise ValueError('source_version_conflict')
                        if record.last_observed_at<=current.last_observed_at:raise ValueError('source_update_not_newer')
                    result=service.stage(record,item.grant,run_id=run_id);candidate_id=result['candidate_id']
                    if old:
                        counts['new_observations']+=1
                        # Existing M1 review state machine owns change marking;
                        # old confirmations and Sales decisions are never reset.
                        service._event(old,'registration_change_detected',actor,'Retained source update requires independent recheck',dict(status='needs_recheck'),evidence_url=record.facts['company_name'].source_url)
                    else:counts['created']+=1
                    counts['pending_review']+=1
                links.append((candidate_id,fingerprint(record.model_dump(mode='json')),item.evidence_reference))
                if failpoint:failpoint('after_record')
            if guard:guard()
            for item in batch.records:self.source.verify(item)
            changed=counts['created']+counts['new_observations']
            result=dict(execution_id=execution_id,plan_id=plan_id,batch_id=stable_id('business-retained-batch',self.source.snapshot_id,digest),
                content_hash=digest,committed=True,ingested=bool(changed),business_ingested=bool(changed),synthetic=False,
                storage_scope='isolated_business',input_origin='retained_local_no_new_collection',new_collection=False,
                candidate_ids=[r[0] for r in links],lead_ids=[stable_id('registry_candidate',r[0]) for r in links],counts=counts,
                provider_counts=dict(scanned=batch.scanned,selected=len(batch.records),rejected=batch.rejected,duplicates=batch.duplicates),
                actor=actor,committed_at=stamp,snapshot_id=self.source.snapshot_id,production_authorized=False)
            s.execute(text('INSERT INTO business_ingress_receipts VALUES(:id,:value)'),dict(id=execution_id,value=json.dumps(result,sort_keys=True)))
            for candidate,source_hash,reference in links:s.execute(text('INSERT INTO business_ingress_links VALUES(:run,:candidate,:hash,:reference)'),dict(run=execution_id,candidate=candidate,hash=source_hash,reference=reference))
            run.status='completed';run.ended_at=stamp;run.statistics_json=json.dumps(counts)
            if failpoint:failpoint('before_commit')
        return result

    @staticmethod
    def provenance_session(s,candidate_id):
        if not s.execute(text("SELECT 1 FROM sqlite_master WHERE name='business_ingress_meta'")).first():return {}
        rows=s.execute(text('SELECT r.receipt_json,l.evidence_reference FROM business_ingress_receipts r JOIN business_ingress_links l ON r.execution_id=l.execution_id WHERE l.candidate_id=:id ORDER BY r.execution_id'),dict(id=candidate_id)).all()
        if not rows:return {}
        receipts=[json.loads(r[0]) for r in rows]
        return dict(committed=True,input_origin='retained_local_no_new_collection',new_collection=False,production_authorized=False,
            execution_ids=[r['execution_id'] for r in receipts],plan_ids=sorted({r['plan_id'] for r in receipts}),
            batch_ids=sorted({r['batch_id'] for r in receipts}),source_evidence_references=[r[1] for r in rows],quality='registry_only_pending_independent_review')
