"""Finite owner-approved Overture group plans and immutable child bindings."""

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid5

from pydantic import Field, model_validator

from ..b2b_sources.models import SafeModel
from ..lead_collection.contracts import fingerprint
from .collection_live import _verified_decision
from .contracts import WorkerError
from .overture_range import RangeDecision


BATCH_KIND = 'sg_overture_batch_decision'
BATCH_ACTION = 'sg_overture_batch_review'
DISPATCH_KIND = 'sg_overture_batch_dispatch'
DISPATCH_ACTION = 'sg_overture_batch_child'
REVOKE_KIND = 'sg_overture_batch_revocation'
REVOKE_ACTION = 'sg_overture_batch_revoke'
CHILD_DURATION = timedelta(minutes=14)
BATCH_DURATION = timedelta(days=7)


class BatchAuthorization(SafeModel):
    """One bounded child per complete group, with an immutable cumulative budget."""

    template: RangeDecision
    committed_groups: tuple[int, ...]
    requests_by_group: tuple[int, ...] = Field(min_length=1, max_length=32)
    expires_at: datetime

    @model_validator(mode='after')
    def validate_scope(self):
        template = self.template
        plan = template.sealed_plan
        if (plan is None or template.limits.profile != 'sg_overture_range_v3'
                or template.transport_policy != 'overture_resume_transport_v1'
                or not template.commit_complete_groups or template.batch_group_index is not None
                or template.scope.etag is not None or template.resume_execution_id is not None
                or self.expires_at.utcoffset() is None or template.issued_at.utcoffset() is None
                or not template.issued_at < self.expires_at <= template.issued_at + BATCH_DURATION
                or template.valid_until != min(template.issued_at + CHILD_DURATION, self.expires_at)
                or not self._ordered_prefix(self.committed_groups)
                or len(self.groups) != len(self.requests_by_group)
                or any(not 3 <= limit <= template.limits.max_requests for limit in self.requests_by_group)
                or any(limit > template.source_daily_requests for limit in self.requests_by_group)):
            raise ValueError('overture_batch_scope')
        return self

    @property
    def groups(self):
        return self.template.sealed_plan.row_groups[len(self.committed_groups):]

    @property
    def total_requests(self):
        return sum(self.requests_by_group)

    def _ordered_prefix(self, committed):
        return committed == self.template.sealed_plan.row_groups[:len(committed)]

    def children(self):
        return tuple(uuid5(self.template.operation_id, f'overture-group:{group}') for group in self.groups)

    def next_state(self, committed, *, utc_used, campaign_used, now):
        if not self._ordered_prefix(committed) or len(committed) < len(self.committed_groups):
            raise WorkerError('authorization_scope')
        if len(committed) == len(self.template.sealed_plan.row_groups):
            return 'completed'
        if not self.template.issued_at <= now < self.expires_at or now + CHILD_DURATION > self.expires_at:
            return 'expired'
        index = len(committed) - len(self.committed_groups)
        required = self.requests_by_group[index]
        if campaign_used + required > self.total_requests:
            return 'request_budget'
        day = now.astimezone(timezone.utc).date()
        if utc_used + required > self.template.source_daily_requests or (now + CHILD_DURATION).astimezone(timezone.utc).date() != day:
            return 'waiting_quota'
        return 'ready'

    def decision(self, group, now):
        if group not in self.groups or not self.template.issued_at <= now <= self.expires_at - CHILD_DURATION:
            raise WorkerError('authorization_scope')
        if now.astimezone(timezone.utc).date() != (now + CHILD_DURATION).astimezone(timezone.utc).date():
            raise WorkerError('request_budget')
        index = self.groups.index(group)
        limits = self.template.limits.model_copy(update={'max_requests': self.requests_by_group[index]})
        scope = self.template.scope.model_copy(update={'received_at':now})
        return self.template.model_copy(update=dict(operation_id=self.children()[index], batch_group_index=group,
            scope=scope, limits=limits, issued_at=now, valid_until=now + CHILD_DURATION))

    def verify_child(self, decision):
        try:
            return self.decision(decision.batch_group_index, decision.issued_at) == decision
        except WorkerError:
            return False


def latest_batch(con, management):
    row = con.execute('SELECT natural_key FROM objects WHERE kind=? ORDER BY rowid DESC LIMIT 1',
                      (BATCH_KIND,)).fetchone()
    return read_batch(con, management, row[0]) if row is not None else None


def read_batch(con, management, key):
    try:
        value, actor = _verified_decision(con, management, BATCH_KIND, key, BATCH_ACTION)
        batch = BatchAuthorization.model_validate(value['batch'])
        if (batch.template.scope.synthetic or str(batch.template.operation_id) != key or str(batch.template.owner_id) != actor
                or fingerprint(value['permission']) != batch.template.permission_sha256):
            raise WorkerError('authorization_scope')
        return batch, value['permission'], actor
    except (KeyError, ValueError, TypeError) as error:
        raise WorkerError('authorization_scope') from error


def revoked(con, management, key, actor):
    row = con.execute('''SELECT natural_key FROM objects WHERE kind=? AND json_extract(value,'$.batch_id')=?
                      ORDER BY rowid DESC LIMIT 1''', (REVOKE_KIND, key)).fetchone()
    if row is None:
        return False
    value, signer = _verified_decision(con, management, REVOKE_KIND, row[0], REVOKE_ACTION)
    if value != {'batch_id': key} or signer != actor:
        raise WorkerError('authorization_scope')
    return True


def _dispatch(con, management, operation):
    value, actor = _verified_decision(con, management, DISPATCH_KIND, str(operation), DISPATCH_ACTION)
    try:
        decision = RangeDecision.model_validate(value['execution'])
        batch, permission, owner = read_batch(con, management, value['batch_id'])
        if actor != owner or str(decision.operation_id) != str(operation) or not batch.verify_child(decision):
            raise WorkerError('authorization_scope')
        return {**value, 'permission': permission}, actor, decision
    except (KeyError, ValueError, TypeError) as error:
        raise WorkerError('authorization_scope') from error


def previous_dispatch(con, management, operation):
    value, actor, _ = _dispatch(con, management, operation)
    return value, actor


def verify_dispatch(owner, connection, con, decision):
    value, actor, recorded = _dispatch(con, owner.service, decision.operation_id)
    now = datetime.now(timezone.utc)
    employee = owner._current(con)
    active = latest_batch(con, owner.service)
    if (recorded != decision or active is None or str(active[0].template.operation_id) != value['batch_id']
            or not employee or employee['id'] != actor or not owner._reusable(con, employee, connection, now)
            or not decision.issued_at <= now < decision.valid_until):
        raise WorkerError('authorization_scope')
    if revoked(con, owner.service, value['batch_id'], actor):
        raise WorkerError('authorization_revoked')
