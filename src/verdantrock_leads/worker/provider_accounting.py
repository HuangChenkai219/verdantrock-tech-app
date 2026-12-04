"""Single spend authority with fail-closed, non-atomic ACRA audit replication.

Reserve Worker usage FIRST. An orphaned reservation is never released or retried.
ACRA calls are mirrors, not extra tokens; durable semantic checkpoints are required
before clearing external_pending. No cross-file atomicity is claimed.
"""
import copy
import json

from .contracts import CODES,WorkerError
from .management import _TransactionView


def pinned_receipt_detail(con, identity, scope):
    from .acra_pilot import LIMITS

    counts = dict(con.execute('SELECT operation,count(*) FROM provider_usage WHERE run_id=? GROUP BY operation',
                             (identity,)))
    prior = counts.pop('acra_c_metadata_discovery', 0)
    files = counts.pop('acra_download_file', 0)
    api = sum(counts.values())
    responses = con.execute('SELECT count(*) FROM worker_provider_calls WHERE run_id=? AND http_status IS NOT NULL',
                            (identity,)).fetchone()[0]
    return dict(owner_scope_sha256=scope['pinned_snapshot']['scope_sha256'],
        worker_scope_sha256=scope['worker_scope_hash'], prior_api_reservations=prior,
        execution_api_reservations=api, execution_file_reservations=files,
        execution_http_responses=responses, remaining_api=max(0, LIMITS['api_requests']-prior-api),
        remaining_file=max(0, LIMITS['file_requests']-files))


def status(service,identity):
    from .observed_live import PREFIX
    from .collection_live import PREFIX as COLLECTION_PREFIX
    from .acra_identity_lookup import PREFIX as IDENTITY_PREFIX
    from .acra_wide_projection import PREFIX as WIDE_PREFIX, MODE as WIDE_MODE
    with service.store.connect() as con:
        run=con.execute('SELECT status,external_pending,authorization_id FROM worker_runs WHERE id=?',(identity,)).fetchone()
        if not run:raise WorkerError('not_found')
        if not con.execute("SELECT 1 FROM sqlite_master WHERE name='worker_provider_runs'").fetchone():return None
        binding=con.execute('SELECT * FROM worker_provider_runs WHERE run_id=?',(identity,)).fetchone()
        if not binding:return None
        rows=con.execute('SELECT * FROM worker_provider_calls WHERE run_id=?',(identity,)).fetchall()
        used=con.execute('SELECT count(*) FROM provider_usage WHERE run_id=?',(identity,)).fetchone()[0]
        prior=con.execute("SELECT count(*) FROM provider_usage WHERE run_id=? AND operation='acra_c_metadata_discovery'",(identity,)).fetchone()[0]
    collection=str(run['authorization_id']).startswith(COLLECTION_PREFIX)
    observed=collection or str(run['authorization_id']).startswith(PREFIX)
    exact=str(run['authorization_id']).startswith(IDENTITY_PREFIX)
    wide=str(run['authorization_id']).startswith(WIDE_PREFIX)
    real=observed or exact or wide or str(run['authorization_id']).startswith('acra_c_download_')
    mode=(WIDE_MODE if wide else 'acra_datastore_exact_identity_v1' if exact else
          'observed_acra_collection_protocol' if collection else 'observed_acra_c_protocol' if observed
          else 'pinned_acra_c_protocol' if real else 'isolated_acra_protocol')
    return dict(execution_mode=mode,synthetic=not real,real_network_enabled=False,
        budget_authority='worker_usage_ledger',child_authorization_id=binding['child_authorization_id'],
        canonical_reservations=used,mapped_calls=len(rows),mirrored_calls=sum(r['status']!='reserved' for r in rows),
        settled_calls=sum(bool(r['acknowledged']) for r in rows),
        response_bytes=sum(r['response_bytes'] for r in rows),
        reconciliation_required=bool(run['external_pending']) or run['status']=='needs_reconciliation'
            or used!=len(rows)+prior,last_error=binding['last_error'])


class RequestAuthority:
    """Trusted per-execution delegate. The HTTP layer cannot construct or invoke it."""
    def __init__(self,context,store,child_id):
        self.context,self.service,self.store,self.child_id=context,context.service,store,child_id
        self.quota = None

    def error(self,code):
        code=code if code in CODES else 'provider_error'
        with self.service.store.queue_write('request') as con:
            con.execute('UPDATE worker_provider_runs SET last_error=? WHERE run_id=?',(code,self.context.execution_id))

    def _pending(self):
        with self.service.store.connect() as con:
            return con.execute('SELECT * FROM worker_provider_calls WHERE run_id=? AND acknowledged=0 ORDER BY usage_id',
                (self.context.execution_id,)).fetchall()

    def _durable(self,row,terminal=False):
        with self.store.connect() as con:
            call=con.execute('SELECT * FROM calls WHERE id=? AND grant_id=?',
                (row['acra_call_id'],self.child_id)).fetchone()
            if not call or call['status']=='reserved' or call['http_status'] is None:return False
            job=con.execute('SELECT * FROM jobs WHERE id=?',(call['job_id'],)).fetchone() if call['job_id'] else None
            if call['operation']=='initiate_download' and (not job or not job['initiated_at']):
                return False  # An HTTP status alone cannot prove whether initiation took effect.
            if call['operation']=='download_file' and job and job['error_code']=='local_processing_error':
                return False  # Business DB and ACRA sidecar may have committed different portions.
            if call['status']!='ok':return terminal
            if terminal:
                batch=con.execute('SELECT phase FROM version_batches WHERE authorization_id=?',(self.child_id,)).fetchone()
                return batch and batch[0] in {'completed','failed','waiting'}
            operation=call['operation']
            if operation=='metadata':
                initial=con.execute('SELECT initial_schema_json FROM version_selections WHERE initial_call_id=?',
                    (call['id'],)).fetchone()
                if initial:return bool(initial[0])
                recheck=con.execute('SELECT recheck_schema_json FROM version_selections WHERE authorization_id=? AND job_id=?',
                    (self.child_id,call['job_id'])).fetchone()
                return recheck and bool(recheck[0])
            if operation=='initiate_download':return job and bool(job['initiated_at'])
            if operation=='poll_download':return job and job['generation_status'] in {'pending','ready_link_issued'}
            return False  # CSV content must be processed and journaled before settlement.

    def settle(self,*,terminal=False,connection=None):
        rows=self._pending()
        if any(not self._durable(r,terminal) for r in rows):raise WorkerError('unsafe_resume')
        def apply(con):
            run=self.service._checked(con,self.context.execution_id,self.context.token)
            for row in rows:
                con.execute('UPDATE worker_provider_calls SET acknowledged=1 WHERE usage_id=?',(row['usage_id'],))
            if rows:
                con.execute('UPDATE worker_runs SET external_pending=0 WHERE id=?',(run['id'],))
                self.service._event(con,run['id'],'provider_checkpoint')
        if connection is not None:apply(connection)
        else:
            with self.service.store.queue_write('request') as con:apply(con)

    def reserve(self,identity,ticket,operation):
        try:
            if identity!=self.child_id:raise WorkerError('authorization_scope')
            self.context.check()
            # Previous response must have a durable ACRA protocol checkpoint.
            self.settle()
            if operation=='initiate_download':
                with self.store.connect() as con:
                    snapshot=con.execute('SELECT initial_schema_json FROM version_selections WHERE authorization_id=?',
                        (identity,)).fetchone()
                if not snapshot or not snapshot[0]:raise WorkerError('unsafe_resume')
                value=json.loads(snapshot[0])
                self.context.lock_version(value.get('binding_sha256') or value['source_version'])
            ledger=self.service.ledger(self.context.execution_id,self.context.token)
            if self.quota is not None:
                ledger.reservation_recorder = self.quota.record
            usage=ledger.reserve('sg_acra',self.context.execution_id,'acra_'+operation,'acra_free_api',0,
                self.service.request_limits(self.context.execution_id))
            with self.service.store.queue_write('request') as con:
                self.service._checked(con,self.context.execution_id,self.context.token)
                con.execute('INSERT INTO worker_provider_calls(usage_id,run_id,acra_call_id,child_authorization_id,operation) VALUES(?,?,?,?,?)',
                    (usage,self.context.execution_id,ticket,identity,operation))
                self.service._event(con,self.context.execution_id,'provider_request_mapped')
        except WorkerError as error:
            self.error(error.code)
            raise

    def cooldown(self, ticket):
        if self.quota is None:
            return 0
        with self.service.store.connect() as con:
            row = con.execute("""SELECT u.scheduled_at FROM worker_provider_calls c
                JOIN provider_usage u ON u.id=c.usage_id WHERE c.run_id=? AND c.acra_call_id=?
                AND c.status='audit_reserved'""", (self.context.execution_id, ticket)).fetchone()
        if row is None:
            raise WorkerError('unsafe_resume')
        return max(0, row[0] - self.service.clock().timestamp())

    def start(self, ticket):
        if self.quota is None:
            return
        with self.service.store.queue_write('request') as con:
            self.service._checked(con, self.context.execution_id, self.context.token)
            row = con.execute("""SELECT usage_id FROM worker_provider_calls
                WHERE run_id=? AND acra_call_id=? AND status='audit_reserved' AND acknowledged=0""",
                (self.context.execution_id, ticket)).fetchone()
            if row is None:
                raise WorkerError('unsafe_resume')
            self.quota.start(con, row[0], self.service.clock())
            con.execute("UPDATE worker_provider_calls SET status='sending' WHERE usage_id=?", (row[0],))

    def finish(self,ticket,values):
        # Accounting can record a late response, but cannot clear a lease or
        # checkpoint. The fenced authorization check below prevents processing.
        with self.service.store.queue_write('request') as con:
            row=con.execute('SELECT * FROM worker_provider_calls WHERE acra_call_id=? AND run_id=?',
                (ticket,self.context.execution_id)).fetchone()
            if not row:raise WorkerError('unsafe_resume')
            state=('ok' if values['status']=='ok' else 'network_error' if values['http_status'] is None else 'http_error')
            con.execute('UPDATE provider_usage SET status=? WHERE id=?',(state,row['usage_id']))
            con.execute('UPDATE worker_provider_calls SET status=?,http_status=?,response_bytes=? WHERE usage_id=?',
                (state,values['http_status'],values['response_bytes'],row['usage_id']))
            if self.quota is not None and values['http_status']==429:
                from .acra_quota import note_source_cooldown

                note_source_cooldown(con,self.service.clock(),values.get('diagnostic') or {})
        try:self.context.check()
        except WorkerError as error:
            self.error(error.code);raise

    def registered(self,ticket):
        """Called only after the owning ACRA reservation transaction committed."""
        self.context.check()
        with self.service.store.queue_write('request') as con:
            self.service._checked(con,self.context.execution_id,self.context.token)
            con.execute("UPDATE worker_provider_calls SET status='audit_reserved' WHERE acra_call_id=? AND run_id=?",
                (ticket,self.context.execution_id))

    def commit_result(self,value,count):
        """Atomic local receipt/checkpoint/settlement, after non-atomic business ingest."""
        with self.service.store.queue_write('request') as con:
            self.settle(terminal=True,connection=con)
            view=copy.copy(self.service);view.store=_TransactionView(self.service.store,con)
            view.commit_step(self.context.execution_id,self.context.token,'provider-result',
                {'step':1,'observed_count':count},count)
            con.execute('UPDATE worker_provider_runs SET result_json=? WHERE run_id=?',
                (json.dumps(value,sort_keys=True),self.context.execution_id))
            self.service._event(con,self.context.execution_id,'provider_completed')
