"""One metadata-only Worker authority operation. No Run or download admission."""
from datetime import datetime, timezone
import hashlib
import os
import re
import time

from ..b2b_sources.acra.adapter import ACRAError, parse_metadata
from ..b2b_sources.acra.batch import encoded, now, signature
from ..b2b_sources.acra.filtered_transport import FilteredDownloadClient, FilteredDownloadError, _strict_json
from ..b2b_sources.acra.pinned_csv_evidence import maintain_directory
from ..b2b_sources.acra.version_binding import authorize_versions, reserve_version_call
from ..lead_collection.contracts import fingerprint, stable_id
from ..multi_source.config import Limits as UsageLimits
from ..multi_source.usage import UsageLedger
from .acra_pilot import DATASET_ID, LIMITS, READINESS_PILOT, SUCCESSOR_PILOT, readiness_plan_id


ENDPOINT = f'https://api-production.data.gov.sg/v2/public/api/datasets/{DATASET_ID}/metadata'
NAME = "ACRA Information on Corporate Entities ('C')"
OPERATION = 'acra_c_metadata_discovery'
OPENAPI = {'openapi': '3.0.3', 'info_version': '1.0.11'}
PAGE_ORDER = ('uen issuance_agency_id entity_name entity_type_description business_constitution_description '
    'company_type_description paf_constitution_description entity_status_description registration_incorporation_date '
    'uen_issue_date address_type block street_name level_no unit_no building_name postal_code other_address_line1 '
    'other_address_line2 account_due_date annual_return_date primary_ssic_code primary_ssic_description '
    'primary_user_described_activity secondary_ssic_code secondary_ssic_description secondary_user_described_activity '
    'no_of_officers').split() + [f'former_entity_name{i}' for i in range(1,16)] + [
    field for i in range(1,6) for field in (f'uen_of_audit_firm{i}', f'name_of_audit_firm{i}')]


def _normalized(name):
    return re.sub(r'[^a-z0-9]', '', name.casefold())


def fingerprint_metadata(raw, columns, *, payload=None, digest=signature, profile=None, dataset=None):
    dataset_id, name, page_order = (
        (profile.dataset_id, profile.name, profile.page_order) if profile else
        (dataset.dataset_id, dataset.name, PAGE_ORDER) if dataset else (DATASET_ID, NAME, PAGE_ORDER)
    )
    if payload is None:
        payload = _strict_json(raw)
    data = payload.get('data')
    if (type(payload.get('code')) is not int or payload['code'] != 0 or payload.get('errorMsg')
            or not isinstance(data, dict) or data.get('datasetId') != dataset_id or data.get('name') != name
            or str(data.get('format', '')).casefold() != 'csv'):
        raise ValueError('metadata_dataset_identity')
    if not data.get('managedBy'):
        raise ValueError('metadata_manager_missing')
    if _normalized(str(data['managedBy'])) not in {'acra','accountingandcorporateregulatoryauthority',
            'acraaccountingandcorporateregulatoryauthority','accountingandcorporateregulatoryauthorityacra'}:
        raise ValueError('metadata_dataset_identity')
    schema = data.get('columnMetadata')
    if not isinstance(schema, dict) or any(key not in schema for key in ('order','map','metaMapping')):
        raise ValueError('metadata_schema_missing')
    order, labels, mappings = (schema[k] for k in ('order','map','metaMapping'))
    if (not isinstance(order,list) or not all(isinstance(k,str) for k in order)
            or not isinstance(labels,dict) or not isinstance(mappings,dict)
            or len(order)!=len(page_order) or len(set(order))!=len(order) or set(order)!=set(labels) or set(order)!=set(mappings)):
        raise ValueError('metadata_full_schema_structure')
    for position,key in enumerate(order):
        field = mappings[key]
        if (not isinstance(labels[key],str) or not isinstance(field,dict)
                or not isinstance(field.get('name'),str) or not isinstance(field.get('columnTitle'),str)
                or _normalized(labels[key]) != _normalized(field['columnTitle'])
                or str(field.get('index')) != str(position)):
            raise ValueError('metadata_field_mapping')
    if [_normalized(labels[key]) for key in order] != [_normalized(label) for label in page_order]:
        raise ValueError('metadata_catalog_order_mismatch')
    if profile:
        if not profile.matches_mapping(order, labels, mappings):
            raise ValueError('metadata_field_mapping')
        selected = {mappings[key]['name']: key for key in profile.metadata_ids}
    else:
        parsed = parse_metadata(payload, dataset_id)
        selected = {mappings[key]['name']: key for key in parsed.columns.values()}
    if set(selected) != set(columns) or [mappings[key]['name'] for key in order if key in selected.values()] != columns:
        raise ValueError('metadata_projection_mismatch')
    fields = [dict(source_field=name, metadata_id=selected[name], title=labels[selected[name]],
                   position=order.index(selected[name]), mapping=mappings[selected[name]]) for name in columns]
    page_types={'uen':'Text (UEN)','registration_incorporation_date':'Date (YYYY-MM-DD)'}
    if dataset:
        from ..b2b_sources.acra.automation_admission import profiles

        current=profiles().get(dataset.dataset_id)
        if not current or current[0]!=dataset:
            raise ValueError('metadata_dataset_identity')
        # The transport profile pins metadata types independently of CSV value validation.
        page_types['registration_incorporation_date']=current[1].registration_date_type
    if dataset and any(item['mapping'].get('dataType')!=page_types.get(item['source_field'],'Text')
                       for item in fields):
        raise ValueError('metadata_projected_types_missing')
    if any(type(item['mapping'].get('dataType')) is not int
           and item['mapping'].get('dataType')!=page_types.get(item['source_field'],'Text') for item in fields):
        raise ValueError('metadata_projected_types_missing')
    version = data.get('datasetVersion', data.get('version'))
    if not isinstance(version, (str, int)) or type(version) is bool or version == '':version = None
    optional = {key: data.get(key) for key in ('createdAt','lastUpdatedAt','coverageStart','coverageEnd')}
    return dict(dataset_id=dataset_id, dataset_name=name, format=data['format'], managed_by=data['managedBy'],
                api_endpoint_version='v2', download_api_endpoint_version='v1', openapi=OPENAPI,
                dataset_version=version, timestamps=optional, fields=fields, source_columns=len(order),
                raw_metadata_sha256=hashlib.sha256(raw).hexdigest(), full_source_schema_sha256=digest(schema),
                projected_schema_sha256=digest(fields),
                type_encoding='documented_strings_from_dataset_page' if isinstance(fields[0]['mapping']['dataType'],str) else 'uninterpreted_integer_codes',
                missing_metadata=[key for key,value in optional.items() if not value])


class MetadataWire:
    def __init__(self, gate):
        self.gate = gate
        self.attempted = False

    def request(self, method, url, **kwargs):
        if self.attempted or method!='GET' or url!=ENDPOINT or 'json' in kwargs:
            raise FilteredDownloadError('metadata_endpoint_scope')
        self.gate()
        self.attempted = True
        import requests
        session = requests.Session()
        session.trust_env = False
        session.mount('https://', requests.adapters.HTTPAdapter(max_retries=0))
        try:
            response = session.get(url, headers=kwargs['headers'], timeout=(10,20), stream=True,
                                   allow_redirects=False, verify=True)
        except BaseException:
            session.close()
            raise
        close = response.close
        def close_owned():
            try:close()
            finally:session.close()
        response.close = close_owned
        return response


def lock_metadata_snapshot(store, scope, identity, raw, usage_id, call_id, *, reconciled=False,
                           require_dataset_version=False):
    evidence=fingerprint_metadata(raw,scope['columns'])
    if require_dataset_version:
        version=evidence['dataset_version']
        if version is None or isinstance(version,str) and not version.strip():
            raise ValueError('metadata_dataset_version_missing')
        try:
            updated=datetime.fromisoformat(evidence['timestamps']['lastUpdatedAt'])
            if updated.utcoffset() is None:
                raise ValueError
        except (TypeError, ValueError):
            raise ValueError('metadata_official_update_time_unverified') from None
    if scope.get('pilot')==SUCCESSOR_PILOT:
        reference=scope['historical_schema_reference']
        if (any(evidence[key]!=reference[key] for key in ('dataset_id','source_columns',
                'full_source_schema_sha256','projected_schema_sha256'))
                or not evidence['timestamps']['lastUpdatedAt']):
            raise ValueError('metadata_successor_schema_changed')
    with store.connect(write=True) as con:
        row=con.execute('''SELECT c.started_at,c.response_bytes,b.phase,b.error_code,s.initial_schema_json
            FROM calls c JOIN version_calls v ON v.call_id=c.id
            JOIN version_batches b ON b.authorization_id=v.authorization_id
            JOIN version_selections s ON s.authorization_id=b.authorization_id AND s.selection_index=0
            WHERE c.id=? AND c.grant_id=? AND b.execution_id=? AND b.synthetic=0 AND v.phase='discover'
              AND c.operation='metadata' AND c.status='ok' AND c.http_status=200''',
            (call_id,identity,scope['execution_id'])).fetchone()
        if (not row or row['response_bytes']!=len(raw) or row['initial_schema_json'] is not None
                or (row['phase'],row['error_code'])!=(('failed','metadata_projected_types_missing') if reconciled else ('discovering',None))):
            raise ValueError('metadata_response_not_settled_or_already_locked')
        snapshot=dict(evidence,snapshot_id=stable_id('acra-c-metadata-snapshot',identity),
            pilot_plan_id=scope['plan_id'],execution_id=scope['execution_id'],scope_sha256=fingerprint(scope),
            grant_id=identity,owner_uuid=scope['owner_employee_id'],http_status=200,request_at=row['started_at'],
            usage_ledger_call_id=usage_id,protocol_call_id=call_id,
            api_budget_remaining=LIMITS['api_requests']-1,execution_enabled=False,
            offline_reconciled=reconciled,initial_validation_issue=row['error_code'])
        binding=signature(snapshot)
        if con.execute("UPDATE version_batches SET phase='metadata_locked',locked_hash=?,plan_json=?,locked_at=? WHERE authorization_id=? AND locked_hash IS NULL",
                       (binding,encoded({'pilot_plan_id':scope['plan_id'],'snapshot_sha256':binding,'tasks':[]}),now(),identity)).rowcount!=1:
            raise ValueError('metadata_binding_already_locked')
        con.execute('UPDATE version_selections SET initial_schema_json=?,initial_call_id=?,checked_at=? WHERE authorization_id=? AND selection_index=0 AND initial_schema_json IS NULL',
                    (encoded(snapshot),call_id,now(),identity))
    return snapshot,binding


def discover(worker, store, config, scope, grant, revalidate, raw_file, *, require_dataset_version=False):
    """Reserve with the existing UsageLedger and mirror into the v1 discovery ledger."""
    revalidate()
    if (worker.authority_id!=scope['worker_authority_id'] or worker.path.parent!=store.path.parent
            or str(store.path)!=scope['protocol_path']):
        raise ValueError('metadata_worker_binding')
    execution = scope['execution_id']
    maintain_directory(store.path, execution_id=execution)
    identity = grant['grant_id']
    authorization = dict(kind='acra_versions_v1', authorization_id=identity, execution_id=execution,
        actor=scope['owner_employee_id'], reference='Attended C pilot metadata-only approval', issued_at=grant['issued_at'],
        selections=[dict(shard='C',dataset_id=DATASET_ID,side='primary',code='23951')],
        maximum_requests=1, maximum_requests_per_task=1, maximum_polls_per_task=0,
        maximum_download_bytes=config.max_download_bytes, maximum_records_per_task=config.max_records_per_task,
        ssic_version=config.ssic_version,rule_version=config.rule_version,entity_type='Local Company',
        active_only=True,live_company_only=True)
    authorize_versions(store,config,authorization,pilot_bound=True)
    with store.connect(write=True) as con:
        if con.execute("UPDATE version_batches SET phase='discovering' WHERE authorization_id=? AND phase='authorized'",
                       (identity,)).rowcount!=1:
            raise ValueError('metadata_already_attempted')

    def ledger_guard(con, provider, run_id, operation, cost):
        meta = dict(con.execute("SELECT key,value FROM worker_meta WHERE key IN ('authority_id','authority_path')"))
        plan = con.execute('SELECT scope_hash,enabled,authorization_id FROM worker_plans WHERE id=?',(scope['plan_id'],)).fetchone()
        if (provider,run_id,operation,cost)!=('sg_acra',execution,OPERATION,0) or (
                meta != {'authority_id':worker.authority_id,'authority_path':str(worker.path)}
                or scope['plan_id']!=readiness_plan_id(worker.authority_id,scope.get('pilot',READINESS_PILOT))
                or plan!=(scope['worker_scope_hash'],0,None)
                or con.execute('SELECT 1 FROM worker_runs WHERE id=? OR plan_id=?',(execution,scope['plan_id'])).fetchone()):
            raise ValueError('metadata_plan_scope')

    ledger = UsageLedger(worker.path,initialize=False,reservation_guard=ledger_guard)
    class Delegate:
        usage_id = None
        call_id = None

        def reserve(self, reference, ticket, operation):
            if (reference,operation)!=(identity,'metadata') or self.usage_id is not None:
                raise ValueError('metadata_operation_scope')
            revalidate()
            self.usage_id = ledger.reserve('sg_acra', execution, OPERATION, 'acra_free_api', 0,
                UsageLimits(max_requests_per_run=1,max_requests_per_day=LIMITS['api_requests'],monthly_budget_usd=0,min_interval_seconds=13))
            self.call_id = ticket

        def registered(self, ticket):
            if ticket!=self.call_id:raise ValueError('metadata_call_binding')

    delegate = Delegate()
    store.request_authority = delegate
    def reserve(operation, parameters):
        if parameters:raise ValueError('metadata_operation_scope')
        ticket, delay = reserve_version_call(store, identity, 0, operation, phase='discover', config=config)
        time.sleep(max(delay, ledger.wait_seconds(delegate.usage_id)))
        return ticket

    def gate():
        revalidate()
        with store.connect() as con:
            row=con.execute("SELECT status FROM calls WHERE id=? AND grant_id=? AND operation='metadata'",
                            (delegate.call_id,identity)).fetchone()
        if not row or row[0]!='reserved' or delegate.usage_id is None:
            raise ValueError('metadata_call_binding')

    result = dict(status='BLOCKED', snapshot=None, usage_id=None, protocol_call_id=None, real_get_attempts=0)
    def finish(ticket, *, status, http_status, response_bytes, elapsed_seconds, diagnostic):
        result.update(http_status=http_status,response_bytes=response_bytes,elapsed_seconds=elapsed_seconds,
                      transport_status=status, diagnostic=diagnostic)
        ledger.finish(delegate.usage_id, status if status in {'ok','network_error','response_limit'} else
                      'http_error' if status=='api_http_error' else 'format_error')
        with store.connect(write=True) as con:
            con.execute('UPDATE calls SET ended_at=?,status=?,http_status=?,response_bytes=?,elapsed_seconds=?,diagnostic_json=? WHERE id=? AND status=\'reserved\'',
                        (now(),status,http_status,response_bytes,elapsed_seconds,encoded(diagnostic) if diagnostic else None,ticket))

    wire = MetadataWire(gate)
    try:
        client = FilteredDownloadClient(reserve=reserve,finish=finish,session=wire,dataset_id=DATASET_ID,
                                        min_interval=13,maximum_requests=1,live_company_only=True)
        raw = client.metadata_bytes(require_json=True)
        with raw_file.open('xb') as output:
            output.write(raw); output.flush(); os.fsync(output.fileno())
        result['raw_metadata_sha256'] = hashlib.sha256(raw).hexdigest()
        revalidate()
        snapshot,binding=lock_metadata_snapshot(store,scope,identity,raw,delegate.usage_id,delegate.call_id,
                                                require_dataset_version=require_dataset_version)
        result.update(snapshot=snapshot, binding_sha256=binding,
                      status='PASS' if snapshot['dataset_version'] is not None and not snapshot['missing_metadata'] else 'CONDITIONAL')
    except (ACRAError, FilteredDownloadError, ValueError) as error:
        code=getattr(error,'code',str(error))
        result.update(error=code,status='CONDITIONAL' if code in {'metadata_manager_missing','metadata_schema_missing','metadata_projected_types_missing'} else 'BLOCKED')
        with store.connect(write=True) as con:
            con.execute("UPDATE version_batches SET phase='failed',error_code=? WHERE authorization_id=? AND phase='discovering'",
                        (code,identity))
    result.update(real_get_attempts=int(wire.attempted),usage_id=delegate.usage_id,protocol_call_id=delegate.call_id,
                  api_budget_remaining=LIMITS['api_requests']-int(delegate.usage_id is not None))
    return result
