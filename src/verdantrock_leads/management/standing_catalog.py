"""Read-only catalog over Owner-scoped immutable standing grant snapshots."""
from uuid import UUID

from ..api.auth import ApiError
from .standing import KINDS, TRANSITIONS


def catalog(runtime, con, actor, body):
    if set(body) - {'operation', 'after_id'}:
        raise ApiError('invalid_input', 422)
    after = body.get('after_id', '')
    if after != '':
        try:
            if str(UUID(after)) != after:
                raise ValueError
        except (ValueError, TypeError, AttributeError):
            raise ApiError('invalid_input', 422) from None
    standing = runtime.standing
    standing._owner_scope(actor, {'SG': []})
    rows = con.execute('SELECT * FROM objects WHERE kind=? AND owner=? AND id>? ORDER BY id LIMIT 51',
                       (KINDS['grant'], actor.employee_id, after)).fetchall()
    try:
        policy = runtime.require_policy(actor, con=con)
    except ApiError:
        policy = None
    items = []
    for row in rows[:50]:
        head = runtime.service._row(row)
        current = standing._snapshot(con, head)
        standing._owner_scope(actor, current['terms']['regions'])
        history = standing.history(con, actor, dict(kind='grant', id=head['id'], before_revision=head['revision']))
        status = history['current_status']
        actions = [f'standing_{action}' for action, (states, _, _) in TRANSITIONS.items()
                   if action != 'supplement' and status in states
                   and (policy or action in {'pause', 'revoke'})
                   and (action not in {'activate', 'resume'} or history['activation_ready'])]
        items.append(dict(snapshot=current, current_status=status, blocked_reason=history['blocked_reason'], actions=actions))
    return dict(schema='standing-desktop.v1', items=items, next_after_id=rows[49]['id'] if len(rows)>50 else None,
                executable=False, real_network_enabled=False)
