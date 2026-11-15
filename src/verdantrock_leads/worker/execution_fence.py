"""Standing Worker dispatch. The only admitted transport is a no-network fixture."""
from contextlib import nullcontext
from dataclasses import asdict, dataclass
from datetime import datetime
import hashlib
import hmac
import json
import secrets
import sqlite3

from ..api.auth import ApiError, Principal
from ..lead_collection.contracts import fingerprint, stable_id
from ..management.owner_runtime import OwnerRuntime
from ..management.standing import StandingManagement
from ..management.standing_contracts import GrantTerms
from ..multi_source.types import ProviderError
from .contracts import TaskSpec, WorkerError
from .schedule import next_occurrence
from .usage_policy import SyntheticGrant, identifier, parse

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS worker_execution_plans (
        plan_id TEXT PRIMARY KEY REFERENCES worker_plans(id), binding_json TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS worker_execution_refs (
        run_id TEXT PRIMARY KEY REFERENCES worker_runs(id), usage_id INTEGER UNIQUE NOT NULL
        REFERENCES usage_request_context(usage_id), operation_id TEXT UNIQUE NOT NULL,
        scope_sha256 TEXT NOT NULL, reference_json TEXT NOT NULL, intent_sha256 TEXT)""",
    'CREATE INDEX IF NOT EXISTS worker_execution_scope ON worker_execution_refs(scope_sha256)',
    """CREATE TABLE IF NOT EXISTS worker_execution_price_holds (
        provider TEXT NOT NULL, sku TEXT NOT NULL, version TEXT NOT NULL,
        PRIMARY KEY(provider,sku,version))""",
)


@dataclass(frozen=True)
class FixtureRoute:
    product: str
    dataset: str
    account: str
    operation: str
    sku: str

    def __post_init__(self):
        for value in asdict(self).values():
            identifier(value)


@dataclass
class Ticket:
    usage_id: int
    operation_id: str
    secret: str
    consumed: bool = False


@dataclass(frozen=True)
class FixtureHandle:
    usage_id: int
    operation_id: str
    outcome: str
    proof: str
    response_proof: str


class SyntheticTransport:
    """An in-memory handoff and response. No endpoint, client, subprocess or socket."""
    def __init__(self):
        self.count=0
        self.outcome='success'
        self._key=secrets.token_bytes(32)

    def _proof(self,usage_id,operation_id,state,outcome=None):
        digest=fingerprint(dict(usage_id=usage_id,operation_id=operation_id,state=state,outcome=outcome))
        return hmac.new(self._key,digest.encode(),hashlib.sha256).hexdigest()

    def handoff(self,ticket):
        if self.outcome not in {'success','provider_failure','timeout'}:
            raise WorkerError('invalid_input')
        self.count+=1
        return FixtureHandle(ticket.usage_id,ticket.operation_id,self.outcome,
                             self._proof(ticket.usage_id,ticket.operation_id,'HANDED_OFF'),
                             self._proof(ticket.usage_id,ticket.operation_id,'response',self.outcome))

    def verify(self,usage_id,operation_id,state,evidence):
        return state in {'HANDED_OFF','CONFIRMED'} and hmac.compare_digest(evidence['sha256'],
            self._proof(usage_id,operation_id,state,evidence['outcome']))


def _worker_error(error):
    return WorkerError({
        'standing_invalid_transition':'authorization_revoked','owner_policy_inactive':'authorization_revoked',
        'owner_decision_inactive':'authorization_revoked','standing_grant_inactive':'authorization_expired',
        'standing_evidence_inactive':'source_rights','standing_evidence_mismatch':'source_rights',
        'standing_external_review_required':'source_rights','standing_owner_scope':'authorization_scope',
        'standing_publication_changed':'configuration_changed','standing_source_policy_changed':'source_rights',
        'standing_manifest_changed':'source_rights','revision_conflict':'configuration_changed',
        'budget_scope_denied':'authorization_scope','request_already_recorded':'unsafe_resume',
        'unresolved_request':'unsafe_resume','budget_policy_missing':'request_budget',
    }.get(error.code,error.code))


class ExecutionFence:
    def __init__(self, service, runtime, route, transport):
        if (type(route) is not FixtureRoute or type(transport) is not SyntheticTransport
                or type(runtime) is not OwnerRuntime or type(runtime.standing) is not StandingManagement
                or service.collection_only or service.provider_registry is not None
                or service.path==runtime.service.path or service.execution_fence is not None):
            raise WorkerError('real_network_disabled')
        self.service,self.runtime,self.route,self.transport=service,runtime,route,transport
        self.ledger=service.store.governed_usage(clock=service.clock,evidence_verifier=transport.verify)
        with service.store.queue_write('configure') as con, runtime.service.connect(True) as management:
            for sql in SCHEMA:
                con.execute(sql)
            from .queue_guard import install
            with service.store.queue_scope(con,'install'):install(con)
            path=str(runtime.service.path)
            old=con.execute("SELECT value FROM worker_meta WHERE key='standing_management_v1'").fetchone()
            if old is None:
                con.execute("INSERT INTO worker_meta VALUES('standing_management_v1',?)",(path,))
            elif old[0]!=path:
                raise WorkerError('authority_path_mismatch')
            owner_binding=dict(authority_id=service.authority_id,company=self.ledger.company)
            prior=management.execute("""SELECT * FROM objects
                WHERE kind='standing_worker_budget_authority' AND natural_key='synthetic-v1'""").fetchone()
            if prior is None:
                runtime.service._insert(management,'standing_worker_budget_authority','worker-host',
                                        owner_binding,'synthetic-v1')
            elif runtime.service._row(prior)['value']!=owner_binding:
                raise WorkerError('authority_path_mismatch')
        service.execution_fence=self

    def set_automatic(self,enabled):
        if type(enabled) is not bool:
            raise WorkerError('invalid_input')
        with self.service.store.queue_write('dispatch') as con:
            previous=self.service.automatic_gate(con)
            if previous['automatic_enabled']==enabled:
                return
            revision=int(previous['revision'])+1
            if enabled:
                from .service import stamp
                now=self.service.clock()
                expired=con.execute("""SELECT p.id,p.spec_json FROM worker_plans p
                    JOIN worker_execution_plans b ON b.plan_id=p.id
                    WHERE p.enabled=1 AND p.next_run_at<=?""",(stamp(now),)).fetchall()
                for plan in expired:
                    schedule=TaskSpec.model_validate_json(plan['spec_json']).schedule
                    con.execute('UPDATE worker_plans SET next_run_at=? WHERE id=?',
                                (stamp(next_occurrence(schedule,now)),plan['id']))
            con.execute("""INSERT INTO worker_meta VALUES('collection_automatic_gate',?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                (json.dumps(dict(automatic_enabled=enabled,revision=str(revision))),))
            self.service._event(con,None,'enabled' if enabled else 'paused')

    def hold_price(self,version):
        with self.service.store.queue_write('configure') as con:
            con.execute('INSERT OR IGNORE INTO worker_execution_price_holds VALUES(?,?,?)',
                        ('fixture',self.route.sku,identifier(version)))

    def create_plan(self,spec,*,grant_id,employee_id,publication_id):
        spec=TaskSpec.model_validate(spec.model_dump(mode='json'))
        if (spec.handler!='offline_fixture' or spec.provider!='fixture' or spec.schedule.missed_policy!='skip'
                or spec.source_database is not None or spec.osm_database is not None):
            raise WorkerError('real_network_disabled')
        with self.service.store.queue_write('configure') as con, self.runtime.service.connect(True) as management:
            plan_id=self.service._insert_plan(con,spec,True)
            try:
                grant=self.runtime.service.get(grant_id,con=management)
                publication=self.runtime.service.get(publication_id,con=management)
                snapshot=self.runtime.standing._snapshot(management,grant)
            except ApiError as exc:
                raise _worker_error(exc) from None
            data=dict(grant_id=grant_id,employee_id=employee_id,publication_id=publication_id,
                publication_revision=publication['revision'],publication_sha256=fingerprint(publication['value']),
                decision_id=snapshot.get('owner_decision_id'),scope_hash=snapshot['scope_hash'],route=asdict(self.route))
            con.execute('INSERT INTO worker_execution_plans VALUES(?,?)',(plan_id,json.dumps(data)))
            row=con.execute('SELECT * FROM worker_plans WHERE id=?',(plan_id,)).fetchone()
            self.authorize_plan(con,row,management_con=management)
        return self.service.plan(plan_id)

    def authorize_plan(self,con,plan,*,management_con=None):
        if not plan['enabled']:
            raise WorkerError('plan_paused')
        bound=con.execute('SELECT binding_json FROM worker_execution_plans WHERE plan_id=?',(plan['id'],)).fetchone()
        if bound is None:
            raise WorkerError('real_network_disabled')
        data=json.loads(bound[0])
        spec=TaskSpec.model_validate_json(plan['spec_json'])
        self.service._emergency_gate(con,spec.provider)
        if spec.handler!='offline_fixture' or spec.provider!='fixture' or data['route']!=asdict(self.route):
            raise WorkerError('authorization_scope')
        try:
            with self.runtime.service.connect(True) if management_con is None else nullcontext(management_con) as management:
                return self._authorize(con,management,data,spec)
        except (ApiError,ProviderError) as exc:
            raise _worker_error(exc) from None
        except sqlite3.Error:
            raise WorkerError('database_unavailable') from None

    def _authorize(self,con,management,data,spec):
        store=self.runtime.service
        standing=self.runtime.standing
        grant=store.get(data['grant_id'],con=management)
        if grant['kind']!='standing_grant':
            raise WorkerError('authorization_missing')
        snapshot=standing._snapshot(management,grant)
        state=standing._status(snapshot,self.service.clock())
        if state!='Active':
            raise WorkerError({'Paused':'authorization_paused','Expired':'authorization_expired'}.get(state,'authorization_revoked'))
        if (snapshot['owner_decision_id']!=data['decision_id'] or snapshot['scope_hash']!=data['scope_hash']
                or snapshot['source']!=['fixture',self.route.product,self.route.dataset]):
            raise WorkerError('authorization_scope')
        employee=store.get(data['employee_id'],con=management)
        if employee['kind']!='employee' or not employee['value']['enabled'] or employee['value']['role'] not in {'admin','researcher'}:
            raise WorkerError('authorization_scope')
        terms=parse(GrantTerms,snapshot['terms'])
        scope=spec.scope
        if (scope.country_code!='SG' or scope.country_code not in employee['value']['countries']
                or scope.region not in terms.regions.get(scope.country_code, [])
                or scope.purposes!=[terms.purpose] or self.route.operation not in terms.operations
                or (employee['id'] not in {str(i) for i in terms.subjects.employees}
                    and employee['value']['role'] not in terms.subjects.roles)):
            raise WorkerError('authorization_scope')
        owner=store.get(grant['owner'],con=management)
        actor=Principal(employee_id=owner['id'],role=owner['value']['role'],countries=owner['value']['countries'])
        # This reuses D22 identity, policy, decision, D26.2 evidence and publication checks.
        standing._activation_check(management,actor,snapshot,terms)
        evidence=standing._snapshot(management,standing._head(management,actor,'evidence',terms.evidence.id))
        publication=store.get(data['publication_id'],con=management)
        compiled=publication['value'].get('snapshot') or {}
        publication_scope=(compiled.get('worker_spec') or {}).get('scope') or {}
        if (publication['revision']!=data['publication_revision'] or fingerprint(publication['value'])!=data['publication_sha256']
                or not any((str(p.id),p.revision)==(publication['id'],publication['revision']) for p in terms.publications)
                or (publication_scope.get('country_code'),publication_scope.get('region'))!=(scope.country_code,scope.region)
                or ('industries' in publication_scope and publication_scope['industries']!=scope.industries)):
            raise WorkerError('configuration_changed')
        for reference in compiled.get('configurations', []):
            if store.get(reference['id'],con=management)['revision']!=reference['revision']:
                raise WorkerError('configuration_changed')
        manifest=standing.manifests[tuple(snapshot['source'])]
        source=con.execute("SELECT approved,license_version FROM worker_sources WHERE provider='fixture'").fetchone()
        if source is None or not source['approved'] or source['license_version']!=manifest.source_policy_sha256:
            raise WorkerError('source_rights')
        budget=SyntheticGrant.from_standing(snapshot,evidence)
        if con.execute("""SELECT 1 FROM worker_execution_price_holds
            WHERE provider='fixture' AND sku=? AND version=?""",(self.route.sku,budget.price_version)).fetchone():
            raise WorkerError('price_unapproved')
        return data,spec,snapshot,employee,budget

    def authorize_run(self,con,run,*,management_con=None):
        plan=con.execute('SELECT * FROM worker_plans WHERE id=?',(run['plan_id'],)).fetchone()
        if plan is None or plan['scope_hash']!=run['scope_hash'] or plan['spec_json']!=run['spec_json']:
            raise WorkerError('scope_changed')
        return self.authorize_plan(con,plan,management_con=management_con)

    def _binding(self,authorized,plan_id,run_id,automatic):
        data,spec,_,employee,grant=authorized
        return dict(company=self.ledger.company,provider='fixture',product=self.route.product,
            dataset=self.route.dataset,account=self.route.account,country=spec.scope.country_code,
            region=spec.scope.region,employee=employee['id'],role=employee['value']['role'],
            task=plan_id,run=run_id,trigger='automatic' if automatic else 'manual',
            plan=plan_id if automatic else None,publication_id=data['publication_id'],
            publication_revision=data['publication_revision'],grant=grant.model_dump(mode='json'))

    def bucket_keys(self,con,plan):
        from .usage_policy import BudgetBinding
        authorized=self.authorize_plan(con,plan)
        return sorted({pair for automatic in (False,True)
            for pair in self.ledger._buckets(con,parse(BudgetBinding,self._binding(authorized,plan['id'],'template',automatic)))
            if pair[0]!='run'})

    def _context(self,con,management,context):
        if context.service is not self.service or context.stop.is_set():
            raise WorkerError('interrupted')
        run=self.service._leased_run(con,context.execution_id,context.token)
        if run['cancel_requested'] or run['pause_requested']:
            raise WorkerError('cancelled' if run['cancel_requested'] else 'run_paused')
        authorized=self.authorize_run(con,run,management_con=management)
        _,spec,snapshot,_,_=authorized
        binding=self._binding(authorized,run['plan_id'],run['id'],run['trigger_kind']=='schedule')
        terms=snapshot['terms']
        profile={key:sorted(set(value)) if isinstance(value,list) else value
                 for key,value in terms['provider_scope'].items()}
        semantic=fingerprint(dict(provider='fixture',product=self.route.product,dataset=self.route.dataset,
            operation=self.route.operation,country=spec.scope.country_code,region=spec.scope.region,
            provider_scope=profile,purpose=terms['purpose'],fields=sorted(set(terms['fields']))))
        day=datetime.fromisoformat(run['created_at']).date().isoformat()
        reference=dict(authority_id=self.service.authority_id,run_id=run['id'],task_id=run['plan_id'],
            employee_id=binding['employee'],provider_id='fixture',dataset_id=self.route.dataset,
            country_scope=binding['country'],region_scope=binding['region'],grant_id=snapshot['id'],
            grant_revision=snapshot['revision'],owner_decision_id=snapshot['owner_decision_id'],
            policy_revision=snapshot['owner_policy_revision'],publication_id=binding['publication_id'],
            publication_revision=binding['publication_revision'],
            operation_id=stable_id('d264_request',self.service.authority_id,run['id']),
            normalized_request_hash=fingerprint(dict(scope_sha256=semantic,utc_day=day)))
        return binding,reference,semantic

    def _ledger_args(self,reference):
        return dict(operation_id=reference['operation_id'],operation=self.route.operation,sku=self.route.sku,
                    request_sha256=reference['normalized_request_hash'])

    @staticmethod
    def _prior(con,run_id):
        return con.execute('SELECT * FROM worker_execution_refs WHERE run_id=?',(run_id,)).fetchone()

    def _reserve_locked(self,con,binding,reference,semantic):
        prior=self._prior(con,reference['run_id'])
        if prior is not None:
            if json.loads(prior['reference_json'])!=dict(reference,usage_id=prior['usage_id']):
                raise WorkerError('configuration_changed')
            return self.ledger._request(con,prior['usage_id'])
        if con.execute("""SELECT 1 FROM worker_execution_refs f JOIN usage_request_context u ON u.usage_id=f.usage_id
            WHERE f.scope_sha256=? AND u.state IN ('RESERVED','SEND_INTENT','HANDED_OFF','UNKNOWN') LIMIT 1""",(semantic,)).fetchone():
            raise WorkerError('unsafe_resume')
        spec=TaskSpec.model_validate_json(con.execute('SELECT spec_json FROM worker_runs WHERE id=?',
                                                    (reference['run_id'],)).fetchone()[0])
        limits=json.dumps(dict(requests_total=spec.limits.max_requests,
            cost_total_microusd=int(spec.limits.max_cost_usd*1_000_000),concurrency=1))
        con.execute("INSERT OR IGNORE INTO usage_budget_limits VALUES('run',?,?)",(reference['run_id'],limits))
        reserved=self.ledger.reserve(binding,connection=con,**self._ledger_args(reference))
        usage_id=reserved['usage_id']
        con.execute('INSERT INTO worker_execution_refs VALUES(?,?,?,?,?,NULL)',(reference['run_id'],usage_id,
            reference['operation_id'],semantic,json.dumps(dict(reference,usage_id=usage_id))))
        return reserved

    def prepare(self,context):
        try:
            with self.service.store.queue_write('request') as con, self.runtime.service.connect(True) as management:
                binding,reference,semantic=self._context(con,management,context)
                row=self._reserve_locked(con,binding,reference,semantic)
            # A crash here leaves RESERVED only; the original run can recover this slot.
            if row['state']!='RESERVED':
                raise WorkerError('unsafe_resume')
            if self.service.clock().timestamp()<row['scheduled_at']:
                raise WorkerError('rate_limit_busy')
            with self.service.store.queue_write('request') as con, self.runtime.service.connect(True) as management:
                current,check,_=self._context(con,management,context)
                if check!=reference or current!=binding:
                    raise WorkerError('configuration_changed')
                slot=self.ledger.revalidate_reservation(con,row['usage_id'],binding,**self._ledger_args(reference))
                if slot['state']!='RESERVED':
                    raise WorkerError('unsafe_resume')
                secret=secrets.token_hex(32)
                self.ledger.transition(row['usage_id'],'SEND_INTENT',operation_id=row['operation_id'],
                    evidence_sha256=fingerprint(dict(run_id=context.execution_id,usage_id=row['usage_id'])),
                    evidence_source='synthetic_transport',connection=con)
                con.execute('UPDATE worker_execution_refs SET intent_sha256=? WHERE run_id=?',
                            (hashlib.sha256(secret.encode()).hexdigest(),context.execution_id))
                con.execute('UPDATE worker_runs SET external_pending=1 WHERE id=?',(context.execution_id,))
                return Ticket(row['usage_id'],row['operation_id'],secret)
        except ProviderError as exc:
            raise _worker_error(exc) from None

    def handoff(self,context,ticket):
        attempted=False
        try:
            # Fixed order, Worker writer -> M3 writer. Only the in-memory handoff is inside.
            with self.service.store.queue_write('request') as con, self.runtime.service.connect(True) as management:
                binding,reference,_=self._context(con,management,context)
                prior=self._prior(con,context.execution_id)
                if (ticket.consumed or prior is None or prior['usage_id']!=ticket.usage_id or prior['operation_id']!=ticket.operation_id
                        or json.loads(prior['reference_json'])!=dict(reference,usage_id=ticket.usage_id)
                        or prior['intent_sha256']!=hashlib.sha256(ticket.secret.encode()).hexdigest()):
                    raise WorkerError('unsafe_resume')
                slot=self.ledger.revalidate_reservation(con,ticket.usage_id,binding,**self._ledger_args(reference))
                if slot['state']!='SEND_INTENT':
                    raise WorkerError('unsafe_resume')
                ticket.consumed=True
                attempted=True
                handle=self.transport.handoff(ticket)
                self.ledger.transition(ticket.usage_id,'HANDED_OFF',operation_id=ticket.operation_id,
                    evidence_sha256=handle.proof,evidence_source='synthetic_transport',connection=con)
                con.execute('UPDATE worker_execution_refs SET intent_sha256=NULL WHERE run_id=?',(context.execution_id,))
                return handle
        except BaseException as exc:
            if attempted:
                with self.service.store.queue_write('request') as con:
                    prior=self._prior(con,context.execution_id)
                    self._unknown(con,prior)
            if isinstance(exc,ProviderError):
                raise _worker_error(exc) from None
            raise

    def complete(self,run_id,handle):
        with self.service.store.queue_write('request') as con:
            original=self._prior(con,run_id)
            if (original is None or type(handle) is not FixtureHandle
                    or (original['usage_id'],original['operation_id'])!=(handle.usage_id,handle.operation_id)
                    or not hmac.compare_digest(handle.response_proof,self.transport._proof(
                        handle.usage_id,handle.operation_id,'response',handle.outcome))):
                raise WorkerError('unsafe_resume')
            if handle.outcome=='timeout':
                self._unknown(con,original)
                raise_result=True
            else:
                try:
                    self.ledger.transition(handle.usage_id,'CONFIRMED',operation_id=handle.operation_id,
                        evidence_sha256=self.transport._proof(handle.usage_id,handle.operation_id,'CONFIRMED',handle.outcome),
                        evidence_source='synthetic_transport',outcome=handle.outcome,connection=con)
                except ProviderError as exc:
                    raise _worker_error(exc) from None
                con.execute('UPDATE worker_runs SET external_pending=0 WHERE id=?',(run_id,))
                raise_result=False
        if raise_result:
            raise WorkerError('unsafe_resume')
        return handle.outcome

    def _unknown(self,con,prior):
        row=self.ledger._request(con,prior['usage_id'])
        if row['state'] in {'SEND_INTENT','HANDED_OFF'}:
            self.ledger.transition(prior['usage_id'],'UNKNOWN',operation_id=prior['operation_id'],
                evidence_sha256=fingerprint(dict(operation_id=prior['operation_id'],outcome='unverified')),
                evidence_source='synthetic_reconciler',connection=con)
            con.execute('UPDATE worker_execution_refs SET intent_sha256=NULL WHERE run_id=?',(prior['run_id'],))

    def recover(self,con,run):
        prior=self._prior(con,run['id'])
        if prior is None:
            return None
        row=self.ledger._request(con,prior['usage_id'])
        if row['state'] in {'SEND_INTENT','HANDED_OFF','UNKNOWN'}:
            self._unknown(con,prior)
            return 'needs_reconciliation','unsafe_resume'
        if row['state'] in {'CONFIRMED','SETTLED'}:
            return ('completed','completed') if row['outcome']=='success' else ('failed','provider_error')
        if row['state']=='RELEASED':
            return 'blocked','unsafe_resume'
        return None

    def receipt(self,run_id):
        with self.service.store.connect() as con:
            row=self._prior(con,run_id)
            if row is None:
                raise WorkerError('not_found')
            reference=json.loads(row['reference_json'])
        return dict(reference=reference,**self.ledger.summary('usage',str(reference['usage_id'])))

    def execute(self,context):
        try:
            handle=self.handoff(context,self.prepare(context))
        except WorkerError:
            with self.service.store.queue_write('request') as con:
                prior=self._prior(con,context.execution_id)
                if prior is not None:
                    self._unknown(con,prior)
            raise
        return self.complete(context.execution_id,handle)
