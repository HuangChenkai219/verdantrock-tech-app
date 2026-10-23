"""Explicit synthetic storage inside existing isolated source partitions.

Not a central-import bypass: these rows never enter Company/ACRA/OSM business
tables, exports, EvidenceManager or Sales. No renderer upload/write API exists.
One source partition owns each batch transaction, its receipt and audit. Worker
uses a durable intent and original receipt to bridge its separate authority.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sqlite3

from ..b2b_sources.models import RightsGrant
from .contracts import LeadView, fingerprint, stable_id
from .provider_protocol import ProviderBatch

PARTITIONS={'overture':'leads.sqlite3','osm':'osm_leads.sqlite3'}
SCHEMA=[
    'CREATE TABLE test_ingress_meta(version INTEGER NOT NULL, bound_path TEXT NOT NULL)',
    'CREATE TABLE test_ingress_grants(provider TEXT PRIMARY KEY, grant_json TEXT NOT NULL, geometry_storage INTEGER NOT NULL CHECK(geometry_storage IN (0,1)))',
    'CREATE TABLE test_ingress_entities(id TEXT PRIMARY KEY, country TEXT NOT NULL, legal_json TEXT, normalized_name TEXT NOT NULL)',
    'CREATE TABLE test_ingress_locations(id TEXT PRIMARY KEY, entity_id TEXT NOT NULL REFERENCES test_ingress_entities(id), data_json TEXT NOT NULL)',
    'CREATE TABLE test_ingress_observations(id TEXT PRIMARY KEY, provider TEXT NOT NULL, source_id TEXT NOT NULL, version TEXT NOT NULL, content_hash TEXT NOT NULL, record_json TEXT NOT NULL, grant_json TEXT NOT NULL, UNIQUE(provider,source_id,version))',
    'CREATE TABLE test_ingress_candidates(id TEXT PRIMARY KEY, observation_id TEXT NOT NULL REFERENCES test_ingress_observations(id), entity_id TEXT NOT NULL REFERENCES test_ingress_entities(id), location_id TEXT NOT NULL REFERENCES test_ingress_locations(id), status TEXT NOT NULL)',
    'CREATE TABLE test_ingress_batches(id TEXT PRIMARY KEY, content_hash TEXT NOT NULL)',
    'CREATE TABLE test_ingress_receipts(execution_id TEXT PRIMARY KEY, batch_id TEXT NOT NULL REFERENCES test_ingress_batches(id), receipt_json TEXT NOT NULL)',
    'CREATE TABLE test_ingress_links(batch_id TEXT NOT NULL REFERENCES test_ingress_batches(id), observation_id TEXT NOT NULL REFERENCES test_ingress_observations(id), candidate_id TEXT NOT NULL REFERENCES test_ingress_candidates(id), PRIMARY KEY(batch_id,observation_id))',
    'CREATE TABLE test_ingress_audit(execution_id TEXT PRIMARY KEY REFERENCES test_ingress_receipts(execution_id), actor TEXT NOT NULL, created_at TEXT NOT NULL, receipt_hash TEXT NOT NULL)',
]


class IngressError(ValueError):
    pass


def encode(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'))


class TestIngress:
    __test__=False

    @classmethod
    def initialize(cls,root,grants,*,geometry_storage=False):
        """Trusted setup only; no automatic startup migrations, no overwrite."""
        root=Path(root).resolve();cls._paths(root)
        if set(grants)!=set(PARTITIONS):raise IngressError('rights_required')
        # Preflight BOTH databases before changing either. Each migration is
        # transactional; partial setup is unavailable, never repaired silently.
        for filename in PARTITIONS.values():
            with cls._open(root/filename) as con:
                if con.execute("SELECT 1 FROM sqlite_master WHERE name LIKE 'test_ingress_%'").fetchone():
                    raise IngressError('already_initialized')
        for provider,filename in PARTITIONS.items():
            grant=RightsGrant.model_validate(grants[provider]);cls._rights(grant,provider,grant.dataset_id,grant.countries[0])
            with cls._open(root/filename,True) as con:
                for statement in SCHEMA:con.execute(statement)
                con.execute('INSERT INTO test_ingress_meta VALUES(2,?)',(str(root/filename),))
                con.execute('INSERT INTO test_ingress_grants VALUES(?,?,?)',(provider,grant.model_dump_json(),int(geometry_storage is True)))
        return cls(root)

    @staticmethod
    def _paths(root):
        from ..worker.store import protect
        for filename in PARTITIONS.values():
            path=root/filename;protect(path)
            if not path.is_file() or path.is_symlink() or path.resolve().parent!=root or path.stat().st_nlink!=1:
                raise IngressError('isolated_target_required')

    @staticmethod
    @contextmanager
    def _open(path,write=False):
        con=sqlite3.connect(path.as_uri()+('?mode=rw' if write else '?mode=ro'),uri=True,timeout=10)
        con.row_factory=sqlite3.Row;con.execute('PRAGMA foreign_keys=ON')
        try:
            if write:con.execute('BEGIN IMMEDIATE')
            else:con.execute('PRAGMA query_only=ON')
            yield con
            if write:con.commit()
        except BaseException:
            if write:con.rollback()
            raise
        finally:con.close()

    def __init__(self,root):
        self.root=Path(root).resolve();self._paths(self.root)
        for filename in PARTITIONS.values():
            with self._open(self.root/filename) as con:self._schema(con,self.root/filename)

    @staticmethod
    def _schema(con,path):
        try:
            rows=con.execute('SELECT version,bound_path FROM test_ingress_meta').fetchall()
            if len(rows)!=1 or tuple(rows[0])!=(2,str(path)):raise IngressError('schema_or_path_mismatch')
            for statement in SCHEMA:
                table=statement.split()[2].split('(')[0]
                if not con.execute('SELECT 1 FROM sqlite_master WHERE type=? AND name=?',('table',table)).fetchone():raise IngressError('schema_missing')
        except sqlite3.DatabaseError:raise IngressError('schema_invalid') from None

    @staticmethod
    def _rights(grant,provider,version,country):
        now=datetime.now(timezone.utc)
        if (grant.provider_id!=provider or grant.product_id!='synthetic-source-review' or grant.dataset_id!=version
                or country not in grant.countries or 'place' not in grant.identity_kinds
                or grant.retention!='permitted' or grant.commercial_internal!='permitted'
                or grant.crm_storage!='denied' or grant.csv_export!='denied' or grant.b2b_prospecting!='denied'
                or grant.reviewed_at>now or not grant.expires_at or grant.expires_at<=now):
            raise IngressError('test_storage_rights_denied')

    def _path(self,provider):
        if provider not in PARTITIONS:raise IngressError('provider_not_admitted')
        self._paths(self.root)
        return self.root/PARTITIONS[provider]

    def receipt(self,provider,execution_id):
        path=self._path(provider)
        with self._open(path) as con:
            self._schema(con,path)
            row=con.execute('SELECT receipt_json FROM test_ingress_receipts WHERE execution_id=?',(execution_id,)).fetchone()
            return json.loads(row[0]) if row else None

    def persist(self,batch,*,execution_id,plan_id,actor,countries,resuming_intent=False,guard=None,failpoint=None):
        batch=ProviderBatch.model_validate(batch.model_dump())
        if batch.strategy=='approved_osm_package':raise IngressError('test_partition_or_field_denied')
        path=self._path(batch.provider)
        if not execution_id or not plan_id or not actor or len(batch.records)>1000:raise IngressError('invalid_input')
        for row in batch.records:
            if row.provider!=batch.provider or row.country_code not in countries:raise IngressError('country_or_provider_denied')
            if (not row.synthetic or row.rights.storage_partition!=('odbl' if batch.provider=='osm' else 'overture')
                    or set(row.fields)-{'company_name','address','description'} or any(len(v)>2000 for v in row.fields.values())
                    or not row.source_record_id or len(row.source_record_id)>200):raise IngressError('test_partition_or_field_denied')
            if row.geometry:
                xy=row.geometry.get('coordinates',[])
                if (row.geometry.get('type')!='Point' or len(xy)!=2 or not all(type(v) in (int,float) and math.isfinite(v) for v in xy)
                        or not -180<=xy[0]<=180 or not -90<=xy[1]<=90):raise IngressError('invalid_coordinates')
        content=batch.model_dump(mode='json');digest=fingerprint(content)
        batch_id=stable_id('test-ingress-batch',batch.provider,str(batch.query_id),digest)
        with self._open(path,True) as con:
            self._schema(con,path)
            permission=con.execute('SELECT grant_json,geometry_storage FROM test_ingress_grants WHERE provider=?',(batch.provider,)).fetchone()
            grant=RightsGrant.model_validate_json(permission['grant_json'])
            for row in batch.records:
                self._rights(grant,row.provider,row.source_version,row.country_code)
                if row.geometry and permission['geometry_storage']!=1:raise IngressError('geometry_storage_rights_denied')
                fields={'industry_category' if k=='description' else k for k in row.fields}
                if not fields<=set(grant.fields):raise IngressError('test_storage_field_rights_denied')
            old=con.execute('SELECT receipt_json FROM test_ingress_receipts WHERE execution_id=?',(execution_id,)).fetchone()
            if old:
                result=json.loads(old[0])
                if result['content_hash']!=digest or result['plan_id']!=plan_id:raise IngressError('batch_conflict')
                return result
            if resuming_intent:raise IngressError('reconciliation_required')
            if guard:guard()
            con.execute('INSERT OR IGNORE INTO test_ingress_batches VALUES(?,?)',(batch_id,digest))
            counts=dict(imported=0,duplicate=0,skipped=batch.rejected,pending_review=0,rejected=0)
            leads=[]
            for row in batch.records:
                raw=row.model_dump(mode='json');h=fingerprint(raw)
                source=stable_id('test-source',row.provider,row.source_record_id)
                observation=stable_id('test-observation',source,row.source_version)
                existing=con.execute('SELECT content_hash FROM test_ingress_observations WHERE id=?',(observation,)).fetchone()
                legal=row.legal_identity.model_dump() if row.legal_identity else None
                # Legal identity is an independently asserted TEST identifier;
                # ODbL partition never shares entities with central test rows.
                entity=stable_id('test-entity',PARTITIONS[row.provider],row.country_code,
                    encode([legal['jurisdiction'],legal['number']]) if legal else source)
                location=stable_id('test-location',source)
                candidate=stable_id('test-candidate',source)
                if existing:
                    if existing[0]!=h:raise IngressError('source_version_conflict')
                    counts['duplicate']+=1
                else:
                    prior=con.execute('SELECT entity_id FROM test_ingress_candidates WHERE id=?',(candidate,)).fetchone()
                    if prior and prior[0]!=entity:raise IngressError('identity_changed_review_required')
                    con.execute('INSERT OR IGNORE INTO test_ingress_entities VALUES(?,?,?,?)',(entity,row.country_code,encode(legal) if legal else None,' '.join(row.fields.get('company_name','').casefold().split())))
                    con.execute('INSERT INTO test_ingress_locations VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET data_json=excluded.data_json',
                        (location,entity,encode(dict(address=row.fields.get('address'),geometry=row.geometry))))
                    con.execute('INSERT INTO test_ingress_observations VALUES(?,?,?,?,?,?,?)',
                        (observation,row.provider,row.source_record_id,row.source_version,h,encode(raw),grant.model_dump_json()))
                    con.execute('INSERT INTO test_ingress_candidates VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET observation_id=excluded.observation_id',
                        (candidate,observation,entity,location,'pending_test_review'))
                    counts['imported']+=1;counts['pending_review']+=1
                con.execute('INSERT OR IGNORE INTO test_ingress_links VALUES(?,?,?)',(batch_id,observation,candidate));leads.append(candidate)
                if failpoint:failpoint('after_record')
            if guard:guard()
            for row in batch.records:self._rights(grant,row.provider,row.source_version,row.country_code)
            result=dict(execution_id=execution_id,plan_id=plan_id,batch_id=batch_id,content_hash=digest,
                committed=True,ingested=True,business_ingested=False,synthetic=True,storage_scope='synthetic_test',
                partition='odbl' if batch.provider=='osm' else 'overture',counts=counts,lead_ids=leads,
                provider_counts=dict(scanned=batch.scanned,selected=len(batch.records),duplicates=batch.duplicates,rejected=batch.rejected),
                committed_at=datetime.now(timezone.utc).isoformat(),actor=actor)
            con.execute('INSERT INTO test_ingress_receipts VALUES(?,?,?)',(execution_id,batch_id,encode(result)))
            con.execute('INSERT INTO test_ingress_audit VALUES(?,?,?,?)',(execution_id,actor,result['committed_at'],fingerprint(result)))
            if failpoint:failpoint('before_commit')
        return result

    def views(self):
        result=[]
        for provider in PARTITIONS:
            path=self._path(provider)
            with self._open(path) as con:
                self._schema(con,path)
                grant=RightsGrant.model_validate_json(con.execute('SELECT grant_json FROM test_ingress_grants WHERE provider=?',(provider,)).fetchone()[0])
                for row in con.execute('SELECT c.*,o.record_json,o.grant_json FROM test_ingress_candidates c JOIN test_ingress_observations o ON c.observation_id=o.id ORDER BY c.id'):
                    from .provider_protocol import ProviderRecord
                    record=ProviderRecord.model_validate_json(row['record_json']);permitted=True
                    try:
                        self._rights(grant,provider,record.source_version,record.country_code)
                        original=RightsGrant.model_validate_json(row['grant_json']);self._rights(original,provider,record.source_version,record.country_code)
                    except IngressError:permitted=False
                    fields={k:v for k,v in record.fields.items() if permitted and provider!='osm' and k in grant.fields and k in original.fields}
                    batches=[json.loads(r[0]) for r in con.execute('SELECT r.receipt_json FROM test_ingress_receipts r JOIN test_ingress_links l ON l.batch_id=r.batch_id WHERE l.candidate_id=? ORDER BY r.execution_id',(row['id'],))]
                    persistence=dict(committed=True,business_ingested=False,partition='odbl' if provider=='osm' else 'overture',
                        location_id=row['location_id'],observation_id=row['observation_id'],batch_ids=sorted({b['batch_id'] for b in batches}),
                        execution_ids=[b['execution_id'] for b in batches],plan_ids=sorted({b['plan_id'] for b in batches}),
                        observed_at=record.observed_at.isoformat(),quality='not_assessed',duplicate_status='source_version_identity',
                        relationship='test_source_assertion_not_verified_business_relationship',rights_status='permitted_test_only' if permitted else 'blocked')
                    result.append(LeadView(id=row['id'],revision=fingerprint(dict(record=record.model_dump(mode='json'),grant=grant.model_dump(mode='json'))),
                        entity_id=row['entity_id'],kind='map_place',provider=provider,source_record_id=record.source_record_id,
                        source_version=record.source_version,country_code=record.country_code,region=record.region,
                        fields=fields,industries=[record.industry] if permitted and provider!='osm' and 'industry_category' in grant.fields and 'industry_category' in original.fields else [],geometry=None,
                        review_status=row['status'],confirmations=dict(existence='unknown',industry='unknown',production='unknown',sales='blocked_test_only'),
                        source_url=record.source_url,source_license=record.rights.source_license,attribution=record.rights.attribution,
                        permitted_destinations=['synthetic_test_review'] if permitted else [],synthetic=True,
                        storage_scope='synthetic_test',persistence=persistence))
        return result
