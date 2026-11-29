"""Reference-only relationships using the existing review journal and undo engine."""
from datetime import datetime, timezone
import json

from sqlalchemy import select

from ..models import ReviewItem, ReviewAction
from ..review import apply_action
from ..b2b_sources.adapter import field_allowed
from .bridges import session_at
from .contracts import RelationshipPermission, RelationshipCommand, stable_id, fingerprint
from .errors import LeadError, safe_boundary
from .fusion import permitted_place
from .cross_source import pair

PROVIDER = 'lead_collection_link'
REASON = 'registered_entity_operates_place_requires_independent_review'
FUSION_REASON = 'isolated_acra_operates_osm_place'
STATES = {'open': 'proposed', 'relation_confirmed': 'confirmed', 'relation_rejected': 'rejected',
          'relation_deferred': 'deferred', 'relation_revoked': 'revoked'}


class RelationshipService:
    def __init__(self, app):
        self.app = app

    @staticmethod
    def _permission(permission):
        now = datetime.now(timezone.utc)
        if (permission.persistence != 'permitted' or permission.review != 'permitted'
            or permission.reviewed_at > now or (permission.expires_at and permission.expires_at <= now)):
            raise LeadError('rights_denied')

    def _sources(self, session, candidate_id, place_id):
        row, record, rights = self.app.registry.read(session, candidate_id)
        if not self.app.registry.permits(record, rights, 'crm') or record.synthetic:
            raise LeadError('rights_denied')
        try:
            place = self.app.overture.permitted_place(session,place_id)
        except LeadError as exc:
            if exc.code != 'not_found':
                raise
        else:
            if place.country_code != record.country_code or place.country_code != 'SG':
                raise LeadError('country_conflict')
            return row,record,place
        places, partial = self.app.maps.records()
        place = next((x[0] for x in places if stable_id('map_place', 'osm', x[0].source_record_id) == place_id), None)
        if not place:
            raise LeadError('not_found')
        if place.country_code != record.country_code or place.country_code != 'SG':
            raise LeadError('country_conflict')
        if place.source_provider != 'osm' or place.source_license != 'ODbL-1.0':
            raise LeadError('rights_denied')
        return row, record, place

    @staticmethod
    def _history(session, review_id):
        return session.scalars(select(ReviewAction).where(ReviewAction.review_id == review_id)
            .order_by(ReviewAction.created_at, ReviewAction.id)).all()

    def _view(self, session, item):
        refs = json.loads(item.evidence_json)
        history = self._history(session, item.id)
        view = dict(relationship_id=item.source_record_id, candidate_id=refs['candidate_id'],
            place_id=refs['place_id'], relation='operates_place', status=STATES.get(item.status, 'unknown'),
            revision=history[-1].id if history else '0', review_id=item.id,
            source_versions=refs['source_versions'], permission=refs['permission'],
            history=[dict(action_id=a.id, action=a.action, actor=a.actor, reason=a.reason,
                evidence_url=a.evidence_url, evidence=json.loads(a.evidence_note) if a.evidence_note else None,
                prior_status=STATES.get(a.prior_status, 'unknown'), status=STATES.get(a.new_status, 'unknown'),
                reverses_action_id=a.reverses_action_id) for a in history])
        if item.reason==FUSION_REASON:
            view.update(registry_rights=refs.get('registry_rights'),registry_review=refs.get('registry_review'),
                        map_policy=refs.get('policy'))
        return view

    def list(self):
        with session_at(self.app.database) as session:
            items = session.scalars(select(ReviewItem).where(ReviewItem.source_provider == PROVIDER,
                ReviewItem.reason.in_((REASON,FUSION_REASON))).order_by(ReviewItem.id).limit(1000)).all()
            return [self._view(session, row) for row in items]

    @staticmethod
    def _fusion_item(session, candidate_id, place_id):
        return session.scalar(select(ReviewItem).where(
            ReviewItem.source_provider==PROVIDER, ReviewItem.reason==FUSION_REASON,
            ReviewItem.source_record_id==stable_id('operates_place',candidate_id,place_id)))

    @staticmethod
    def _fusion_sources(observation, raw_place):
        place = permitted_place(raw_place)
        receipt = (place.persistence or {}) if place else {}
        if (not place or place.provider!='osm' or place.synthetic or observation.synthetic
                or place.source_license!='ODbL-1.0' or place.storage_scope!='isolated_business'
                or not receipt.get('committed') or receipt.get('partition')!='odbl'
                or not receipt.get('policy_hash') or not observation.rights_revision
                or not observation.observed_at <= datetime.now(timezone.utc) < observation.expires_at):
            raise LeadError('rights_denied')
        suggestion = pair(observation.view(),place)
        if not suggestion:
            raise LeadError('rights_denied')
        return place, suggestion

    def _fusion_snapshot(self, session, item, observation, place, suggestion, writable):
        versions = [observation.revision,place.source_version]
        policy = place.persistence['policy_hash']
        current = self._view(session,item) if item else None
        subject = observation.enterprise_id
        # A place can only have one currently confirmed legal operator.
        other = False
        for row in session.scalars(select(ReviewItem).where(
            ReviewItem.source_provider==PROVIDER,ReviewItem.reason==FUSION_REASON,
            ReviewItem.status=='relation_confirmed')):
            refs=json.loads(row.evidence_json)
            if (refs['place_id']==place.id and refs.get('subject')!=subject
                    and refs['source_versions'][1]==place.source_version
                    and refs.get('policy')==policy and self._active_permission(refs['permission'])):
                other=True
                break
        previous = json.loads(item.evidence_json) if item else {}
        stale = bool(current and (current['source_versions']!=versions or previous.get('policy')!=policy
              or previous.get('registry_rights')!=observation.rights_revision
              or previous.get('registry_review')!=observation.review_revision
              or not self._active_permission(previous['permission'])))
        status = current['status'] if current else 'unreviewed'
        conflict = bool(suggestion['conflict_fields']) or other
        revision=fingerprint(dict(action=current['revision'] if current else '0', versions=versions, policy=policy,
            registry_rights=observation.rights_revision,registry_review=observation.review_revision,
            registry_status=observation.status,conflict=conflict))
        return dict(candidate_id=observation.case_id,place_id=place.id,place_name=place.fields['company_name'],
            status='stale' if stale and status=='confirmed' else status, revision=revision,
            conflicts=suggestion['conflict_fields']+(['already_confirmed_operator'] if other else []),
            can_confirm=writable and observation.status=='evidence_usable' and not conflict and (status!='confirmed' or stale),
            can_reject=writable and status not in {'confirmed','rejected'},
            can_revoke=writable and status=='confirmed')

    @staticmethod
    def _active_permission(permission):
        try:
            RelationshipService._permission(RelationshipPermission.model_validate(permission))
        except (LeadError,ValueError):
            return False
        return True

    @safe_boundary
    def fusion_preview(self, observation, raw_place, *, writable=False):
        place,suggestion=self._fusion_sources(observation,raw_place)
        with session_at(self.app.database) as session:
            item=self._fusion_item(session,observation.case_id,place.id)
            return self._fusion_snapshot(session,item,observation,place,suggestion,writable)

    @staticmethod
    def _fusion_receipt(event, candidate_id, place_id):
        return dict(candidate_id=candidate_id,place_id=place_id,operation_id=event.operation_id,
                    status=STATES[event.new_status],action_id=event.id)

    @safe_boundary
    def fusion_operation(self,candidate_id,place_id,key,actor):
        with session_at(self.app.database) as session:
            item=self._fusion_item(session,candidate_id,place_id)
            event=session.scalar(select(ReviewAction).where(ReviewAction.operation_id==key,ReviewAction.actor==actor))
            if not item or not event or event.review_id!=item.id:
                raise LeadError('not_found')
            return self._fusion_receipt(event,candidate_id,place_id)

    @safe_boundary
    def fusion_apply(self,candidate_id,place_id,action,key,revision,actor,lookup,*,evidence_url=None):
        self.app.require_write()
        signature=fingerprint(dict(candidate_id=candidate_id,place_id=place_id,action=action,actor=actor,
                                   revision=revision,evidence_url=evidence_url))
        with session_at(self.app.database,write=True) as session:
            item=self._fusion_item(session,candidate_id,place_id)
            prior=session.scalar(select(ReviewAction).where(ReviewAction.operation_id==key))
            if prior:
                if (not item or prior.review_id!=item.id or prior.actor!=actor
                        or json.loads(prior.evidence_note or '{}').get('command_hash')!=signature):
                    raise LeadError('operation_conflict')
                return self._fusion_receipt(prior,candidate_id,place_id)
            observation,raw_place=lookup(candidate_id,place_id)
            place,suggestion=self._fusion_sources(observation,raw_place)
            preview=self._fusion_snapshot(session,item,observation,place,suggestion,True)
            if preview['revision']!=revision:
                raise LeadError('revision_conflict')
            if action not in {'confirm','reject','revoke'} or not preview['can_'+action]:
                raise LeadError('rights_denied')
            if (action=='confirm') != bool(evidence_url):
                raise LeadError('independent_evidence_required')
            if action=='confirm':
                from .contracts import RelationshipEvidence
                evidence_url=RelationshipEvidence.independent_origin(evidence_url)
            if not item:
                item=ReviewItem(source_provider=PROVIDER,source_record_id=stable_id('operates_place',candidate_id,place_id),
                                reason=FUSION_REASON,status='open',evidence_json='{}')
                session.add(item)
            if action in {'confirm','reject'}:
                permission=RelationshipPermission(place_provider='osm',persistence='permitted',review='permitted',
                    basis_url='https://www.openstreetmap.org/copyright',basis_reference='Current committed ODbL review projection',
                    reviewer=actor,reviewed_at=datetime.now(timezone.utc),expires_at=observation.expires_at)
                # No UEN, company name, coordinates, or OSM fields enter this journal.
                item.evidence_json=json.dumps(dict(schema_version='lead-collection.v1',candidate_id=candidate_id,
                    place_id=place_id,subject=observation.enterprise_id,source_versions=[observation.revision,place.source_version],
                    policy=place.persistence['policy_hash'],registry_rights=observation.rights_revision,
                    registry_review=observation.review_revision,
                    permission=permission.model_dump(mode='json')))
            session.flush()
            event=apply_action(session,item.id,'note',actor,'fusion_place_'+action,operation_id=key,
                expected_status=item.status,evidence_url=evidence_url,
                evidence_note=json.dumps(dict(command_hash=signature,requested_action=action)))
            status={'confirm':'confirmed','reject':'rejected','revoke':'revoked'}[action]
            item.status=event.new_status='relation_'+status
            session.flush()
            return self._fusion_receipt(event,candidate_id,place_id)

    def propose(self, candidate_id: str, place_id: str, permission: RelationshipPermission, *, command=None):
        self.app.require_write()
        permission = RelationshipPermission.model_validate(permission.model_dump())
        self._permission(permission)
        with session_at(self.app.database, write=True) as session:
            row, record, place = self._sources(session, candidate_id, place_id)
            provider = getattr(place,'source_provider',None) or place.provider
            if permission.place_provider != provider:
                raise LeadError('rights_denied')
            identity = stable_id('operates_place', candidate_id, place_id)
            existing = session.scalar(select(ReviewItem).where(ReviewItem.source_provider == PROVIDER,
                ReviewItem.source_record_id == identity, ReviewItem.reason == REASON))
            signature=fingerprint(dict(candidate_id=candidate_id,place_id=place_id,permission=permission.model_dump(mode='json'),command=command)) if command else None
            if command:
                prior=session.scalar(select(ReviewAction).where(ReviewAction.operation_id==command['operation_id']))
                if prior:
                    note=json.loads(prior.evidence_note or '{}')
                    if not existing or prior.review_id!=existing.id or note.get('proposal_hash')!=signature:raise LeadError('operation_conflict')
                    return self._view(session,existing)
                current=self._view(session,existing)['revision'] if existing else '0'
                if command['expected_revision']!=current:raise LeadError('revision_conflict')
            if existing and not command:
                return self._view(session, existing)
            refs = dict(schema_version='lead-collection.v1', candidate_id=candidate_id, place_id=place_id,
                source_versions=[record.source_version, place.source_version],
                permission=permission.model_dump(mode='json'))
            item = existing or ReviewItem(source_provider=PROVIDER, source_record_id=identity, reason=REASON,
                evidence_json=json.dumps(refs), status='open')
            if not existing:session.add(item)
            session.flush()
            if command:
                apply_action(session,item.id,'note',command['actor'],command['reason'],operation_id=command['operation_id'],
                    evidence_note=json.dumps(dict(proposal_hash=signature,requested_action='propose')),expected_status=item.status)
                session.flush()
            return self._view(session, item)

    def operation(self,key,actor):
        with session_at(self.app.database) as session:
            event=session.scalar(select(ReviewAction).where(ReviewAction.operation_id==key,ReviewAction.actor==actor))
            if not event:return dict(state='not_found',operation_id=key,receipt=None)
            item=session.get(ReviewItem,event.review_id)
            if not item or item.source_provider!=PROVIDER:raise LeadError('not_found')
            row=self._view(session,item)
            return dict(state='persisted',operation_id=key,receipt=dict(relationship_id=row['relationship_id'],candidate_id=row['candidate_id'],
                revision=event.id,action_id=event.id,status=STATES.get(event.new_status,'unknown'),replayed=True))

    def review(self, command: RelationshipCommand):
        self.app.require_write()
        command = RelationshipCommand.model_validate(command.model_dump())
        signature = fingerprint(command.model_dump(mode='json'))
        with session_at(self.app.database, write=True) as session:
            item = session.scalar(select(ReviewItem).where(ReviewItem.source_provider == PROVIDER,
                ReviewItem.source_record_id == command.relationship_id, ReviewItem.reason == REASON))
            if not item:
                raise LeadError('not_found')
            prior = session.scalar(select(ReviewAction).where(ReviewAction.operation_id == command.operation_id))
            if prior:
                if prior.review_id != item.id:
                    raise LeadError('operation_conflict')
                note = json.loads(prior.evidence_note or '{}')
                if not isinstance(note, dict) or note.get('command_hash') != signature:
                    raise LeadError('operation_conflict')
                return dict(relationship_id=command.relationship_id, action_id=prior.id, revision=prior.id,
                            status=STATES.get(prior.new_status, 'unknown'), replayed=True)
            current = self._view(session, item)
            if current['revision'] != command.expected_revision:
                raise LeadError('revision_conflict')
            if command.action == 'confirm':
                permission = RelationshipPermission.model_validate(current['permission'])
                self._permission(permission)
                row, record, place = self._sources(session, current['candidate_id'], current['place_id'])
                provider = getattr(place,'source_provider',None) or place.provider
                if permission.place_provider != provider:
                    raise LeadError('rights_denied')
                if current['source_versions'] != [record.source_version, place.source_version]:
                    raise LeadError('source_version_changed')
                evidence = command.evidence
                if (not evidence or evidence.rights_status != 'permitted' or evidence.uen != row.uen
                    or evidence.place_id != current['place_id'] or evidence.country_code != record.country_code):
                    raise LeadError('independent_evidence_required')
            if command.action == 'undo' and (not current['history'] or current['history'][-1]['action'] == 'undo'):
                raise LeadError('no_reversible_action')
            note = json.dumps(dict(command_hash=signature, requested_action=command.action,
                evidence=command.evidence.model_dump(mode='json') if command.evidence else None))
            # Existing review journal handles audit, unique operation IDs and undo.
            # These reference-only rows have no Company/SourceRecord, so no company
            # confirmation dimension is changed by note or undo.
            event = apply_action(session, item.id, 'undo' if command.action == 'undo' else 'note',
                command.actor, command.reason, operation_id=command.operation_id, evidence_note=note,
                evidence_url=command.evidence.url if command.evidence else None,
                expected_status=item.status)
            if command.action != 'undo':
                item.status = {'confirm':'relation_confirmed','reject':'relation_rejected','defer':'relation_deferred'}[command.action]
                event.new_status = item.status
            session.flush()
            return dict(relationship_id=command.relationship_id, action_id=event.id, revision=event.id,
                        status=STATES.get(item.status, 'unknown'), replayed=False)
