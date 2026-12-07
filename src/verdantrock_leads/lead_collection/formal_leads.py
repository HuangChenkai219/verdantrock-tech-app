"""Formal lead admission references in the existing audited command store.

Source fields stay in their owning stores. Admission, public reads, and CRM
receive separately checked projections of current evidence.
"""
import json
from collections import Counter
from datetime import date, datetime, timezone
from typing import Literal

from pydantic import AwareDatetime, Field

from ..api.auth import ApiError
from ..b2b_sources.acra.adapter import valid_uen
from ..b2b_sources.models import SafeModel
from .contracts import fingerprint, stable_id
from .errors import LeadError

GRANT = 'formal_lead_destination_review'
LEAD = 'formal_lead_admission'
ADMIT = 'formal_lead_admitted'
BATCH_ADMIT = 'formal_lead_batch_admitted'
BATCH_ADMISSION_LIMIT = 100
POLICY = 'formal_lead_destination_reviewed'
FOLLOWUP = 'formal_lead_followup'
FOLLOWUP_ACTION = 'formal_lead_followup_recorded'
EXPORT_BLOCKED_REASON = 'export_denied'
PUBLIC_FIELDS = frozenset({'name', 'registration_id'})
SEARCH_SCAN_LIMIT = 1000
FollowUpStage = Literal['new','contacted','qualifying','waiting','closed']
FollowUpPriority = Literal['low','normal','high']
FollowUpOutcome = Literal['internal_review','contact_made','no_reply','meeting','qualified','closed']
FollowUpSort = Literal['newest','priority']
PRIORITY_RANK = {'low':0,'normal':1,'high':2}


class FollowUpCommand(SafeModel):
    """User-entered workflow facts, without copied source fields or free-text contact data."""

    stage: FollowUpStage
    priority: FollowUpPriority
    outcome: FollowUpOutcome
    next_followup_on: date | None = None


class DestinationReview(SafeModel):
    """Minimum SG registry fields admitted under an independent Owner decision."""

    dataset_id: str = Field(pattern=r'^d_[a-f0-9]{32}$')
    review_reference: str = Field(min_length=1, max_length=200)
    expires_at: AwareDatetime
    lead_fields: list[Literal['name', 'registration_id']]
    crm_fields: list[Literal['name', 'registration_id']] = Field(default_factory=list)


class AdmissionEvidence(SafeModel):
    enterprise_id: str
    country_code: Literal['SG']
    uen: str
    name: str = Field(min_length=1, max_length=300)
    dataset_ids: list[str] = Field(min_length=1, max_length=27)
    source_revision: str = Field(min_length=1, max_length=100)
    identity_confirmed: bool
    commercial_relevance: bool
    identity_conflict: bool
    automatic_commercial_relevance: bool = False
    synthetic: bool = False


class FormalLeadService:
    def __init__(self, management, source, *, verify_owner, clock=None, synthetic=False, source_many=None,
                 admission_cohort=None):
        self.management = management
        self.source = source
        self.source_many = source_many
        self.admission_cohort = admission_cohort
        self.verify_owner = verify_owner
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.synthetic = synthetic
        self.crm_status = None

    def _owner(self, con, principal):
        self.management._actor(con, principal, admin=True)
        owner = self.verify_owner(con)
        if not owner or owner['id'] != principal.employee_id or 'SG' not in principal.countries:
            raise ApiError('owner_session_required', 401)

    @staticmethod
    def _protect(con):
        for event in ('UPDATE', 'DELETE'):
            con.execute(f'''CREATE TRIGGER IF NOT EXISTS formal_lead_no_{event.lower()}
                BEFORE {event} ON objects WHEN OLD.kind IN ('{GRANT}','{LEAD}')
                BEGIN SELECT RAISE(ABORT,'formal lead record is immutable'); END''')

    def review_destination(self, principal, key, review: DestinationReview, *, revoke=False):
        """Trusted native host command. The HTTP installer never exposes issuance."""
        if (set(review.lead_fields) != PUBLIC_FIELDS or
                review.crm_fields and set(review.crm_fields) != PUBLIC_FIELDS):
            raise ApiError('destination_field_scope', 422)
        payload = dict(review=review.model_dump(mode='json'), revoked=revoke,
                       scope='singapore_registry', synthetic=self.synthetic)
        with self.management.connect() as con:
            self._owner(con, principal)

        def work(con, _):
            self._owner(con, principal)
            if not revoke and review.expires_at <= self.clock():
                raise ApiError('destination_review_expired', 409)
            self._protect(con)
            row = self.management._insert(con, GRANT, principal.employee_id, payload, key)
            return dict(id=row['id'], **payload)

        return self.management._command(principal, key, None, POLICY, None, payload, work, admin=True)

    def _grants(self, con, dataset_ids, purpose):
        ids = []
        for dataset_id in sorted(set(dataset_ids)):
            row = con.execute('''SELECT * FROM objects WHERE kind=?
                AND json_extract(value,'$.review.dataset_id')=?
                ORDER BY rowid DESC LIMIT 1''', (GRANT, dataset_id)).fetchone()
            if not row or row['revision'] != 0:
                return []
            value = json.loads(row['value'])
            command = con.execute('SELECT digest,result FROM commands WHERE actor=? AND operation_id=?',
                                  (row['owner'], row['natural_key'])).fetchone()
            audited = con.execute("SELECT 1 FROM audit WHERE target=? AND actor=? AND action=? AND result='success'",
                                  (row['id'], row['owner'], POLICY)).fetchone()
            if (not command or not audited or json.loads(command['result']) != dict(id=row['id'], **value) or
                    command['digest'] != fingerprint(dict(action=POLICY,target=None,revision=None,payload=value)) or
                    value['revoked'] or value['synthetic'] != self.synthetic):
                return []
            review = DestinationReview.model_validate(value['review'])
            if review.expires_at <= self.clock() or set(getattr(review, purpose + '_fields')) != PUBLIC_FIELDS:
                return []
            ids.append(row['id'])
        return ids

    def _evidence(self, enterprise_id):
        return self._current_evidence(enterprise_id, lambda: self.source(enterprise_id))

    def _current_evidence(self, enterprise_id, read):
        try:
            value = read()
        except (ApiError, LeadError) as error:
            if error.code not in {'not_found', 'rights_denied', 'acra_candidate_unavailable'} and getattr(error, 'status', None) not in {403, 404}:
                raise
            return None
        if not value:
            return None
        evidence = AdmissionEvidence.model_validate(value)
        if (evidence.enterprise_id != enterprise_id or not valid_uen(evidence.uen) or
                enterprise_id != stable_id('registered_entity', 'SG-ACRA', evidence.uen) or
                evidence.synthetic != self.synthetic):
            return None
        return evidence

    def _evidence_for_rows(self, rows):
        ids = tuple(dict.fromkeys(row['value']['enterprise_id'] for row in rows))
        if not ids or self.source_many is None:
            return {identity: self._evidence(identity) for identity in ids}
        observed = self.source_many(ids)
        return {identity: self._current_evidence(identity, lambda: observed.get(identity)) for identity in ids}

    @staticmethod
    def _lead_id(enterprise_id):
        return stable_id('formal_sales_lead', enterprise_id)

    @staticmethod
    def _scope(principal):
        if 'SG' not in principal.countries:
            raise ApiError('scope_forbidden',403)

    def _decision(self, con, enterprise_id, evidence, *, automatic=False):
        selected = self._grants(con, evidence.dataset_ids, 'lead') if evidence else []
        reason = ('source_not_available' if not evidence else
                  'identity_conflict' if evidence.identity_conflict else
                  'identity_unconfirmed' if not evidence.identity_confirmed else
                  'commercial_evidence_missing' if not evidence.commercial_relevance else
                  'lead_destination_rights_required' if not selected else
                  'independent_business_evidence_required' if automatic and not evidence.automatic_commercial_relevance
                  else None)
        return dict(eligible=reason is None, blocked_reason=reason,
                    lead_id=self._lead_id(enterprise_id),
                    revision=fingerprint(dict(enterprise_id=enterprise_id,evidence=evidence.source_revision if evidence else None,
                                              grant_ids=selected,reason=reason)))

    def _lead_decision(self, con, row, evidence):
        return self._decision(con, row['value']['enterprise_id'], evidence,
                              automatic=row['value'].get('rules_admission') is True)

    def preview(self, principal, enterprise_id):
        self._scope(principal)
        evidence = self._evidence(enterprise_id)
        with self.management.connect() as con:
            row = self._find(con, self._lead_id(enterprise_id))
            return self._lead_decision(con,row,evidence) if row else self._decision(con,enterprise_id,evidence)

    def admit(self, principal, enterprise_id, key, revision, *, confirmed):
        self._scope(principal)
        if not confirmed:
            raise ApiError('confirmation_required', 422)
        with self.management.connect() as con:
            self._owner(con, principal)
        lead_id = self._lead_id(enterprise_id)
        payload = dict(enterprise_id=enterprise_id, confirmed=True)

        def work(con, _):
            self._owner(con, principal)
            evidence = self._evidence(enterprise_id)
            row = self._find(con, lead_id)
            decision = self._lead_decision(con,row,evidence) if row else self._decision(con,enterprise_id,evidence)
            if revision != decision['revision']:
                raise ApiError('revision_conflict', 409)
            if not decision['eligible']:
                raise ApiError(decision['blocked_reason'], 403)
            if row is None:
                row = self._insert_lead(con, principal, lead_id, enterprise_id, evidence)
            return self._receipt(key, row)

        return self.management._command(principal,key,revision,ADMIT,None,payload,work,admin=True)

    def _insert_lead(self, con, principal, lead_id, enterprise_id, evidence, *, automatic=False):
        value = dict(
            lead_id=lead_id, enterprise_id=enterprise_id, country_code='SG',
            source_revision=evidence.source_revision, synthetic=self.synthetic)
        if automatic:
            value['rules_admission'] = True
        return self.management._insert(con, LEAD, principal.employee_id, value, lead_id)

    def _batch_decision(self, con, principal):
        self._owner(con, principal)
        if self.admission_cohort is None:
            raise ApiError('formal_admission_batch_unavailable', 503)
        observations = self.admission_cohort()
        if len(observations) > BATCH_ADMISSION_LIMIT:
            raise ApiError('formal_admission_batch_limit', 409)
        revisions, selected, blocked, existing = [], [], Counter(), 0
        for enterprise_id, observed in sorted(observations.items()):
            evidence = self._current_evidence(enterprise_id, lambda: observed)
            decision = self._decision(con, enterprise_id, evidence, automatic=True)
            lead_id = decision['lead_id']
            reason = decision['blocked_reason']
            if self._find(con, lead_id) is not None:
                reason = 'already_admitted'
                existing += 1
            revisions.append((enterprise_id, decision['revision'], reason))
            if reason is None:
                selected.append((lead_id, enterprise_id, evidence))
            elif reason != 'already_admitted':
                blocked[reason] += 1
        return dict(revision=fingerprint(revisions), assessed=len(revisions), existing=existing,
                    eligible=len(selected), blocked=dict(blocked)), selected

    def batch_preview(self, principal):
        with self.management.connect() as con:
            return self._batch_decision(con, principal)[0]

    def admit_batch(self, principal, key, revision, *, confirmed):
        if not confirmed:
            raise ApiError('confirmation_required', 422)
        with self.management.connect() as con:
            self._owner(con, principal)

        def work(con, _):
            report, selected = self._batch_decision(con, principal)
            if report['revision'] != revision:
                raise ApiError('revision_conflict', 409)
            if not selected:
                raise ApiError('formal_admission_batch_empty', 409)
            items = []
            for lead_id, enterprise_id, evidence in selected:
                row = self._insert_lead(con, principal, lead_id, enterprise_id, evidence, automatic=True)
                items.append(dict(id=lead_id, revision=row['value']['source_revision']))
            return dict(report, operation_id=key, action=BATCH_ADMIT, status='committed',
                        admitted=len(items), items=items)

        return self.management._command(principal, key, revision, BATCH_ADMIT, None, dict(confirmed=True), work,
                                        admin=True)

    def batch_operation(self, principal, key):
        with self.management.connect() as con:
            self._owner(con, principal)
            row = con.execute('SELECT result FROM commands WHERE actor=? AND operation_id=?',
                              (principal.employee_id,key)).fetchone()
            receipt = json.loads(row[0]) if row else {}
            if receipt.get('action') != BATCH_ADMIT or receipt.get('operation_id') != key:
                raise ApiError('not_found',404)
            return receipt

    def _find(self, con, lead_id):
        row = con.execute('SELECT * FROM objects WHERE kind=? AND natural_key=?', (LEAD,lead_id)).fetchone()
        if row is None:
            return None
        row = self.management._row(row)
        return row if row['value']['synthetic'] == self.synthetic else None

    @staticmethod
    def _receipt(key, row):
        return dict(id=row['value']['lead_id'], enterprise_id=row['value']['enterprise_id'],
                    operation_id=key, status='committed', revision=row['value']['source_revision'],
                    admitted_at=row['created_at'])

    def operation(self, principal, key):
        self._scope(principal)
        with self.management.connect() as con:
            self._owner(con, principal)
            row = con.execute('SELECT result FROM commands WHERE actor=? AND operation_id=?',
                              (principal.employee_id,key)).fetchone()
            receipt = json.loads(row[0]) if row else {}
            lead = self._find(con, receipt.get('id'))
            if not lead or receipt != self._receipt(key,lead):
                raise ApiError('not_found',404)
            return receipt

    def _followup_rows(self, con, lead_id, *, offset=0, limit=1):
        return [self.management._row(row) for row in con.execute('''SELECT * FROM objects WHERE kind=?
                AND json_extract(value,'$.lead_id')=? ORDER BY rowid DESC LIMIT ? OFFSET ?''',
                (FOLLOWUP,lead_id,limit,offset))]

    @staticmethod
    def _followup_current(row):
        if row is None:
            return dict(stage='new',priority='normal',next_followup_on=None)
        return {key:row['value'][key] for key in ('stage','priority','next_followup_on')}

    def _followup_decision(self, con, lead_id):
        row = self._find(con,lead_id)
        if row is None:
            raise ApiError('not_found',404)
        enterprise_id = row['value']['enterprise_id']
        decision = self._lead_decision(con,row,self._evidence(enterprise_id))
        if not decision['eligible']:
            raise ApiError(decision['blocked_reason'],403)
        rows = self._followup_rows(con,lead_id)
        latest = rows[0] if rows else None
        revision = fingerprint(dict(lead_id=lead_id,destination=decision['revision'],event=latest['id'] if latest else None))
        return latest,revision

    def followups(self, principal, lead_id, *, offset=0, limit=30):
        self._scope(principal)
        with self.management.connect() as con:
            self._owner(con,principal)
            latest,revision = self._followup_decision(con,lead_id)
            rows = self._followup_rows(con,lead_id,offset=offset,limit=limit+1)
            items = [dict(id=row['id'],recorded_at=row['created_at'],**self._followup_current(row),
                          outcome=row['value']['outcome']) for row in rows[:limit]]
        return dict(lead_id=lead_id,revision=revision,items=items,
                    next_offset=offset+limit if len(rows)>limit else None,**self._followup_current(latest))

    def follow_up(self, principal, lead_id, key, revision, command):
        self._scope(principal)
        body = FollowUpCommand.model_validate(command).model_dump(mode='json')
        payload = dict(lead_id=lead_id,**body)
        with self.management.connect() as con:
            self._owner(con,principal)

        def work(con, _):
            self._owner(con,principal)
            _,current_revision = self._followup_decision(con,lead_id)
            if revision!=current_revision:
                raise ApiError('revision_conflict',409)
            con.execute("""CREATE INDEX IF NOT EXISTS formal_followup_by_lead ON objects
                (kind,json_extract(value,'$.lead_id'))""")
            for event in ('UPDATE','DELETE'):
                con.execute(f'''CREATE TRIGGER IF NOT EXISTS formal_followup_no_{event.lower()}
                    BEFORE {event} ON objects WHEN OLD.kind='{FOLLOWUP}'
                    BEGIN SELECT RAISE(ABORT,'formal lead follow-up is immutable'); END''')
            row = self.management._insert(con,FOLLOWUP,principal.employee_id,payload,key)
            return dict(id=row['id'],lead_id=lead_id,operation_id=key,status='committed',recorded_at=row['created_at'])

        return self.management._command(principal,key,revision,FOLLOWUP_ACTION,None,payload,work,admin=True)

    def followup_operation(self, principal, key):
        self._scope(principal)
        with self.management.connect() as con:
            self._owner(con,principal)
            row = con.execute('''SELECT f.id,f.created_at,json_extract(f.value,'$.lead_id') AS lead_id,c.result
                FROM objects f JOIN commands c ON c.actor=f.owner AND c.operation_id=f.natural_key
                JOIN audit a ON a.actor=f.owner AND a.target=f.id AND a.action=? AND a.result='success'
                WHERE f.kind=? AND f.owner=? AND f.natural_key=?''',
                (FOLLOWUP_ACTION,FOLLOWUP,principal.employee_id,key)).fetchone()
            if row is not None:
                receipt = dict(id=row['id'],lead_id=row['lead_id'],operation_id=key,status='committed',recorded_at=row['created_at'])
                if json.loads(row['result'])==receipt:
                    return receipt
        raise ApiError('not_found',404)

    def projection(self, lead_id, principal, *, require_crm=True, purpose='crm'):
        """Source port consumed by CRM. None means the ID belongs to a legacy lead."""
        self._scope(principal)
        with self.management.connect() as con:
            row = self._find(con, lead_id)
            if row is None:
                return None
            enterprise_id = row['value']['enterprise_id']
            evidence = self._evidence(enterprise_id)
            decision = self._lead_decision(con,row,evidence)
            selected = self._grants(con, evidence.dataset_ids, 'crm') if evidence else []
            reason = decision['blocked_reason'] or ('crm_destination_rights_required' if not selected else None)
            if purpose != 'crm':
                reason = EXPORT_BLOCKED_REASON
            if reason:
                return dict(eligible=False,country_code='SG',prefills={},blocked_reason=reason)
            return dict(eligible=True,country_code='SG',enterprise_id=enterprise_id,
                        prefills=dict(name=evidence.name,registration_id=evidence.uen),
                        provenance=dict(lead_id=lead_id,enterprise_id=enterprise_id,destination_reviews=selected))

    def _view(self, con, principal, row, evidence, *, decision=None, followup=None):
        lead_id = row['value']['lead_id']
        enterprise_id = row['value']['enterprise_id']
        if decision is None:
            decision = self._lead_decision(con,row,evidence)
        eligible = decision['eligible']
        crm = eligible and bool(self._grants(con,evidence.dataset_ids,'crm'))
        linked = self.crm_status(principal, lead_id) if self.crm_status and crm else None
        if eligible and followup is None:
            events = self._followup_rows(con,lead_id)
            followup = self._followup_current(events[0] if events else None)
        return dict(id=lead_id, enterprise_id=enterprise_id, country_code='SG',
                    admitted_at=row['created_at'], revision=decision['revision'],
                    name=evidence.name if eligible else None,
                    state='converted' if linked else 'prospect' if eligible else 'needs_recheck',
                    blocked_reason=decision['blocked_reason'], crm_eligible=crm, customer_id=linked,
                    follow_up_stage=followup['stage'] if eligible else None,
                    follow_up_priority=followup['priority'] if eligible else None)

    def get(self, principal, lead_id):
        self._scope(principal)
        with self.management.connect() as con:
            row = self._find(con,lead_id)
            if not row:
                raise ApiError('not_found',404)
            return self._view(con,principal,row,self._evidence(row['value']['enterprise_id']))

    def workbench_counts(self, principal):
        """Count current business states within a bounded evidence recheck."""
        self._scope(principal)
        batch_size = 50
        with self.management.connect() as con:
            rows = con.execute('''SELECT * FROM objects WHERE kind=? AND json_extract(value,'$.synthetic')=?
                                  ORDER BY rowid DESC LIMIT ?''', (LEAD, int(self.synthetic), batch_size+1)).fetchall()
            if len(rows) > batch_size:
                return dict(formal_leads=None,converted_leads=None,formal_counts_partial=True)
            rows = [self.management._row(row) for row in rows]
            evidence = self._evidence_for_rows(rows)
            states = [self._view(con,principal,row,evidence[row['value']['enterprise_id']])['state'] for row in rows]
        return dict(formal_leads=sum(state in {'prospect','converted'} for state in states),
                    converted_leads=states.count('converted') if self.crm_status else None,
                    formal_counts_partial=False)

    def list(self, principal, *, text='', stage=None, priority=None, sort='newest', offset=0, limit=50):
        self._scope(principal)
        scope = " FROM objects WHERE kind=? AND json_extract(value,'$.synthetic')=?"
        args = (LEAD, int(self.synthetic))
        with self.management.connect() as con:
            if not text and stage is None and priority is None and sort=='newest':
                total, = con.execute('SELECT count(*)' + scope, args).fetchone()
                rows = [self.management._row(row) for row in con.execute(
                    'SELECT *' + scope + ' ORDER BY rowid DESC LIMIT ? OFFSET ?', (*args, limit, offset))]
                evidence = self._evidence_for_rows(rows)
                items = [self._view(con,principal,row,evidence[row['value']['enterprise_id']]) for row in rows]
                return dict(items=items,total=total,next_offset=offset+limit if offset+limit<total else None,partial=False)

            rows = con.execute('SELECT *' + scope + ' ORDER BY rowid DESC LIMIT ?',
                               (*args, SEARCH_SCAN_LIMIT+1)).fetchall()
            partial = len(rows) > SEARCH_SCAN_LIMIT
            rows = [self.management._row(row) for row in rows[:SEARCH_SCAN_LIMIT]]
            evidence = self._evidence_for_rows(rows)
            needle = text.casefold()
            matches = []
            for row in rows:
                identity = row['value']['enterprise_id']
                source = evidence[identity]
                if text and (not source or needle not in source.name.casefold()):
                    continue
                decision = self._lead_decision(con,row,source)
                if not decision['eligible']:
                    if not (text or stage or priority):
                        matches.append((row,source,decision,None))
                    continue
                events = self._followup_rows(con,row['value']['lead_id'])
                followup = self._followup_current(events[0] if events else None)
                if (stage is None or followup['stage']==stage) and (priority is None or followup['priority']==priority):
                    matches.append((row,source,decision,followup))
            if sort=='priority':
                matches.sort(key=lambda item:PRIORITY_RANK[item[3]['priority']] if item[3] else -1,reverse=True)
            end = offset + limit
            items = [self._view(con,principal,row,source,decision=decision,followup=followup)
                     for row,source,decision,followup in matches[offset:end]]
        return dict(items=items,total=None if partial else len(matches),next_offset=end if end<len(matches) else None,
                    partial=partial)
