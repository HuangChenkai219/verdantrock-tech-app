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
        latest = session.scalar(select(ACRAAction).where(ACRAAction.candidate_id == row.id)
            .order_by(ACRAAction.created_at.desc(), ACRAAction.id.desc()))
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
