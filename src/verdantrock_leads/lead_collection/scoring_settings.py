"""Revision history for the SG scoring policy in the existing Owner journal."""
import json

from ..api.auth import ApiError
from .fusion_scoring import ScoringRules

KIND = 'lead_fusion_scoring_revision'
ACTION = 'lead_fusion_scoring_saved'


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
