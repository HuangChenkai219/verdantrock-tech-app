"""Revision history for the SG scoring policy in the existing Owner journal."""
from datetime import datetime, timezone
import json

from ..api.auth import ApiError
from .contracts import fingerprint
from .fusion_scoring import ScoringRules

KIND = 'lead_fusion_scoring_revision'
ACTION = 'lead_fusion_scoring_saved'
SNAPSHOT_KIND = 'lead_fusion_score_snapshot'
BATCH_KIND = 'lead_fusion_score_batch'
BATCH_ACTION = 'lead_fusion_scores_recomputed'
REFRESH_ACTION = 'lead_fusion_current_score_refreshed'
REFRESH_LIMIT = 12


def _snapshot_key(snapshot):
    return snapshot['enterprise_id']+':'+fingerprint(snapshot)


class ScoringSettings:
    def __init__(self, management, base_rules, verify_owner):
        self.management = management
        self.base_rules = base_rules
        self.verify_owner = verify_owner

    def _owner(self, con, actor):
        self.management._actor(con, actor, admin=True)
        owner = self.verify_owner(con)
        if not owner or owner['id'] != actor.employee_id or 'SG' not in actor.countries:
            raise ApiError('owner_session_required',401)

    def _recent(self, con, limit):
        return con.execute('''SELECT id,revision,value,owner,natural_key,created_at FROM objects
            WHERE kind=? ORDER BY rowid DESC LIMIT ?''',(KIND,limit)).fetchall()

    @staticmethod
    def _view(con, row):
        values = json.loads(row['value'])
        rule = ScoringRules.model_validate(values['rules'])
        if row['revision'] != 0 or values['revision'] != rule.revision or not con.execute(
            "SELECT 1 FROM audit WHERE actor=? AND target=? AND action=? AND result='success'",
            (row['owner'],row['id'],ACTION)).fetchone():
            raise ApiError('fusion_scoring_history_unverified',503)
        return dict(id=row['id'],revision=rule.revision,rules=rule.model_dump(mode='json'),
                    saved_at=row['created_at'],operation_id=row['natural_key'])

    def _current(self, con):
        latest = self._recent(con,1)
        if latest:
            return self._view(con,latest[0])
        baseline = self.base_rules()
        return dict(id=None,revision=baseline.revision,rules=baseline.model_dump(mode='json'),
                    saved_at=None,operation_id=None)

    def current_rules(self):
        with self.management.connect() as con:
            return ScoringRules.model_validate(self._current(con)['rules'])

    def read(self, actor, *, writable):
        with self.management.connect() as con:
            self._owner(con,actor)
            history = self._recent(con,21)
            return dict(current=self._current(con),history=[self._view(con,row) for row in history[:20]],
                        history_partial=len(history)>20,writable=writable)

    def save(self, actor, operation, expected_revision, rules):
        rules = ScoringRules.model_validate(rules.model_dump())
        with self.management.connect() as con:
            self._owner(con,actor)
        values=dict(rules=rules.model_dump(mode='json'),revision=rules.revision)

        def work(con, _):
            self._owner(con,actor)
            current = self._current(con)
            if current['revision'] != expected_revision:
                raise ApiError('revision_conflict',409)
            for event in ('UPDATE','DELETE'):
                con.execute(f'''CREATE TRIGGER IF NOT EXISTS lead_fusion_scoring_no_{event.lower()}
                    BEFORE {event} ON objects WHEN OLD.kind='{KIND}'
                    BEGIN SELECT RAISE(ABORT,'lead_fusion_scoring_revision_immutable'); END''')
            row=self.management._insert(con,KIND,actor.employee_id,values,operation)
            return dict(id=row['id'],revision=rules.revision,prior_revision=expected_revision,
                        operation_id=operation,saved_at=row['created_at'])

        return self.management._command(actor,operation,expected_revision,ACTION,None,values,work,admin=True)

    def operation(self, actor, operation):
        with self.management.connect() as con:
            self._owner(con,actor)
            row=con.execute('''SELECT result FROM commands WHERE actor=? AND operation_id=?''',
                            (actor.employee_id,operation)).fetchone()
            if not row:
                raise ApiError('not_found',404)
            result=json.loads(row['result'])
            record=con.execute('SELECT * FROM objects WHERE id=? AND kind=? AND natural_key=?',
                              (result.get('id'),KIND,operation)).fetchone()
            if record is None or result.get('operation_id')!=operation:
                raise ApiError('not_found',404)
            self._view(con,record)
            return result

    def recompute(self, actor, operation, expected_revision, fusion):
        with self.management.connect() as con:
            self._owner(con,actor)

        def work(con, _):
            self._owner(con,actor)
            current = self._current(con)
            if current['revision'] != expected_revision:
                raise ApiError('revision_conflict',409)
            service = fusion(ScoringRules.model_validate(current['rules']))
            snapshots, excluded, partial = service.scoring_batch()
            if partial:
                raise ApiError('fusion_scoring_sources_incomplete',409)
            now = service.clock().astimezone(timezone.utc).isoformat()
            con.execute("DELETE FROM objects WHERE kind=? AND json_extract(value,'$.expires_at')<=?",
                        (SNAPSHOT_KIND,now))
            recorded = 0
            for snapshot in snapshots:
                recorded += self._append_snapshot(con,actor,snapshot)
            counts=dict(scored=len(snapshots),recorded=recorded,unchanged=len(snapshots)-recorded,excluded=excluded,
                        review_required=sum(row['needs_review'] for row in snapshots))
            row = self.management._insert(con,BATCH_KIND,actor.employee_id,
                dict(revision=expected_revision,operation_id=operation,computed_at=now,**counts),operation)
            return dict(id=row['id'],**row['value'])

        return self.management._command(actor,operation,expected_revision,BATCH_ACTION,None,{},work,admin=True)

    def _snapshot_exists(self, con, snapshot):
        return con.execute('SELECT 1 FROM objects WHERE kind=? AND natural_key=?',
                           (SNAPSHOT_KIND,_snapshot_key(snapshot))).fetchone() is not None

    def _append_snapshot(self, con, actor, snapshot, *, audit_action=None):
        if self._snapshot_exists(con,snapshot):
            return 0
        row = self.management._insert(con,SNAPSHOT_KIND,actor.employee_id,snapshot,_snapshot_key(snapshot))
        if audit_action:
            self.management._audit(con,actor.employee_id,row['id'],audit_action)
        return 1

    def refresh_current(self, actor, identities, fusion):
        """Append snapshots for the host-selected page of currently eligible formal leads."""
        if len(identities)>REFRESH_LIMIT:
            raise ApiError('invalid_input',422)
        with self.management.connect() as con:
            self._owner(con,actor)
            current = self._current(con)
            service = fusion(ScoringRules.model_validate(current['rules']))
            changed = []
            for identity in dict.fromkeys(identities):
                snapshot = service.scoring_source(identity)
                if snapshot and not self._snapshot_exists(con,snapshot):
                    changed.append(identity)
        if not changed:
            return 0
        with self.management.connect(True) as con:
            self._owner(con,actor)
            if self._current(con)['revision'] != current['revision']:
                raise ApiError('revision_conflict',409)
            written = 0
            for identity in changed:
                snapshot = service.scoring_source(identity)
                if snapshot:
                    written += self._append_snapshot(con,actor,snapshot,audit_action=REFRESH_ACTION)
            return written

    def recompute_operation(self, actor, operation):
        with self.management.connect() as con:
            self._owner(con,actor)
            row = con.execute('SELECT id,value FROM objects WHERE kind=? AND owner=? AND natural_key=?',
                              (BATCH_KIND,actor.employee_id,operation)).fetchone()
            if not row or not con.execute("SELECT 1 FROM audit WHERE actor=? AND target=? AND action=? AND result='success'",
                                          (actor.employee_id,row['id'],BATCH_ACTION)).fetchone():
                raise ApiError('not_found',404)
            return dict(id=row['id'],**json.loads(row['value']))

    def history(self, actor, identity, fusion):
        with self.management.connect() as con:
            self._owner(con,actor)
            current = fusion.scoring_source(identity)
            if current is None:
                raise ApiError('not_found',404)
            now = fusion.clock().astimezone(timezone.utc).isoformat()
            prefix = identity+':'
            rows = con.execute('''SELECT natural_key,value,created_at FROM objects WHERE kind=? AND owner=?
                AND natural_key>=? AND natural_key<? AND json_extract(value,'$.source_scope')=?
                AND json_extract(value,'$.expires_at')>? ORDER BY rowid DESC LIMIT 21''',
                (SNAPSHOT_KIND,actor.employee_id,prefix,prefix+'g',current['source_scope'],now)).fetchall()
            items = []
            for row in rows[:20]:
                snapshot = json.loads(row['value'])
                if row['natural_key'] != prefix+fingerprint(snapshot):
                    raise ApiError('fusion_scoring_history_unverified',503)
                items.append(dict(recorded_at=row['created_at'],scores=snapshot['scores']))
            return dict(items=items,partial=len(rows)>20)
