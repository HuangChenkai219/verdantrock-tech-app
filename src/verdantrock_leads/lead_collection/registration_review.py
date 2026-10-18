"""Transactional facade for existing ACRA dimension review, not another engine."""
import json
from sqlalchemy import select

from ..models import ReviewAction
from ..review import apply_action
from ..b2b_sources.acra.db import ACRAAction
from ..b2b_sources.acra.service import ACRAService
from ..b2b_sources.adapter import field_allowed
from .bridges import session_at
from .contracts import RegistrationReviewCommand, fingerprint
from .errors import LeadError


def _latest(session, candidate_id):
    return session.scalar(select(ACRAAction).where(ACRAAction.candidate_id == candidate_id)
        .order_by(ACRAAction.created_at.desc(), ACRAAction.id.desc()))


def review_capabilities(app, candidate_id):
    """Project existing rights/undo constraints; never perform a review."""
    with session_at(app.database) as session:
        row, record, rights = app.registry.read(session, candidate_id)
        latest = _latest(session, row.id)
        writable = app.allow_writes and app.registry.permits(record, rights, 'crm') and not record.synthetic
        dimension = latest.action.removeprefix('review_') if latest and latest.action.startswith('review_') else None
        reversible = dimension in {'industry', 'production', 'factory'} and all(
            getattr(row, key) == value for key, value in json.loads(latest.after_json).items())
        return dict(candidate_id=row.id, revision=latest.id if latest else '0',
            dimensions=['industry','production','factory'] if writable else [],
            actions=['confirm','reject','defer'] if writable else [],
            undo_dimension=dimension if writable and reversible else None,
            blocked_reason=None if writable else 'rights_denied',
            confirmation_requires=['independent_evidence_url','permitted_rights','rights_basis'])


def operation_receipt(app, candidate_id, operation_id, actor):
    """Read the existing transactional journal. Absence is not permission to retry."""
    with session_at(app.database) as session:
        row, record, rights = app.registry.read(session, candidate_id)
        if not app.registry.permits(record, rights, 'crm'):
            raise LeadError('rights_denied')
        prior = session.scalar(select(ReviewAction).where(ReviewAction.operation_id == operation_id))
        if prior is None:
            return dict(state='not_found', operation_id=operation_id, receipt=None)
        if prior.review_id != row.review_id or prior.actor != actor:
            raise LeadError('rights_denied')
        note = json.loads(prior.evidence_note or '{}')
        if 'registration_command_hash' not in note or 'receipt' not in note:
            raise LeadError('operation_conflict')
        return dict(state='persisted',operation_id=operation_id,receipt=note['receipt']|{'operation_id':operation_id})


def review_registration(app, command: RegistrationReviewCommand) -> dict:
    app.require_write()
    command = RegistrationReviewCommand.model_validate(command.model_dump())
    digest = fingerprint(command.model_dump(mode='json'))
    with session_at(app.database, write=True) as session:
        row, record, rights = app.registry.read(session, command.candidate_id)
        if not app.registry.permits(record, rights, 'crm') or record.synthetic:
            raise LeadError('rights_denied')
        prior = session.scalar(select(ReviewAction).where(ReviewAction.operation_id == command.operation_id))
        if prior:
            if prior.review_id != row.review_id:
                raise LeadError('operation_conflict')
            try:
                note = json.loads(prior.evidence_note or '{}')
            except ValueError:
                raise LeadError('operation_conflict') from None
            if not isinstance(note, dict) or note.get('registration_command_hash') != digest:
                raise LeadError('operation_conflict')
            return {**note['receipt'], 'replayed': True}
        latest = _latest(session, row.id)
        if command.expected_revision != (latest.id if latest else '0'):
            raise LeadError('revision_conflict')
        service = ACRAService(session, app.acra_config)
        if command.action == 'undo':
            if not latest or latest.action == 'undo':
                raise LeadError('no_reversible_action')
            if latest.action != 'review_' + command.dimension:
                raise LeadError('invalid_input')
            action_id = service.undo_review(latest.id, command.actor, command.reason)
        else:
            if command.action == 'confirm' and (not command.evidence_url or command.rights_status != 'permitted'
                                                or len(command.rights_basis.strip()) < 10):
                raise LeadError('independent_evidence_required')
            value = {'confirm': 'confirmed', 'reject': 'rejected', 'defer': 'unknown'}[command.action]
            try:
                action_id = service.review(row.id, command.dimension, value, command.actor,
                    command.reason, command.evidence_url)
            except ValueError:
                raise LeadError('independent_evidence_required') from None
        receipt = dict(candidate_id=row.id, revision=action_id, action_id=action_id,
            industry_confirmation=row.industry_confirmation, production_confirmation=row.production_confirmation,
            factory_confirmation=row.factory_confirmation, sales_approval=row.sales_approval, replayed=False)
        # An ordinary journal note provides operation-key uniqueness; it never
        # confirms another dimension or replaces the original ACRA audit action.
        apply_action(session, row.review_id, 'note', command.actor, command.reason,
            operation_id=command.operation_id, evidence_url=command.evidence_url,
            evidence_note=json.dumps(dict(registration_command_hash=digest, receipt=receipt,
                                         rights_basis=command.rights_basis)))
        return receipt
