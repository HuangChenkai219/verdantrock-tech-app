"""Offline catalog/planning and incremental registry processing services."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from typing import Literal
from uuid import uuid4

from alembic import command
from alembic.config import Config as AlembicConfig
from pydantic import Field,PrivateAttr
from sqlalchemy import select
from sqlalchemy.orm import Session
import yaml

from ..models import SafeModel
from .config import load_acra, Dataset, SSICRule
from .adapter import rights_for
from .db import ACRACandidate,ACRAAction
from .models import ACRAEnterprise
from .service import ACRAService
from ...models import ReviewItem
from ...search_planning.catalog import stable_id
from .filtered_download import CANDIDATE_COLUMNS
from .filtered_transport import parse_projected_csv, download_body


def now() -> str:return datetime.now(timezone.utc).isoformat()
def encoded(value) -> str:return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False)
def signature(value) -> str:return sha256(encoded(value).encode()).hexdigest()
def normalize_version(value):
    if value is None:return None
    try:
        parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
        if parsed.tzinfo is None:raise ValueError
        return parsed.astimezone(timezone.utc).isoformat()
    except (ValueError,TypeError,AttributeError):raise ValueError('source_version_format') from None


class BatchConfig(SafeModel):
    schema_version: Literal[1]
    country_code: Literal['SG']
    collection_id: Literal[2]
    database: str
    rule_version: str
    ssic_version: Literal['2020','2025']
    max_tasks: int = Field(ge=1,le=100)
    max_requests: int = Field(ge=1,le=600)
    max_polls_per_task: int = Field(ge=1,le=3)
    max_download_bytes: int = Field(ge=1024,le=2097152)
    max_records_per_task: int = Field(ge=1,le=5000)
    min_interval_seconds: float = Field(ge=12.1,le=60)
    entity_type: Literal['Local Company']
    active_only: Literal[True]
    definition_source: str
    code_confidence_primary: float = Field(ge=0,le=0.7)
    code_confidence_secondary: float = Field(ge=0,le=0.7)
    additional_codes: dict[str,dict[str,SSICRule]]
    _root: Path=PrivateAttr(default=Path('config'))


def load_batch_config(directory: str | Path) -> BatchConfig:
    try:
        result=BatchConfig.model_validate(yaml.safe_load((Path(directory)/'acra_batch.yaml').read_text(encoding='utf-8')))
        result._root=Path(directory).resolve();return result
    except (OSError,ValueError,TypeError,yaml.YAMLError):raise ValueError('invalid_batch_configuration') from None


def rules(config: BatchConfig, version: str | None = None):
    legacy=load_acra(config._root)
    version=version or config.ssic_version
    if version not in legacy.ssic.versions:raise ValueError('ssic_version_unsupported')
    return {**legacy.ssic.versions[version],**config.additional_codes.get(version,{})}


def review_summary(code: str, description: str | None, config: BatchConfig, *, side='primary', version=None) -> dict:
    from .ssic import normalized
    rule=rules(config,version).get(code)
    supported=bool(rule and description and all(normalized(a) in normalized(description) for a in rule.anchors))
    return dict(registered_industry_candidate=bool(rule),code=code,side=side,
        official_definition=rule.title if rule else None,declared_role=rule.role if rule else None,
        priority=rule.priority if rule else None,lexical_support=supported,
        description_status='missing' if not description else 'supports_specificity' if supported else 'business_text_specificity_unconfirmed',
        description_semantics='source_registration_text_not_assumed_canonical',
        code_confidence=config.code_confidence_primary if side=='primary' else config.code_confidence_secondary,
        rule_version=config.rule_version,production_confirmation='unknown',industry_confirmation='unknown',
        requires_review=True,limitation=rule.limitation if rule else 'Code not mapped')


class BatchStore:
    """Small independent SQLite sidecar; no change to central revision or old rows."""
    def __init__(self,path: str | Path):self.path=Path(path)

    @contextmanager
    def connect(self, *, write=False):
        if not self.path.is_file():raise ValueError('batch_database_not_initialized')
        connection=sqlite3.connect(self.path if write else self.path.resolve().as_uri()+'?mode=ro',uri=not write,timeout=10)
        connection.row_factory=sqlite3.Row;connection.execute('PRAGMA foreign_keys=ON')
        try:
            if write:connection.execute('BEGIN IMMEDIATE')
            yield connection
            if write:connection.commit()
        except BaseException:
            if write:connection.rollback()
            raise
        finally:connection.close()

    def initialize(self, *, observed=False):
        if observed:
            root=Path(__file__).resolve().parents[4]
            if (self.path.resolve().is_relative_to((root/'data').resolve())
                    or self.path.name!='acra-c-pilot-protocol.sqlite3'
                    or not self.path.is_file() or not self.dataset('C')['synthetic']):
                raise ValueError('observed_projection_requires_isolated_fixture')
        self.path.parent.mkdir(parents=True,exist_ok=True)
        target = 'acra_batch0003' if observed else 'acra_batch0002'
        if self.path.exists():
            with self.connect() as c:
                if c.execute("SELECT 1 FROM sqlite_master WHERE name='companies'").fetchone():raise ValueError('batch_database_path_conflict')
                if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('batch_integrity')
                if c.execute("SELECT 1 FROM sqlite_master WHERE name='alembic_version'").fetchone():
                    active = c.execute('SELECT version_num FROM alembic_version').fetchone()
                    if active and active[0] == 'acra_batch0003':
                        target = active[0]
            dest=self.path.parent/'backups'/f'acra_batch_{uuid4()}.sqlite3';dest.parent.mkdir(exist_ok=True)
            with self.connect() as c,sqlite3.connect(dest) as backup:c.backup(backup)
        migration=AlembicConfig();migration.set_main_option('script_location',str(Path(__file__).resolve().parents[4]/'acra_batch_migrations'))
        migration.set_main_option('sqlalchemy.url','sqlite:///'+self.path.resolve().as_posix())
        command.upgrade(migration,target)
        with self.connect() as c:revision=c.execute('SELECT version_num FROM alembic_version').fetchone()[0]
        return {'revision':revision,'network_requests':0}

    def datasets(self):
        with self.connect() as c:return [dict(r) for r in c.execute('SELECT * FROM datasets ORDER BY priority,shard')]

    def dataset(self,shard):
        with self.connect() as c:r=c.execute("SELECT * FROM datasets WHERE shard=? OR dataset_id=? ORDER BY status='retired',status='not_in_latest_catalog',last_checked_at DESC LIMIT 1",(shard,shard)).fetchone()
        if not r:raise ValueError('unknown_shard')
        return dict(r)

    def import_catalog(self,items,*,source,synthetic=False):
        if source not in {'official_api','official_page','legacy_verified'}:raise ValueError('catalog_source')
        if not 1<=len(items)<=100:raise ValueError('catalog_limit')
        seen=set();shards=set()
        for row in items:
            if (not re.fullmatch(r'd_[a-f0-9]{32}',row['dataset_id']) or not re.fullmatch(r'[A-Z]|Others',row['shard'])
                or row['name']!=f"ACRA Information on Corporate Entities ('{row['shard']}')"
                or row['dataset_id'] in seen or row['shard'] in shards):raise ValueError('catalog_scope')
            seen.add(row['dataset_id']);shards.add(row['shard'])
            if row.get('source_version'):
                try:
                    parsed=datetime.fromisoformat(row['source_version'].replace('Z','+00:00'))
                    if parsed.tzinfo is None:raise ValueError
                except (ValueError,TypeError):raise ValueError('source_version_format') from None
        with self.connect(write=True) as c:
            for row in items:
                previous=c.execute('SELECT * FROM datasets WHERE dataset_id=?',(row['dataset_id'],)).fetchone()
                version=normalize_version(row.get('source_version'));changed=bool(previous and previous['source_version']!=version)
                if previous:
                    if changed and previous['schema_json']:
                        c.execute('INSERT OR IGNORE INTO schema_history VALUES(?,?,?,?,?,?)',
                            (str(uuid4()),row['dataset_id'],previous['source_version'],previous['schema_hash'],previous['schema_json'],now()))
                    status='needs_schema_check' if changed else ('schema_checked' if previous['schema_json'] else 'needs_schema_check')
                    c.execute('UPDATE datasets SET source_version=?,last_modified=?,status=?,schema_json=?,schema_hash=?,origin=?,last_checked_at=? WHERE dataset_id=?',
                        (version,version,status,None if changed else previous['schema_json'],
                         None if changed else previous['schema_hash'],source,now(),row['dataset_id']))
                else:
                    c.execute("UPDATE datasets SET status='retired' WHERE shard=?",(row['shard'],))
                    c.execute('INSERT INTO datasets(dataset_id,shard,name,source_version,last_modified,status,origin,synthetic,last_checked_at) VALUES(?,?,?,?,?,?,?,?,?)',
                        (row['dataset_id'],row['shard'],row['name'],version,version,'needs_schema_check',source,int(synthetic),now()))
        return {'discovered':len(items),'network_requests':0,'downloads_started':0}

    def discover(self,payload,*,synthetic=False):
        try:
            data=payload['data'];collection=data['collectionMetadata']
            if str(collection['collectionId'])!='2' or collection['name']!='ACRA Information on Corporate Entities':raise ValueError
            items=[]
            for row in data['datasetMetadata']:
                m=re.fullmatch(r"ACRA Information on Corporate Entities \('([A-Z]|Others)'\)",row['name'])
                if not m or row['format'].casefold()!='csv':raise ValueError
                version=datetime.fromisoformat(row['lastUpdatedAt'].replace('Z','+00:00')).isoformat()
                items.append(dict(dataset_id=row['datasetId'],shard=m[1],name=row['name'],source_version=version))
        except (KeyError,ValueError,TypeError):raise ValueError('collection_scope') from None
        result=self.import_catalog(items,source='official_api',synthetic=synthetic)
        with self.connect(write=True) as c:
            ids={r['dataset_id'] for r in items}
            for old in c.execute('SELECT dataset_id FROM datasets').fetchall():
                if old[0] not in ids:c.execute("UPDATE datasets SET status='not_in_latest_catalog' WHERE dataset_id=?",(old[0],))
        return result

    def set_dataset(self,shard,*,enabled: bool,priority: int):
        row=self.dataset(shard)
        if type(enabled) is not bool or not 0<=priority<=100:raise ValueError('dataset_setting')
        with self.connect(write=True) as c:c.execute('UPDATE datasets SET enabled=?,priority=? WHERE dataset_id=?',(int(enabled),priority,row['dataset_id']))

    def jobs(self):
        with self.connect() as c:return [dict(r) for r in c.execute('SELECT * FROM jobs ORDER BY id')]

    def job(self,identity):
        with self.connect() as c:r=c.execute('SELECT * FROM jobs WHERE id=?',(identity,)).fetchone()
        if not r:raise ValueError('job_not_found')
        return dict(r)

    def save_tasks(self,plan):
        with self.connect(write=True) as c:
            for task in plan['tasks']:
                c.execute('INSERT OR IGNORE INTO jobs(id,scope_key,dataset_id,plan_json,status) VALUES(?,?,?,?,?)',
                    (task['id'],task['scope_key'],task['dataset_id'],encoded(task),
                     'skip_unchanged' if task['status']=='skip_unchanged' else 'planned'))

    def set_job(self,identity,**fields):
        allowed={'status','resolved_version','schema_json','statistics_json','generation_status','initiated_at',
                 'last_attempt_at','last_success_at','error_code','grant_id','lease_token','lease_expires_at'}
        if not fields or set(fields)-allowed:raise ValueError('job_update')
        with self.connect(write=True) as c:c.execute('UPDATE jobs SET '+','.join(k+'=?' for k in fields)+' WHERE id=?',(*fields.values(),identity))

    def links(self):
        with self.connect() as c:return [dict(r) for r in c.execute('SELECT * FROM industry_links')]

    def changes(self):
        with self.connect() as c:return [dict(r) for r in c.execute('SELECT * FROM changes')]

    def calls(self):
        with self.connect() as c:return [dict(r) for r in c.execute('SELECT * FROM calls ORDER BY started_at,id')]


def hash_task_scope(tasks,*,include_discovery=False):
    keys=['id','scope_key','dataset_id','code','side','entity_type','active_only','source_version',
          'ssic_version','rule_version','max_download_bytes','max_records','maximum_polls','body','columns','source_url','shard']
    return signature({'tasks':[{k:t[k] for k in keys} for t in sorted(tasks,key=lambda t:t['id'])], 'include_discovery':include_discovery})


def plan_batch(store: BatchStore,config: BatchConfig,*,shards,codes,sides,max_tasks,request_budget,ssic_version=None,include_discovery=False):
    """Explicit cartesian selections only; deterministic IDs reuse Task5's helper."""
    version=ssic_version or config.ssic_version;mapping=rules(config,version)
    if (not shards or not codes or not sides or set(sides)-{'primary','secondary'}
        or set(codes)-set(mapping) or len(shards)!=len(set(shards)) or len(codes)!=len(set(codes)) or len(sides)!=len(set(sides))):raise ValueError('explicit_selection_required')
    if len(shards)*len(codes)*len(sides)>min(max_tasks,config.max_tasks):raise ValueError('task_limit')
    if not 1<=request_budget<=config.max_requests:raise ValueError('request_budget')
    tasks=[];jobs=store.jobs()
    for shard in sorted(shards):
        dataset=store.dataset(shard)
        for code in sorted(codes):
            for side in sorted(sides):
                scope=dict(dataset_id=dataset['dataset_id'],code=code,side=side,entity_type=config.entity_type,
                    active_only=config.active_only,source_version=dataset['source_version'],ssic_version=version,
                    rule_version=config.rule_version,max_download_bytes=config.max_download_bytes,max_records=config.max_records_per_task)
                key=signature(scope);status='ready_for_authorization' if dataset['schema_json'] else 'needs_metadata'
                if not dataset['enabled']:status='disabled'
                if dataset['status']=='not_in_latest_catalog':status='catalog_absent'
                prior=next((j for j in jobs if j['scope_key']==key),None)
                if prior:status='skip_unchanged' if prior['status']=='completed' else prior['status']
                else:
                    acquired=any(j['status']=='completed' and json.loads(j['plan_json'])['dataset_id']==scope['dataset_id']
                        and json.loads(j['plan_json'])['code']==code and json.loads(j['plan_json'])['side']==side
                        and j['resolved_version']==scope['source_version'] and scope['source_version'] is not None for j in jobs)
                    if acquired:status='skip_unchanged'
                body=download_body(side=side,code=code)
                tasks.append(dict(**scope,id=stable_id('acra',key),scope_key=key,shard=shard,
                    body=body,columns=dict(CANDIDATE_COLUMNS),priority=dataset['priority'],industry_priority=mapping[code].priority,
                    estimated_requests=4+config.max_polls_per_task,maximum_polls=config.max_polls_per_task,status=status,
                    executable=False,execution_blockers=['new_explicit_authorization_required']+(['per_shard_metadata_required'] if not dataset['schema_json'] else []),
                    source_url=f"https://data.gov.sg/datasets/{dataset['dataset_id']}/view",license_url='https://data.gov.sg/open-data-licence'))
    required=int(include_discovery)+sum(t['estimated_requests'] for t in tasks if t['status'] not in {'skip_unchanged','disabled','catalog_absent'})
    return dict(network_requests=0,mode='dry_run',tasks=tasks,scope_hash=hash_task_scope(tasks,include_discovery=include_discovery),maximum_requests=request_budget,
        estimated_requests=required,within_budget=required<=request_budget,all_country_shards_selected=False,
        automatic_download=False,estimated_cost_usd='0')


def runtime_config(legacy,batch_config,task):
    values=legacy.model_dump(mode='python')
    values['datasets']=[Dataset(dataset_id=task['dataset_id'],shard=task['shard'],page_url=task['source_url']).model_dump()]
    values['ssic_version']=task['ssic_version'];values['pilot']['shard']=task['shard'];values['pilot']['code']=task['code']
    values['ssic']['versions'][task['ssic_version']]= {k:v.model_dump() for k,v in rules(batch_config,task['ssic_version']).items()}
    return type(legacy).model_validate(values)


class RegisteredCodeService(ACRAService):
    """Declared SSIC and business text are distinct evidence; never human proof."""
    def __init__(self,*args,batch_config,**kwargs):
        super().__init__(*args,**kwargs);self.batch_config=batch_config

    def _assessment(self,record):
        mapping=rules(self.batch_config,record.ssic_version);matches=[]
        for side in ('primary','secondary'):
            code=getattr(record,side+'_ssic_code');rule=mapping.get(code)
            if rule:
                evidence=review_summary(code,getattr(record,side+'_ssic_description'),self.batch_config,side=side,version=record.ssic_version)
                matches.append(dict(side=side,code=code,industry=rule.industry,priority=rule.priority,role=rule.role,
                    status=rule.status,confidence=evidence['code_confidence'],description_status=evidence['description_status'],limitation=rule.limitation))
        return dict(status=matches[0]['status'] if matches else 'not_target',matches=matches,conflicts=[],
            rule_version=self.batch_config.rule_version,ssic_version=record.ssic_version,
            production_confirmation='unknown',factory_confirmation='unknown',independent_industry_confirmation='unknown',requires_review=bool(matches))


def ingest_pinned_csv(engine,legacy,batch_config,task,content,observed_at,rights,scope,usage,*,evidence,synthetic=False):
    """One candidate transaction after strict validation of all bytes and rows."""
    from .adapter import ACRAAdapter, ACRAError
    from .models import DatasetSchema
    from .pinned_csv import CsvRejected, validate_rows

    if evidence['csv_sha256'] != sha256(content).hexdigest() or evidence['file_bytes'] != len(content):
        raise CsvRejected('csv_evidence_mismatch', 'evidence')
    rows = validate_rows(content, scope['columns'], task['max_download_bytes'], task['max_records'],
                         media=evidence['content_type'], encoding=evidence['content_encoding'])
    config=runtime_config(legacy,batch_config,task)
    release=datetime.fromisoformat(task['source_version'])
    schema=DatasetSchema(dataset_id=task['dataset_id'],name='C',release_at=release,columns=task['columns'])
    payload={'success':True,'result':{'resource_id':task['dataset_id'],
        'fields':[{'id':name} for name in scope['columns']],'records':rows,'total':len(rows)}}
    try:
        records,stats=ACRAAdapter(config,synthetic=synthetic).parse_page(payload,schema,
            observed_at=observed_at,side=task['side'],code=task['code'],limit=task['max_records'],offset=0)
    except ACRAError:
        raise CsvRejected('invalid_registry_row', 'registry_adapter') from None
    if len(records)!=len(rows) or stats['invalid'] or stats['inactive_excluded']:
        raise CsvRejected('invalid_registry_row', 'registry_adapter')
    snapshot=scope['pinned_snapshot']
    source_receipt=dict(provider='sg_acra',dataset_id=task['dataset_id'],source_url=scope['source_page'],
        attribution='ACRA / data.gov.sg',licence_url=rights.grant.license_url,retention_until=scope['retention_until'],
        snapshot_id=snapshot['snapshot_id'],scope_sha256=snapshot['scope_sha256'],
        owner_scope_sha256=evidence['owner_scope_sha256'],worker_scope_sha256=evidence['worker_scope_sha256'],
        binding_sha256=evidence['binding_sha256'],file_response=evidence,
        csv_sha256=evidence['csv_sha256'],file_bytes=evidence['file_bytes'],observed_at=observed_at.isoformat(),
        official_last_updated_at=snapshot['timestamps']['lastUpdatedAt'],fields=snapshot['fields'],filters=scope['filters'],
        execution_id=scope['execution_id'],usage_ledger_ids=usage,synthetic=synthetic)
    source_receipt['receipt_id']=signature(source_receipt)
    inserted=0
    with Session(engine) as session,session.begin():
        service=RegisteredCodeService(session,config,batch_config=batch_config,allow_synthetic=synthetic)
        for record in records:
            result=service.stage(record,rights.grant,run_id=None,observation_rights=rights,source_receipt=source_receipt)
            inserted+=int(not result['duplicate'])
    return dict(csv_records=len(records),sample_truncated=False,invalid_records=0,unique_uen=len(rows),
                new_candidates=inserted,new_reviews=inserted,csv_sha256=source_receipt['csv_sha256'],source_receipt=source_receipt)


def ingest_csv(store,engine,legacy,batch_config,task,content,*,observed_at,synthetic=False,live_company_only=False,observation_rights=None):
    """Validate in memory, then UEN stage + immutable associations/change history.

    Separate DB commits are recoverable: stage first, journal idempotently second;
    a crash before journaling requires a newly budgeted file fetch, not new entities.
    """
    config=runtime_config(legacy,batch_config,task)
    if synthetic:
        from ...config import load_config
        production=Path(load_config(batch_config._root).app.database_url.removeprefix('sqlite:///')).resolve()
        if Path(engine.url.database).resolve()==production or store.path.resolve()==Path(batch_config.database).resolve():raise ValueError('synthetic_formal_database_forbidden')
    # Collect valid inactive corporate rows for status-change evidence, while
    # the original stage gate still excludes them from active candidate import.
    import csv,io,itertools
    if len(content)>task['max_download_bytes']:raise ValueError('byte_limit')
    try:
        reader=csv.DictReader(io.StringIO(content.decode('utf-8-sig'),newline=''))
        if len(reader.fieldnames or [])!=9 or set(reader.fieldnames)!=set(task.get('columns',CANDIDATE_COLUMNS).values()):raise ValueError('unsafe_projection')
        raw_rows=list(itertools.islice(reader,task['max_records']))
    except (UnicodeError,csv.Error):raise ValueError('invalid_csv') from None
    statuses={row.get(task.get('columns',CANDIDATE_COLUMNS)['registration_status']) for row in raw_rows[:task['max_records']]}
    parse_config=config.model_copy(update={'active_statuses':config.active_statuses+[s for s in statuses if s]})
    records,stats=parse_projected_csv(content,parse_config,observed_at=observed_at,
        source_release_at=datetime.fromisoformat(task['source_version']) if task['source_version'] else None,
        synthetic=synthetic,dataset_id=task['dataset_id'],side=task['side'],code=task['code'],
        columns=task.get('columns',CANDIDATE_COLUMNS),max_records=task['max_records'],live_company_only=live_company_only)
    from .adapter import valid_uen
    uen_column=task.get('columns',CANDIDATE_COLUMNS)['uen']
    valid_ids=[row.get(uen_column) for row in raw_rows if valid_uen(row.get(uen_column) or '')]
    result=dict(csv_records=stats['sample_rows'],sample_truncated=stats['sample_truncated'],valid_uen=len(valid_ids),
        unique_uen=len(set(valid_ids)),invalid_records=stats['invalid'],unknown_status_records=stats['inactive_excluded'],active_candidates=0,inactive_records=0,
        new_candidates=0,updated_candidates=0,reobserved=0,status_changes=0,industry_changes=0,
        same_source_duplicates=0,cross_rule_duplicates=0,new_reviews=0,production_confirmed=0,sales_eligible=0,
        contacts_observed=0,synthetic=synthetic,primary_matches=len(records) if task['side']=='primary' else 0,
        secondary_matches=len(records) if task['side']=='secondary' else 0,industry_confirmed=0,needs_review=0,
        contact_statistics_scope='registry publication only; independent contacts are evaluated in Task4')
    result['primary_matches']=sum(r.primary_ssic_code==task['code'] for r in records)
    result['secondary_matches']=sum(r.secondary_ssic_code==task['code'] for r in records)
    if live_company_only:
        result['csv_sha256']=sha256(content).hexdigest()
    # Freeze identity/association knowledge before processing this file. Repeated
    # rows within a file must not turn a newly observed UEN into a prior UEN.
    identifiers={r.registration_number for r in records};old_core={};old_links={};old_dtos={}
    with Session(engine) as session:
        for old in session.scalars(select(ACRACandidate).where(ACRACandidate.uen.in_(identifiers))):
            old_core[old.uen]=json.loads(old.dto_json)
    with store.connect() as connection:
        for uen in identifiers:
            state=connection.execute('SELECT dto_json FROM record_states WHERE uen=?',(uen,)).fetchone()
            if state:old_dtos[uen]=json.loads(state[0])
            elif uen in old_core:old_dtos[uen]=old_core[uen]
            old_links[uen]=[dict(row) for row in connection.execute('SELECT * FROM industry_links WHERE uen=?',(uen,))]
    known=set(old_dtos)|set(old_core);mapped=rules(batch_config,task['ssic_version'])
    old_plans={j['id']:json.loads(j['plan_json']) for j in store.jobs()}
    result.update(new_uen=len(identifiers-known),existing_uen_associations=len(identifiers&known),
        cross_shard_duplicates=0,cross_industry_duplicates=0,multi_industry_uen=0,
        description_missing=0,description_lexical_mismatches=0,description_conflicts=None,
        legacy_scope_unresolved_uen=0,identity_statistics_scope='distinct validated UEN; known before this file',
        description_statistics_scope='queried registration text specificity, not independently proven conflicts')
    for uen in identifiers:
        previous=old_dtos.get(uen,{})
        result['cross_shard_duplicates']+=int(uen in known and (previous.get('dataset_id') not in {None,task['dataset_id']}
            or any(link['dataset_id']!=task['dataset_id'] for link in old_links[uen])))
        codes={previous.get('primary_ssic_code'),previous.get('secondary_ssic_code')}&set(mapped)
        codes|={link['code'] for link in old_links[uen]}
        result['cross_industry_duplicates']+=int(uen in known and bool(codes-{task['code']}))
        result['legacy_scope_unresolved_uen']+=int(uen in old_core and not old_links[uen])
    # Journal-linked rules can be compared even when a code association was
    # first learned from the other SSIC field in the same nine-column row.
    result['cross_rule_duplicates']=sum(any(link['job_id'] in old_plans and
        (old_plans[link['job_id']]['side'],old_plans[link['job_id']]['code'],old_plans[link['job_id']]['rule_version'])
        !=(task['side'],task['code'],task['rule_version']) for link in old_links[uen]) for uen in identifiers)
    result['multi_industry_uen']=sum(len({r.primary_ssic_code,r.secondary_ssic_code}&set(mapped))>1
        for r in {r.registration_number:r for r in records}.values())
    affected_candidates=set()
    for record in records:
        dto=record.model_dump(mode='json');uen=record.registration_number
        fields=['raw_company_name','registration_status','primary_ssic_code','secondary_ssic_code','primary_ssic_description','secondary_ssic_description']
        with store.connect() as c:
            previous=c.execute('SELECT * FROM record_states WHERE uen=?',(uen,)).fetchone()
            if not previous:
                with Session(engine) as central:
                    existing=central.scalar(select(ACRACandidate).where(ACRACandidate.uen==uen))
                    if existing:
                        snapshot=ACRAEnterprise.model_validate_json(existing.dto_json)
                        previous=dict(source_version=snapshot.source_version,observed_at=snapshot.last_observed_at.isoformat(),dto_json=existing.dto_json)
            old=json.loads(previous['dto_json']) if previous else None
            changed=[field for field in fields if old and old.get(field)!=dto.get(field)]
            fresh=not previous or not previous['source_version'] or bool(record.source_version
                and datetime.fromisoformat(record.source_version)>=datetime.fromisoformat(previous['source_version'])
                and observed_at>=datetime.fromisoformat(previous['observed_at']))
            if not fresh:changed=[]
            prior_link=c.execute('SELECT 1 FROM industry_links WHERE uen=? AND dataset_id=? AND side=? AND code=? AND source_version=? AND rule_version=?',
                (uen,task['dataset_id'],task['side'],task['code'],task['source_version'] or 'unknown',task['rule_version'])).fetchone()
        active=record.registration_status.casefold() in {s.casefold() for s in config.active_statuses}
        result['active_candidates' if active else 'inactive_records']+=1
        result['same_source_duplicates']+=bool(prior_link)
        explanation=review_summary(task['code'],getattr(record,task['side']+'_ssic_description'),batch_config,
            side=task['side'],version=task['ssic_version'])
        result['description_missing']+=int(explanation['description_status']=='missing')
        result['description_lexical_mismatches']+=int(explanation['description_status']=='business_text_specificity_unconfirmed')
        result['status_changes']+=int('registration_status' in changed)
        result['industry_changes']+=int(any(f.endswith('_code') for f in changed))
        candidate_id=None
        with Session(engine) as session,session.begin():
            existing=session.scalar(select(ACRACandidate).where(ACRACandidate.uen==uen))
            candidate_id=existing.id if existing else None
            if active:
                grant=observation_rights.grant if observation_rights else rights_for(config,record.dataset_id)
                outcome=RegisteredCodeService(session,config,batch_config=batch_config,allow_synthetic=synthetic).stage(
                    record,grant,run_id=None, observation_rights=observation_rights)
                candidate_id=outcome['candidate_id']
                result['new_candidates']+=int(not outcome['duplicate']);result['new_reviews']+=int(not outcome['duplicate'])
                result['updated_candidates']+=int(outcome['duplicate'] and bool(changed))
                result['reobserved']+=int(outcome['duplicate'] and not changed)
            if existing and changed and observation_rights is None:
                fingerprint=signature([uen,record.source_version,changed,dto])
                reason='acra_registration_change_'+fingerprint
                found=session.scalar(select(ReviewItem).where(ReviewItem.source_provider=='sg_acra',ReviewItem.source_record_id==uen,
                    ReviewItem.reason==reason,ReviewItem.evidence_json==encoded({'candidate_id':candidate_id,'change_fingerprint':fingerprint,'changed_fields':changed})))
                if not found:
                    session.add(ReviewItem(source_provider='sg_acra',source_record_id=uen,reason=reason,
                        evidence_json=encoded({'candidate_id':candidate_id,'change_fingerprint':fingerprint,'changed_fields':changed})))
                    session.add(ACRAAction(candidate_id=candidate_id,action='registration_change_detected',actor='system',
                        reason='New official registration observation requires fresh review',evidence_url=task['source_url'],
                        before_json=encoded({'status':existing.status}),after_json=encoded({'status':'needs_recheck','changed_fields':changed,
                            'registration_status':record.registration_status,'source_version':record.source_version}),
                        created_at=now()))
                    existing.status='needs_recheck'
                    result['new_reviews']+=1
            if candidate_id:affected_candidates.add(candidate_id)
        with store.connect(write=True) as c:
            for side in ('primary','secondary'):
                declared=getattr(record,side+'_ssic_code')
                if declared not in mapped:continue
                assessment=review_summary(declared,getattr(record,side+'_ssic_description'),batch_config,side=side,version=task['ssic_version'])
                assessment.update(evidence_basis='returned_registration_field',query_side=task['side'],query_code=task['code'])
                c.execute('INSERT OR IGNORE INTO industry_links VALUES(?,?,?,?,?,?,?,?,?,?,?)',(str(uuid4()),uen,candidate_id,
                    task['dataset_id'],side,declared,task['source_version'] or 'unknown',task['rule_version'],task['id'],encoded(assessment),observed_at.isoformat()))
            # Same registration row observed through distinct queries keeps a
            # distinct task journal; replaying the same task stays idempotent.
            fingerprint=signature([uen,task['id'],task['dataset_id'],record.source_version,{f:dto.get(f) for f in fields}])
            legacy_fingerprint=signature([uen,task['dataset_id'],record.source_version,{f:dto.get(f) for f in fields}])
            historical=c.execute('SELECT job_id FROM changes WHERE fingerprint=?',(legacy_fingerprint,)).fetchone()
            if not historical or historical[0]!=task['id']:
                c.execute('INSERT OR IGNORE INTO changes VALUES(?,?,?,?,?,?,?,?,?,?)',(str(uuid4()),fingerprint,uen,task['id'],task['dataset_id'],record.source_version,
                    observed_at.isoformat(),encoded(changed),encoded(dto),int(synthetic)))
            if fresh:c.execute('INSERT OR REPLACE INTO record_states VALUES(?,?,?,?,?)',(uen,record.source_version,observed_at.isoformat(),encoded(dto),'needs_review' if changed else 'registry_observed'))
    # Human confirmation is independent of candidate admission. Count distinct
    # candidates and reuse Task4's actual sales export gate rather than a fixed 0.
    with Session(engine) as session:
        companies=set()
        for identity in affected_candidates:
            current=session.get(ACRACandidate,identity)
            if not current:continue
            result['needs_review']+=int(current.status!='approved' or current.industry_confirmation!='confirmed' or current.production_confirmation!='confirmed')
            if current.status!='needs_recheck':
                result['industry_confirmed']+=int(current.industry_confirmation=='confirmed')
                result['production_confirmed']+=int(current.production_confirmation=='confirmed')
            if current.company_id:companies.add(current.company_id)
        if companies:
            from ...enrichment.service import EnrichmentService
            result['sales_eligible']=len({r['company_id'] for r in EnrichmentService(session).sales_rows()} & companies)
    result['human_review_statistics_scope']='distinct candidates in processed sample; pending rechecks excluded from current confirmations'
    return result
