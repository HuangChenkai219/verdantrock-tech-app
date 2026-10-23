"""Purpose-gated HTTP field review over the existing evidence state machine.

No constructor migrates a database or issues a grant. The caller owns a single
BEGIN IMMEDIATE transaction, so command, audit and durable receipt commit together.
"""
from datetime import datetime, timezone
import hashlib
import json
from sqlalchemy import select

from ..api.auth import ApiError, PERMISSIONS
from ..models import Company, BusinessLocation, SourceRecord
from ..b2b_sources.models import EnterpriseDTO, FieldFact
from ..b2b_sources.adapter import field_allowed
from .models import Proposal, FieldEvidence, FieldAction, CompanyFact, WebsitePermission, FIELDS
from .service import EnrichmentService
from .evidence import EvidenceManager


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, default=str)


def _hash(value):
    return hashlib.sha256(_json(value).encode()).hexdigest()


class FieldReview:
    def __init__(self, session, row, principal, permission=None):
        self.session, self.row, self.principal, self.permission = session, row, principal, permission
        self.manager = EvidenceManager(session)

    def company(self):
        if getattr(self.row,'storage_scope','business') not in {'business','isolated_business'}:
            raise ApiError('synthetic_business_operation_denied',403)
        if self.row.country_code not in self.principal.countries:
            raise ApiError('scope_forbidden',403)
        if self.row.provider=='sg_acra' and ('source_review' not in self.row.permitted_destinations or 'company_name' not in self.row.fields):
            raise ApiError('rights_denied',403)
        company_id = self.row.company_id
        if not company_id and self.row.provider == 'overture':
            company_id = self.session.scalar(select(SourceRecord.company_id).where(
                SourceRecord.source_provider == 'overture', SourceRecord.source_record_id == self.row.source_record_id))
        if not company_id:
            raise ApiError('independent_company_license_required',403)
        try:
            company = EnrichmentService(self.session).company(company_id)
        except ValueError:
            raise ApiError('independent_company_license_required',403) from None
        if company.country_code != self.row.country_code or company.country_code not in self.principal.countries:
            raise ApiError('scope_forbidden',403)
        return company

    def _permit(self, proposal, *, retained=False):
        """Client labels, reviewers and rights text never become new permissions."""
        self.company()
        if proposal.company_id != self.company().internal_id or proposal.source_provider == 'manual':
            raise ApiError('rights_denied',403)
        if proposal.source_provider == 'official_website':
            grant = self.session.get(WebsitePermission,proposal.permission_id) if proposal.permission_id else None
            if not grant or proposal.rights_basis != grant.rights_basis:
                raise ApiError('rights_denied',403)
        elif proposal.source_provider == 'sg_acra':
            from ..b2b_sources.acra.service import registry_evidence_allowed
            if not registry_evidence_allowed(self.session,proposal):
                raise ApiError('rights_denied',403)
        elif proposal.source_provider == 'overture':
            permission = self.permission
            source = self.session.scalar(select(SourceRecord).where(SourceRecord.company_id==proposal.company_id,
                SourceRecord.source_provider=='overture',SourceRecord.source_record_id==self.row.source_record_id))
            if not permission or not source or permission.map_api!='permitted' or permission.source_version!=source.source_version:
                raise ApiError('rights_denied',403)
            try:metadata=json.loads(source.source_metadata_json or '[]')
            except (TypeError,ValueError):metadata=[]
            source_count=len(self.session.scalars(select(SourceRecord.id).where(SourceRecord.company_id==proposal.company_id)).all())
            if (source_count!=1 or source.source_license!='CDLA-Permissive-2.0'
                or permission.grant.license_url!='https://cdla.dev/permissive-2-0/'
                or not isinstance(metadata,list) or not metadata
                or not all(isinstance(item,dict) and item.get('license')=='CDLA-Permissive-2.0' for item in metadata)
                or not any(item.get('property')=='' for item in metadata)):
                raise ApiError('rights_denied',403)
            dto=EnterpriseDTO(provider_id='overture',product_id='places',dataset_id=source.source_version,
                source_record_id=source.source_record_id,country_code=self.company().country_code,identity_kind='place',
                facts={proposal.field_name:FieldFact(value=proposal.field_value,source_url='https://docs.overturemaps.org/guides/places/',
                    observed_at=datetime.now(timezone.utc),evidence_kind='industrial_tag')})
            if not field_allowed(dto,permission.grant,proposal.field_name,'enrichment'):
                raise ApiError('rights_denied',403)
            # This endpoint cannot turn a relabelled operator value into a new
            # Overture observation. Only retained, currently exposed fields qualify.
            value=self.row.fields.get(proposal.field_name)
            if value is None and proposal.field_name=='industry_category':
                value=source.basic_category if 'map_api:industry' in self.row.permitted_destinations else None
            if not retained and value!=proposal.field_value:
                raise ApiError('rights_denied',403)
        else:
            raise ApiError('rights_denied',403)
        try:self.manager._validate(proposal)
        except ValueError as exc:
            code=str(exc)
            if code in {'invalid_business_email','invalid_phone_format','field_value_too_long',
                'unsafe_url','unsafe_evidence_url','field_not_location_scoped'}:
                raise ApiError(code,422) from None
            if code=='country_conflict_requires_entity_review':
                raise ApiError(code,409) from None
            raise ApiError('rights_denied',403) from None

    def _proposal(self,e):
        return Proposal(**{key:getattr(e,key) for key in Proposal.model_fields})

    def _binding(self,evidence):
        if evidence.source_provider!='overture':return None
        source=self.session.scalar(select(SourceRecord).where(SourceRecord.company_id==evidence.company_id,
            SourceRecord.source_provider=='overture',SourceRecord.source_record_id==self.row.source_record_id))
        return dict(source_record_id=source.source_record_id,source_version=source.source_version) if source else None

    def _retained(self,evidence):
        binding=self._binding(evidence)
        if not binding:return False
        for action in self.session.scalars(select(FieldAction).where(FieldAction.evidence_id==evidence.evidence_id)):
            metadata=json.loads(action.before_json).get('_api',{})
            if metadata.get('source_binding')==binding and metadata.get('receipt',{}).get('evidence_id')==evidence.evidence_id:
                return True
        return False

    def _evidence(self, identity):
        evidence=self.session.get(FieldEvidence,identity)
        if not evidence or evidence.company_id!=self.company().internal_id:
            raise ApiError('not_found',404)
        self._permit(self._proposal(evidence),retained=self._retained(evidence))
        return evidence

    def revision(self):
        company=self.company()
        def values(row):
            result={col.key:getattr(row,col.key) for col in row.__table__.columns}
            for key,value in result.items():
                if isinstance(value,datetime):
                    aware=value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
                    result[key]=aware.astimezone(timezone.utc).isoformat()
            if isinstance(row,FieldAction):
                before=json.loads(result['before_json']);before.pop('_api',None)
                result['before_json']=before
            return result
        state={'company':values(company)}
        for model in (BusinessLocation,SourceRecord,FieldEvidence,CompanyFact,WebsitePermission):
            rows=self.session.scalars(select(model).where(model.company_id==company.internal_id)).all()
            state[model.__tablename__]=sorted([values(row) for row in rows],key=_json)
        actions=self.session.scalars(select(FieldAction).join(FieldEvidence).where(FieldEvidence.company_id==company.internal_id)).all()
        state['actions']=sorted([values(row) for row in actions],key=_json)
        return _hash(state)

    def read(self):
        company=self.company();items=[]
        for evidence in self.session.scalars(select(FieldEvidence).where(FieldEvidence.company_id==company.internal_id)
                .order_by(FieldEvidence.observed_at.desc(),FieldEvidence.evidence_id)):
            try:self._permit(self._proposal(evidence),retained=self._retained(evidence))
            except (ApiError,ValueError):continue
            actions=[dict(action_id=a.id,action=a.action,actor=a.actor,reason=a.reason,
                created_at=a.created_at.isoformat(),reverses_action_id=a.reverses_action_id)
                for a in self.session.scalars(select(FieldAction).where(FieldAction.evidence_id==evidence.evidence_id)
                    .order_by(FieldAction.created_at,FieldAction.id))]
            items.append(dict(evidence_id=evidence.evidence_id,field_name=evidence.field_name,field_value=evidence.field_value,
                source_provider=evidence.source_provider,source_url=evidence.source_url,observed_at=evidence.observed_at.isoformat(),
                verification_status=evidence.verification_status,confidence=evidence.confidence,
                business_location_id=evidence.business_location_id,actions=actions))
        websites=[]
        for grant in self.session.scalars(select(WebsitePermission).where(WebsitePermission.company_id==company.internal_id)):
            if grant.identity_status in {'human_confirmed','machine_supported'} and grant.access_status=='permitted' and grant.storage_status=='permitted' and grant.actor and grant.rights_basis:
                websites.append(dict(permission_id=grant.id,source_url=grant.website_url,rights_basis=grant.rights_basis))
        available=set(FIELDS) if websites else set()
        if self.row.provider=='sg_acra' and 'source_review' in self.row.permitted_destinations:
            available.add('company_name')
        if self.row.provider=='overture' and self.permission and self.permission.map_api=='permitted':
            available.update(name for name in self.row.fields if name in self.permission.grant.fields
                and 'map_api:'+name in self.row.permitted_destinations)
        locations=[dict(id=identity) for identity in self.session.scalars(select(BusinessLocation.id)
            .where(BusinessLocation.company_id==company.internal_id).order_by(BusinessLocation.id).limit(100))
            ] if available & {'address','region','city'} else []
        return dict(id=self.row.id,company_id=company.internal_id,revision=self.revision(),items=items,
            available_fields=sorted(available),website_permissions=websites,locations=locations,
            write_enabled=False,blocked_reason='review_writes_disabled',network_requests=0)

    def _operation_id(self,key):
        return _hash(['field-review.v1',self.principal.employee_id,key])

    def receipt(self,key):
        self.company()
        action=self.session.scalar(select(FieldAction).where(FieldAction.operation_id==self._operation_id(key),
            FieldAction.actor==self.principal.employee_id))
        if not action:return dict(operation_id=key,state='not_found',receipt=None)
        try:self._evidence(action.evidence_id)
        except ApiError:return dict(operation_id=key,state='not_found',receipt=None)
        metadata=json.loads(action.before_json).get('_api',{})
        return dict(operation_id=key,state='persisted',receipt=metadata.get('receipt'))

    def command(self,operation,body,*,key,revision):
        if 'review' not in PERMISSIONS.get(self.principal.role,set()):raise ApiError('forbidden',403)
        company=self.company();operation_id=self._operation_id(key)
        payload_hash=_hash([operation,body])
        prior=self.session.scalar(select(FieldAction).where(FieldAction.operation_id==operation_id))
        if prior:
            self._evidence(prior.evidence_id)
            metadata=json.loads(prior.before_json).get('_api',{})
            if metadata.get('payload_hash')!=payload_hash:raise ApiError('operation_conflict',409)
            return dict(metadata['receipt'],replayed=True)
        if self.revision()!=revision:raise ApiError('revision_conflict',409)
        reason=body.get('reason','')
        if not isinstance(reason,str) or not reason.strip() or len(reason)>1000:raise ApiError('invalid_input',422)
        try:
            if operation=='propose':
                proposal=Proposal.model_validate(body['proposal'])
                self._permit(proposal)
                evidence=self.manager.propose(proposal)
                snapshot=self.manager._snapshot(evidence)
                action=self.manager._event(evidence,'propose',self.principal.employee_id,reason,snapshot,snapshot,operation_id)
            elif operation in {'accept','reject'}:
                evidence=self._evidence(body['evidence_id'])
                action=self.manager.decide(evidence.evidence_id,operation,self.principal.employee_id,reason,
                    resolve_conflict=body.get('resolve_conflict',False),operation_id=operation_id)
            elif operation=='undo':
                previous=self.session.get(FieldAction,body['action_id'])
                if not previous or previous.action not in {'accept','reject'}:raise ApiError('action_not_reversible',409)
                evidence=self._evidence(previous.evidence_id)
                action=self.manager.undo(previous.id,self.principal.employee_id,reason)
                action.operation_id=operation_id;self.session.flush()
            else:raise ApiError('invalid_input',422)
        except ValueError as exc:
            code=str(exc)
            raise ApiError(code if code in {'field_conflict_requires_review','field_changed_since_action',
                'undo_active_update_before_rejection'} else 'invalid_input',409 if code in {
                'field_conflict_requires_review','field_changed_since_action','undo_active_update_before_rejection'} else 422) from None
        receipt=dict(operation_id=key,status='committed',action_id=action.id,evidence_id=evidence.evidence_id,
            revision=self.revision(),replayed=False)
        before=json.loads(action.before_json)
        before['_api']=dict(payload_hash=payload_hash,receipt=receipt,source_binding=self._binding(evidence))
        action.before_json=_json(before);self.session.flush()
        return receipt
