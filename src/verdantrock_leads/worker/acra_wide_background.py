"""Owner-approved background continuation for one existing wide campaign."""

from datetime import datetime

from . import acra_wide_campaign as campaign
from .acra_wide_projection import _canonical_operation
from .collection_live import _verified_decision
from .contracts import WorkerError


KIND = 'acra_wide_campaign_background'
ACTION = 'acra_wide_campaign_background_configure'
CONTINUABLE_STATES = frozenset({'queued', 'running', 'waiting_budget', 'rate_limit_busy', 'needs_reconciliation'})


def _bound_campaign(registry, con, campaign_id):
    grant, owner = campaign.current(registry, con=con)
    if not grant or grant['campaign_id'] != campaign_id or grant['binding'] != registry.binding:
        return None, None
    if (registry.clock() >= datetime.fromisoformat(grant['valid_until'])
            or campaign._revoked(registry, con, campaign_id)):
        return None, None
    return grant, owner


def enabled(registry, campaign_id):
    if not campaign_id:
        return False
    with registry.management.connect() as con:
        row = con.execute('''SELECT natural_key FROM objects WHERE kind=? AND json_extract(value,'$.campaign_id')=?
            ORDER BY rowid DESC LIMIT 1''', (KIND, campaign_id)).fetchone()
        if not row:
            return False
        value, approver = _verified_decision(con, registry.management, KIND, row[0], ACTION)
        if value['enabled'] is not True:
            return False
        grant, owner = _bound_campaign(registry, con, campaign_id)
        return bool(grant and owner == approver and value['binding'] == registry.binding)


def configure(registry, actor, operation, campaign_id, enable, *, verify_owner):
    operation = _canonical_operation(str(operation))
    value = dict(campaign_id=campaign_id, binding=registry.binding, enabled=enable)

    def save(con, _):
        registry._verified(con, actor, verify_owner)
        grant, owner = _bound_campaign(registry, con, campaign_id)
        if type(enable) is not bool or not grant or actor.employee_id != owner:
            raise WorkerError('authorization_scope')
        for event in ('UPDATE', 'DELETE'):
            con.execute(f"""CREATE TRIGGER IF NOT EXISTS acra_wide_background_no_{event.lower()}
                BEFORE {event} ON objects WHEN OLD.kind='{KIND}'
                BEGIN SELECT RAISE(ABORT,'immutable ACRA wide background decision'); END""")
        row = registry.management._insert(con, KIND, actor.employee_id, value, operation)
        return {'id': row['id'], **value}

    return registry.management._command(actor, operation, None, ACTION, None, value, save, admin=True)
