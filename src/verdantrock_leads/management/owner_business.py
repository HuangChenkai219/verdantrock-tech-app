"""Fixed received CSV governance, reusing M3 publication and original Worker.

Nothing in this collaborator enrolls an Owner or makes a decision. All actual
effects require the runtime's separate, current, human-made action receipts.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import sqlite3

from ..api.auth import ApiError
from ..lead_collection.acra_csv import _pending, _pending_records, processing_sha, DATASET_ID
from ..lead_collection.contracts import fingerprint
from ..lead_collection.owner_csv import OwnerCsvReception, PROTOCOL

FIXED_PENDING = '7a19d2d5-013a-4d61-9885-bc42ddd7bda4'
LEGACY_SUBJECT = '0f0cde22daf472be7ff2fbdc3ef36700caae8b6544d40b92dc9a38b0336ced49'


class OwnerBusiness:
    protocol = PROTOCOL

    def __init__(self, management, *, config_dir, pending_id=FIXED_PENDING):
        self.management = management
        self.root = management.path.parent
        self.config_dir = Path(config_dir)
        self.pending_id = pending_id
        self.runtime = None

    def _original(self, con=None):
        row, value = _pending(self.management, self.pending_id, con)
        if not value['synthetic'] and self.pending_id != FIXED_PENDING:
            raise ApiError('owner_source_outside_scope', 403)
        records, grant, config = _pending_records(value, self.config_dir)
        if not records: raise ApiError('csv_no_candidates', 422)
        return row, value, records, grant, config

    def _subject(self, payload, con=None):
        row = self.management.get(payload['subject_id'], con=con)
        if row['kind'] != 'owner_csv_subject' or row['revision'] != payload.get('subject_revision', '0'):
            raise ApiError('revision_conflict', 409)
        v = row['value']
        if v['subject_sha256'] != fingerprint(v['subject']) or payload.get('subject_sha256') != v['subject_sha256']:
            raise ApiError('owner_subject_changed', 409)
        original, value, _, grant, config = self._original(con)
        s = v['subject']
        if (s['pending_id'] != original['id'] or s['pending_revision'] != original['revision']
                or s['pending_sha256'] != original['value']['sha256'] or s['processing_sha256'] != processing_sha()
                or s['file_sha256'] != value['file_sha256'] or s['projection_sha256'] != value['projection_sha256']
                or s['rights_sha256']!=fingerprint(grant.model_dump(mode='json'))
                or s['config_sha256']!=fingerprint(config.model_dump(mode='json'))):
            raise ApiError('owner_subject_changed', 409)
        return row

    def _latest_decision(self, action, sha):
        for row in sorted(self.management.list('owner_decision', limit=100)['items'],key=lambda r:r['created_at'],reverse=True):
            if row['value'].get('action') == action and row['value'].get('subject_sha256') == sha:
                try:
                    with self.management.connect() as con:
                        self.runtime.validate_decision(con, row['id'], action, sha)
                except ApiError: continue
                return row
        return None

    def _valid_seals(self, subject_id):
        seals=[]
        for row in self.management.list('acra_observation_seal',limit=100)['items']:
            if row['value']['payload'].get('owner_subject_id')!=subject_id:continue
            try:
                source=OwnerCsvReception(self.management,row['id'],config_dir=self.config_dir,runtime=self.runtime)
                with self.management.connect() as con:source._validate(con)
            except (ApiError,ValueError):continue
            seals.append(row)
        return sorted(seals,key=lambda r:r['created_at'])

    def inspect(self, actor):
        with self.management.connect() as con:
            self.management._actor(con, actor, admin=True)
            row, v, records, grant, _ = self._original(con)
        subjects = [r for r in self.management.list('owner_csv_subject', limit=100)['items']
                    if r['value']['subject']['pending_id'] == row['id']]
        subject = subjects[-1] if subjects else None
        if subject:
            try:
                with self.management.connect() as con:
                    current_policy=self.runtime.require_policy(actor,con=con)
                    self._subject(dict(subject_id=subject['id'],subject_sha256=subject['value']['subject_sha256'],subject_revision=subject['revision']),con)
                    if subject['value']['subject']['policy_revision']!=current_policy['revision']:subject=None
            except (ApiError,ValueError):subject=None
        materials = dict(pending_id=row['id'], revision=row['revision'], synthetic=v['synthetic'],
            file_sha256=v['file_sha256'], projection_sha256=v['projection_sha256'],
            legacy_subject_sha256=LEGACY_SUBJECT if not v['synthetic'] else None,
            current_processing_sha256=processing_sha(), statistics=v['statistics'], metadata=v['metadata'],
            candidates=[dict(uen=r.registration_number, name=r.raw_company_name,
                ssic='23951', entity_type='Local Company', status=v['rows'][i].get('entity_status_description'),
                historical_known=r.registration_number in {'197302032R','200821841W'} if not v['synthetic'] else None)
                for i, r in enumerate(records)], rights=grant.model_dump(mode='json'),
            evidence=dict(integrity='native_received_sha256', authenticity='manual_owner_review_required',
                official_signature_verified=False, official_http_wire_verified=False,
                allowed_business_fields=list(grant.fields), purpose='registry_identity',
                retention_until=v['retention_until'], sales_authorized=False, production_authorized=False), subject=subject)
        actions = dict(migrate={'pending_id': row['id'], 'pending_revision': row['revision']})
        if subject:
            base = dict(subject_id=subject['id'], subject_sha256=subject['value']['subject_sha256'], subject_revision=subject['revision'])
            review=self._latest_decision('source_review',base['subject_sha256'])
            if review is None:actions['source_review']=dict(base)
            if review and self._latest_decision('seal',base['subject_sha256']) is None:actions['seal']=dict(base)
            for action, execute in (('seal','execute_seal'),('worker_execution','execute_worker')):
                decision = self._latest_decision(action, base['subject_sha256'])
                if decision: actions[execute] = dict(base, decision_id=decision['id'])
        historical_seals = [r for r in self.management.list('acra_observation_seal',limit=100)['items']
                 if r['value']['payload'].get('protocol') == PROTOCOL and r['value']['payload']['source_request_id'] == row['id']]
        seals=self._valid_seals(subject['id']) if subject else []
        if seals:
            actions.pop('execute_seal',None)
            if subject and self._latest_decision('worker_execution',base['subject_sha256']) is None:
                actions['worker_execution']=dict(base,configuration_refs=self._configuration_refs())
        if subject:actions.pop('migrate',None)
        materials.update(seal=seals[-1] if seals else None,seal_history=[dict(id=r['id'],sha256=r['value']['sha256']) for r in historical_seals],action_payloads=actions)
        return materials

    def migrate(self, actor, payload, policy):
        if payload.get('pending_id') != self.pending_id: raise ApiError('owner_source_outside_scope',403)
        def work(con, _):
            self.runtime.validate_policy(con, policy['id'], actor)
            row, value, _, grant, config = self._original(con)
            if str(payload.get('pending_revision')) != row['revision']: raise ApiError('revision_conflict',409)
            subject = dict(version='single_owner_csv_subject.v1', pending_id=row['id'],pending_revision=row['revision'],
                pending_sha256=row['value']['sha256'], legacy_subject_sha256=LEGACY_SUBJECT if not value['synthetic'] else None,
                file_sha256=value['file_sha256'], projection_sha256=value['projection_sha256'],
                source_version=value['source_version'], policy_id=policy['id'],policy_revision=policy['revision'],
                owner_employee_id=actor.employee_id,processing_sha256=processing_sha(),
                rights_sha256=fingerprint(grant.model_dump(mode='json')),config_sha256=fingerprint(config.model_dump(mode='json')),
                synthetic=value['synthetic'],target='same_isolated_leads.sqlite3',
                protocol=PROTOCOL,network_requests=0,sales_authorized=False,production_authorized=False)
            sha = fingerprint(subject)
            old=con.execute("SELECT * FROM objects WHERE kind='owner_csv_subject' AND natural_key=?",(sha,)).fetchone()
            if old: return self.management._row(old)
            return self.management._insert(con,'owner_csv_subject',actor.employee_id,dict(subject=subject,subject_sha256=sha),sha)
        return self.management._command(actor,payload['operation_id'],None,'owner_subject_migrate',None,payload,work,admin=True)

    def decide(self, actor, action, payload, policy):
        with self.management.connect() as con:
            self.runtime.validate_policy(con,policy['id'],actor)
            subject=self._subject(payload,con);sha=subject['value']['subject_sha256']
            if subject['value']['subject']['policy_id'] != policy['id']: raise ApiError('owner_policy_changed',409)
            if action=='source_review':
                if (payload.get('lawful_use_confirmed') is not True or payload.get('manual_source_review') is not True
                        or payload.get('external_requirement')!='no_external_dual_identified'):
                    raise ApiError('owner_source_declaration_required',403)
                # No client-supplied boolean can override an explicit external requirement.
                _, original, _, grant, _ = self._original(con)
                if original.get('external_dual_required') or getattr(grant,'external_dual_required',False):
                    raise ApiError('external_dual_review_required',403)
            elif action=='seal':
                decision=self._latest_decision('source_review',sha)
                if decision is None: raise ApiError('owner_source_review_required',403)
                self.runtime.validate_decision(con,decision['id'],'source_review',sha,actor)
            elif action=='worker_execution':
                seals=self._valid_seals(subject['id'])
                if not seals: raise ApiError('owner_seal_required',403)
                source=OwnerCsvReception(self.management,seals[-1]['id'],config_dir=self.config_dir,runtime=self.runtime)
                source._validate(con)
                refs=self._configuration_refs(con)
                if payload.get('configuration_refs')!=refs:raise ApiError('configuration_changed',409)
            else: raise ApiError('invalid_input',422)
        return dict(subject_sha256=sha,subject_revision=subject['revision'],technical_checks_passed=True,
            action=action,source_approved=action=='source_review',sealed=False,worker_committed=False,
            network_requests=0,production_authorized=False,
            **({'configuration_refs':refs} if action=='worker_execution' else {}))

    def _configuration_refs(self, con=None):
        # The existing saved country/region/rule authority; no second config model.
        wanted={'country':lambda v:v.get('code')=='SG',
            'region':lambda v:v.get('key')=='sg_west_tile8',
            'industry':lambda v:v.get('key')=='ready_mix_concrete_manufacturer',
            'search_rule':lambda v:v.get('region')=='sg_west_tile8' and v.get('providers')==['sg_acra'],
            'provider':lambda v:v.get('provider')=='sg_acra' and v.get('country_code')=='SG',
            'execution_policy':lambda v:v.get('region')=='sg_west_tile8'}
        result=[]
        for kind, test in wanted.items():
            values=[r for r in self.management.list('configuration:'+kind,limit=100)['items'] if r['value'].get('enabled') and test(r['value'])]
            if len(values)!=1: raise ApiError('configuration_incomplete',422)
            result.append(dict(id=values[0]['id'],revision=values[0]['revision']))
        return result

    def execute(self,actor,action,payload,policy):
        if action=='execute_seal': return self._seal(actor,payload,policy)
        if action=='execute_worker': return self._worker(actor,payload,policy)
        raise ApiError('invalid_input',422)

    def worker_registry(self):
        """Read-only composition refresh for the original owning Worker loop."""
        from ..worker.owner_csv_provider import OwnerCsvProvider,OwnerCsvRegistry
        bindings=self.management.list('owner_worker_binding',limit=100)['items']
        if not bindings:return None
        # One fixed CSV intake in D22. Invalid/revoked binding is NOT a reason
        # to return the old fixture adapter for this queued business work.
        binding=bindings[-1]['value']
        return OwnerCsvRegistry(OwnerCsvProvider(management=self.management,database=self.root/'leads.sqlite3',
            config_dir=self.config_dir,capture_id=binding['capture_id'],runtime=self.runtime))

    def recover(self,actor,action,payload,policy):
        """Only original receipts/state; never repeat a seal, publish or trigger."""
        with self.management.connect() as con:
            command=con.execute('SELECT digest,result FROM commands WHERE actor=? AND operation_id=?',
                                (actor.employee_id,payload['operation_id'])).fetchone()
            if command and action in {'migrate','execute_seal'}:
                expected=fingerprint(dict(action='owner_subject_migrate' if action=='migrate' else 'owner_csv_seal',
                    target=None,payload=payload,revision=None))
                if command['digest']!=expected:raise ApiError('operation_conflict',409)
                return json.loads(command['result'])
            if action!='execute_worker':return None
            record=con.execute("SELECT * FROM objects WHERE kind='owner_worker_binding' AND natural_key=?",(payload['decision_id'],)).fetchone()
            if record is None:return None
            binding=self.management._row(record);value=binding['value']
            if value['subject_id']!=payload['subject_id'] or value['subject_sha256']!=payload['subject_sha256']:
                raise ApiError('operation_conflict',409)
        with sqlite3.connect((self.root/'worker.sqlite3').as_uri()+'?mode=ro',uri=True) as con:
            con.row_factory=sqlite3.Row
            run=con.execute('SELECT id,status FROM worker_runs WHERE plan_id=? AND occurrence_key=?',
                (value['plan_id'],'manual:owner-trigger-'+payload['decision_id'])).fetchone()
        if run is None:return None
        with sqlite3.connect((self.root/'leads.sqlite3').as_uri()+'?mode=ro',uri=True) as con:
            receipt=con.execute('SELECT receipt_json FROM business_ingress_receipts WHERE execution_id=?',(run['id'],)).fetchone()
        persisted=json.loads(receipt[0]) if receipt else None
        return dict(state='committed' if persisted else 'queued',binding=binding,run_id=run['id'],
            worker_status=run['status'],worker_committed=bool(persisted and persisted.get('committed')),
            persistence=persisted,recovered_read_only=True,network_requests=0,production_authorized=False)

    def _seal(self,actor,payload,policy):
        def work(con,_):
            subject=self._subject(payload,con);sha=subject['value']['subject_sha256']
            self.runtime.validate_decision(con,payload['decision_id'],'seal',sha,actor)
            source=self._latest_decision('source_review',sha)
            if source is None: raise ApiError('owner_source_review_required',403)
            self.runtime.validate_decision(con,source['id'],'source_review',sha,actor)
            row,v,records,grant,_=self._original(con)
            sealed=dict(version=1,protocol=PROTOCOL,origin='synthetic_owner_csv' if v['synthetic'] else 'owner_reviewed_official_csv',
                synthetic=v['synthetic'],source_version=v['source_version'],dataset_id=DATASET_ID,source_request_id=row['id'],
                captured_at=v['observed_at'],retention_until=v['retention_until'],owner_policy_id=policy['id'],
                owner_subject_id=subject['id'],source_decision_id=source['id'],seal_decision_id=payload['decision_id'],
                csv_evidence={k:v[k] for k in ('file_sha256','projection_sha256','bytes','metadata','source_authenticity')},
                sealed_by=actor.employee_id,rows=[dict(registry=r.model_dump(mode='json'),grant=grant.model_dump(mode='json')) for r in records],
                statistics=v['statistics'],new_real_collection=not v['synthetic'],external_requests_by_reception=0,production_authorized=False)
            natural='owner-csv:'+subject['id']+':'+payload['decision_id']
            old=con.execute("SELECT * FROM objects WHERE kind='acra_observation_seal' AND natural_key=?",(natural,)).fetchone()
            if old:return self.management._row(old)
            return self.management._insert(con,'acra_observation_seal',actor.employee_id,dict(payload=sealed,sha256=fingerprint(sealed)),natural)
        return self.management._command(actor,payload['operation_id'],None,'owner_csv_seal',None,payload,work,admin=True)

    def _worker(self,actor,payload,policy):
        from ..worker.owner_csv_provider import OwnerCsvProvider,OwnerCsvRegistry
        from ..worker.service import WorkerService
        from ..lead_collection.business_ingress import BusinessIngress
        from .publication import PublicationService,PublicationDraft
        from ..b2b_sources.acra.version_binding import FixedSelection
        from ..lead_collection.contracts import PlanLimits
        from .contracts import ConfigRef
        subject=self._subject(payload);sha=subject['value']['subject_sha256']
        decision=self.runtime.require_decision(actor,payload['decision_id'],'worker_execution',sha)
        refs=self._configuration_refs()
        approved_refs=decision['value']['business_result'].get('configuration_refs')
        if approved_refs!=refs:raise ApiError('configuration_changed',409)
        seals=self._valid_seals(subject['id'])
        if not seals:raise ApiError('owner_seal_required',403)
        source=OwnerCsvReception(self.management,seals[-1]['id'],config_dir=self.config_dir,runtime=self.runtime)
        database=self.root/'leads.sqlite3'
        with source.admission_guard():
            con=source._admission_con
            if con.execute("SELECT 1 FROM objects WHERE kind='lifecycle_recovery'").fetchone():raise ApiError('management_recovery_required',403)
            with sqlite3.connect(database.as_uri()+'?mode=ro',uri=True) as target:
                initialized=target.execute("SELECT 1 FROM sqlite_master WHERE name='business_ingress_meta'").fetchone()
            if not initialized: BusinessIngress.initialize(database,source.snapshot_id,received_source=source)
        adapter=OwnerCsvProvider(management=self.management,database=database,config_dir=self.config_dir,capture_id=source.capture_id,runtime=self.runtime)
        worker=WorkerService(self.root/'worker.sqlite3',provider_registry=OwnerCsvRegistry(adapter))
        # This original service will continue to check the decision at every source admission.
        publication=PublicationService(self.management,worker,isolated_root=self.root)
        now=datetime.now(timezone.utc)
        def request_work(con,_):
            self.runtime.validate_decision(con,decision['id'],'worker_execution',sha,actor)
            request=dict(scope=dict(country_code='SG',region='sg_west_tile8',industries=['ready_mix_concrete_manufacturer'],providers=['sg_acra'],purposes=['registry_identity']),
                kind='one_time',valid_from=now.isoformat(),valid_until=decision['value']['valid_until'],maximum_requests=0,maximum_daily_requests=0,
                maximum_cost_microusd=0,minimum_interval_seconds=1,source_version=source.observation_id,
                license_reference='owner-csv:'+sha)
            return self.management._insert(con,'owner_worker_request',actor.employee_id,dict(request=request,decision_id=decision['id'],subject_sha256=sha,policy_id=policy['id']),decision['id'])
        request=self.management._command(actor,'owner-request-'+decision['id'],None,'owner_worker_request',None,dict(decision_id=decision['id']),request_work,admin=True)
        draft=PublicationDraft(configurations=[ConfigRef(**r) for r in refs],authorization_request_id=request['id'],
            selection=FixedSelection(shard='C',dataset_id=DATASET_ID,side='primary',code='23951'),limits=PlanLimits(max_requests=0,max_records=10,max_bytes=2097152,max_cost_usd=0))
        worker.set_source_policy('sg_acra',approved=True,license_version=adapter.permission_version)
        prefix='owner-publish-'+decision['id']
        row=publication.draft(actor,prefix+'-draft',draft)
        row=self.management.get(row['id'])
        if row['value']['status']=='draft':row=publication.validate(actor,prefix+'-validate',row['id'],row['revision'])
        if row['value']['status']=='validated':row=publication.decide(actor,prefix+'-approve',row['id'],row['revision'],'approve','Owner approved exact isolated zero-network CSV business execution')
        if row['value']['status']=='approved':row=publication.publish(actor,prefix+'-publish',row['id'],row['revision'])
        if row['value']['status']=='published' and not row['value'].get('handoff'):
            row=publication.handoff(actor,prefix+'-handoff',row['id'],row['revision'])
        def binding_work(con,_):
            return self.management._insert(con,'owner_worker_binding',actor.employee_id,
                dict(capture_id=source.capture_id,subject_id=subject['id'],subject_sha256=sha,decision_id=decision['id'],
                    policy_id=policy['id'],plan_id=row['value']['worker_plan_id']),decision['id'])
        binding=self.management._command(actor,'owner-binding-'+decision['id'],None,'owner_worker_binding',None,dict(decision_id=decision['id']),binding_work,admin=True)
        run=worker.trigger(row['value']['worker_plan_id'],'owner-trigger-'+decision['id'])
        run_id=run['execution_id']
        # Original separately-owned Worker consumes the queue. This API never runs a Provider inline.
        return dict(state='queued',binding=binding,publication_id=row['id'],run_id=run_id,
                    worker_committed=False,network_requests=0,production_authorized=False)
