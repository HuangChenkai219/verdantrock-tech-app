"""Append-only ACRA C data-use decisions in the existing Management authority."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from ...api.auth import ApiError
from ...lead_collection.contracts import fingerprint, stable_id
from ..models import RightsGrant, SafeModel
from .filtered_download import DATASET_ID
from .filtered_transport import download_body
from .pilot_rights import CandidateObservationRights
from .collection_plan import IndustryQuery


REVISION_KIND = 'acra_c_rights_revision'
REVOCATION_KIND = 'acra_c_rights_revocation'
LICENCE_URL = 'https://data.gov.sg/open-data-licence'
EVIDENCE = (
    'https://developers.data.gov.sg/open-data-licence',
    'https://developers.data.gov.sg/privacy-and-terms',
    'https://www.acra.gov.sg/resources/open-data-initiative/',
    'https://data.gov.sg/datasets/' + DATASET_ID + '/view',
)
PURPOSES = ['internal_research', 'lead_discovery', 'human_review']


class RightsError(ValueError):
    pass


class RetentionTerms(SafeModel):
    metadata_days: int = Field(default=30, gt=0, le=30, strict=True)
    csv_hours: int = Field(default=72, gt=0, le=72, strict=True)
    candidate_days: int = Field(default=30, gt=0, le=30, strict=True)
    review_days: int = Field(default=30, gt=0, le=30, strict=True)
    audit_days: int = Field(default=365, gt=0, le=365, strict=True)

    def deadlines(self, anchor, *, content_limit, audit_limit=None):
        if not anchor.tzinfo or not content_limit.tzinfo or (audit_limit and not audit_limit.tzinfo):
            raise RightsError('acra_retention_clock_invalid')
        dates = dict(metadata=anchor+timedelta(days=self.metadata_days), csv=anchor+timedelta(hours=self.csv_hours),
                     candidate=anchor+timedelta(days=self.candidate_days), review=anchor+timedelta(days=self.review_days),
                     audit=anchor+timedelta(days=self.audit_days))
        result = {name:min(dates[name], content_limit) for name in ('metadata','csv','candidate','review')}
        result.update(candidate_receipt=result['candidate'], source_snapshot=result['candidate'],
                      audit=min(dates['audit'],audit_limit) if audit_limit else dates['audit'])
        return result


class ReviewTerms(SafeModel):
    processing_country: str = Field(pattern=r'^[A-Z]{2}$')
    storage_country: str = Field(pattern=r'^[A-Z]{2}$')
    local_only_attested: Literal[True]
    review_days: int = Field(default=90, gt=0, le=90, strict=True)
    retention: RetentionTerms = Field(default_factory=RetentionTerms)
    backup_policy: Literal['disabled'] = 'disabled'
    source_content_until: datetime | None = None
    audit_until: datetime | None = None

    @model_validator(mode='after')
    def same_local_host(self):
        if self.processing_country!=self.storage_country:
            raise ValueError('acra_local_region_mismatch')
        if any(value is not None and value.utcoffset() is None for value in (self.source_content_until,self.audit_until)):
            raise ValueError('acra_retention_clock_invalid')
        return self


class RightsRevision(SafeModel):
    grant_id: str
    revision_id: str
    rights: CandidateObservationRights
    terms: ReviewTerms
    effective_at: datetime
    review_expires_at: datetime
    approved_queries: tuple[IndustryQuery, ...] = Field(default_factory=lambda:(IndustryQuery(),), min_length=1, max_length=20)

    def permits(self, query):
        return any(query.key == allowed.key for allowed in self.approved_queries)

    def deadlines(self, anchor):
        content_limit = min(self.review_expires_at,self.terms.source_content_until or self.review_expires_at)
        return self.terms.retention.deadlines(anchor,content_limit=content_limit,audit_limit=self.terms.audit_until)


class RightsRegistry:
    def __init__(self, management, binding, *, clock=None, dataset=None):
        if set(binding)!={'workspace_id','candidate','protocol','candidate_authority','worker_authority'}:
            raise RightsError('acra_rights_target_mismatch')
        candidate, protocol = (Path(binding[k]) for k in ('candidate','protocol'))
        if (candidate.resolve()!=candidate or protocol.resolve()!=protocol or candidate.parent!=protocol.parent
                or candidate.name!='acra-c-pilot-candidates.sqlite3' or protocol.name!='acra-c-pilot-protocol.sqlite3'
                or not candidate.is_relative_to(management.path.parent)):
            raise RightsError('acra_rights_target_mismatch')
        self.management, self.binding = management,binding.copy()
        self.dataset_id = dataset.dataset_id if dataset else DATASET_ID
        self.shard = dataset.shard if dataset else 'C'
        self.evidence = (*EVIDENCE[:-1], f'https://data.gov.sg/datasets/{self.dataset_id}/view')
        self.grant_id = stable_id('acra-c-rights' if self.shard=='C' else 'acra-collection-rights',
                                  self.binding['workspace_id'],self.dataset_id)
        self.clock = clock or (lambda:datetime.now(timezone.utc))

    def for_dataset(self, dataset):
        return RightsRegistry(self.management,self.binding,clock=self.clock,dataset=dataset)

    def _latest(self, con):
        return con.execute("SELECT * FROM objects WHERE kind=? AND natural_key LIKE ? ORDER BY rowid DESC LIMIT 1",
                           (REVISION_KIND,self.grant_id+':%')).fetchone()

    @staticmethod
    def _verified(con, actor, verify_owner):
        current=verify_owner(con)
        if not current or current['id']!=actor.employee_id or actor.role!='admin' or 'SG' not in actor.countries:
            raise ApiError('owner_session_required',401)

    def _ensure_immutable(self, con):
        for change in ('UPDATE','DELETE'):
            con.execute(f'''CREATE TRIGGER IF NOT EXISTS acra_rights_no_{change.lower()} BEFORE {change} ON objects
                WHEN OLD.kind IN ('{REVISION_KIND}','{REVOCATION_KIND}')
                BEGIN SELECT RAISE(ABORT,'acra_rights_immutable'); END''')

    def approve(self, actor, operation, terms, *, verify_owner):
        if not isinstance(terms,ReviewTerms) or self.shard!='C':
            raise ApiError('acra_rights_review_invalid',422)
        with self.management.connect() as con:
            self._verified(con,actor,verify_owner)
        payload=dict(binding=self.binding,terms=terms.model_dump(mode='json'),evidence=EVIDENCE,licence_version='1.0')

        def work(con, _):
            self._verified(con,actor,verify_owner)
            return self.write_revision(con,actor,operation,terms)

        return self.management._command(actor,operation,None,'acra_rights_approved',None,payload,work,admin=True)

    def write_revision(self, con, actor, operation, terms, *, approved_queries=None):
        from .content_screening import POLICY_REVISION

        self._ensure_immutable(con)
        now=self.clock()
        until=now+timedelta(days=terms.review_days)
        if any(deadline and deadline<=now for deadline in (terms.source_content_until,terms.audit_until)):
            raise ApiError('acra_rights_review_expired',422)
        project=download_body(live_company_only=True)
        grant=RightsGrant(provider_id='sg_acra',product_id='corporate_entities',
            dataset_id=self.dataset_id,
            contract_reference=('OSS-01.5.2.16' if self.shard=='C' else 'ADR-0008')+' / Singapore Open Data Licence 1.0',
            license_url=LICENCE_URL,countries=['SG'],identity_kinds=['legal_entity'],fields=['company_name'],
            commercial_internal='permitted',b2b_prospecting='permitted',crm_storage='denied',csv_export='denied',
            retention='permitted',reviewer=actor.employee_id,reviewed_at=now,expires_at=until)
        rights=CandidateObservationRights.model_validate(
            dict(grant=grant,source_fields=project['columnNames'],purposes=PURPOSES),
            context={'expected_dataset':self.dataset_id})
        value=dict(grant_id=self.grant_id,operation=operation,binding=self.binding,licence_version='1.0',
                   evidence=self.evidence,shard=self.shard,filters=project['filters'],terms=terms.model_dump(mode='json'),
                   screening_policy=POLICY_REVISION,rights=rights.model_dump(mode='json'),
                   effective_at=now.isoformat(),review_expires_at=until.isoformat())
        latest=self._latest(con)
        if approved_queries is not None:
            queries = tuple(IndustryQuery.model_validate(query) for query in approved_queries)
            if not 1 <= len(queries) <= 20 or len({query.key for query in queries}) != len(queries):
                raise ApiError('acra_rights_review_invalid',422)
            value['approved_queries'] = [query.model_dump(mode='json') for query in queries]
            if latest:
                try:
                    prior, content_predecessors = self._validated_revision(con,latest,now)
                except RightsError:
                    pass
                else:
                    if prior.terms == terms and {query.key for query in prior.approved_queries} <= {query.key for query in queries}:
                        value['content_predecessors'] = [prior.revision_id, *(
                            item.revision_id for item in self._read_predecessors(con,content_predecessors,now))]
        value['sha256']=fingerprint(value)
        row=self.management._insert(con,REVISION_KIND,actor.employee_id,value,self.grant_id+':'+operation)
        return dict(id=row['id'],revision_id=row['id'],grant_id=self.grant_id,scope_sha256=value['sha256'],
                    previous_revision_id=latest['id'] if latest else None,state='approved',execution_authorized=False)

    def revoke(self, actor, operation, revision_id, *, verify_owner):
        with self.management.connect() as con:
            self._verified(con,actor,verify_owner)

        def work(con, _):
            self._verified(con,actor,verify_owner)
            row=self._latest(con)
            if not row or row['id']!=revision_id:
                raise ApiError('acra_rights_revision_conflict',409)
            event=self.management._insert(con,REVOCATION_KIND,actor.employee_id,
                dict(revision_id=revision_id,grant_id=self.grant_id,operation=operation,revoked_at=self.clock().isoformat()),revision_id)
            return dict(id=event['id'],revision_id=revision_id,grant_id=self.grant_id,state='revoked',execution_authorized=False)

        return self.management._command(actor,operation,None,'acra_rights_revoked',None,
                                        dict(revision_id=revision_id),work,admin=True)

    def require(self, revision_id=None):
        now=self.clock()
        with self.management.connect() as con:
            revision,_=self._validated_revision(con,self._latest(con),now)
            if revision_id not in (None,revision.revision_id):
                raise RightsError('acra_candidate_rights_unverified')
            return revision

    def content_revisions(self, *, con=None):
        """Read approvals for existing observations. Execution always uses require()."""
        if con is None:
            with self.management.connect() as db:
                return self.content_revisions(con=db)
        now=self.clock()
        current,predecessors=self._validated_revision(con,self._latest(con),now)
        return (current, *self._read_predecessors(con,predecessors,now))

    def _read_predecessors(self,con,predecessors,now):
        for identity in predecessors:
            row=con.execute('SELECT * FROM objects WHERE kind=? AND id=? AND natural_key LIKE ?',
                            (REVISION_KIND,identity,self.grant_id+':%')).fetchone()
            try:
                revision,_=self._validated_revision(con,row,now)
            except RightsError:
                continue
            yield revision

    def _validated_revision(self,con,row,now):
        from .content_screening import POLICY_REVISION

        if (not row or row['revision']!=0 or con.execute('SELECT 1 FROM objects WHERE kind=? AND natural_key=?',
                (REVOCATION_KIND,row['id'])).fetchone()):
            raise RightsError('acra_candidate_rights_unverified')
        value=self.management._row(row)['value']
        scope_sha=value.pop('sha256',None)
        command=con.execute('SELECT result FROM commands WHERE actor=? AND operation_id=?',
                            (row['owner'],value['operation'])).fetchone()
        if (scope_sha!=fingerprint(value) or value['binding']!=self.binding
                or value['screening_policy']!=POLICY_REVISION or value['shard']!=self.shard or not command
                or self._receipt_identity(command[0],row['id'])!=(row['id'],scope_sha)
                or not con.execute("SELECT 1 FROM audit WHERE actor=? AND target=? AND action='acra_rights_approved' AND result='success'",
                                   (row['owner'],row['id'])).fetchone()):
            raise RightsError('acra_candidate_rights_unverified')
        revision=RightsRevision.model_validate(dict(revision_id=row['id'],**{key:value[key] for key in
            ('grant_id','rights','terms','effective_at','review_expires_at','approved_queries') if key in value}),
            context={'expected_dataset':self.dataset_id})
        if (not revision.effective_at<=now<revision.review_expires_at
                or (revision.terms.source_content_until and now>=revision.terms.source_content_until)):
            raise RightsError('acra_candidate_rights_unverified')
        return revision,value.get('content_predecessors',())

    @staticmethod
    def _receipt_identity(raw, revision_id):
        import json
        receipt=json.loads(raw)
        if 'revisions' in receipt:
            receipt=next((item for item in receipt['revisions'] if item['revision_id']==revision_id),{})
        return receipt.get('revision_id'),receipt.get('scope_sha256')
