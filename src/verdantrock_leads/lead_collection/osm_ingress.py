"""Atomic receipts inside the existing separate ODbL store, not a second lead DB."""
from contextlib import closing,contextmanager
from pathlib import Path
from datetime import datetime,timezone
import json,sqlite3
from .contracts import fingerprint,stable_id
from .osm_package import SG_PBF_REVIEW,SG_REVIEW_TAGS,TAGS
from ..multi_source.odbl_store import ODbLStore
from ..worker.store import protect


class OsmIngress:
    @staticmethod
    def _profile(package,profile):
        if profile not in {'synthetic_test','isolated_odbl_business'}:raise ValueError('osm_storage_profile_denied')
        if (profile=='synthetic_test')!=(package.policy.source_kind=='synthetic_test'):raise ValueError('osm_synthetic_target_mismatch')

    @classmethod
    def initialize(cls,database,package,*,storage_profile):
        cls._profile(package,storage_profile)
        path=Path(database);protect(path)
        if path.is_symlink() or not path.is_file() or path.stat().st_nlink!=1:raise ValueError('osm_target_denied')
        with sqlite3.connect(path) as con:
            con.execute('BEGIN IMMEDIATE')
            tables={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if tables!={'alembic_version','osm_records','osm_assessments'} or con.execute('SELECT count(*) FROM osm_records').fetchone()[0]:
                raise ValueError('osm_new_empty_target_required')
            if con.execute('SELECT version_num FROM alembic_version').fetchone()[0]!='osm0001':raise ValueError('osm_schema_version')
            con.execute('CREATE TABLE osm_ingress_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
            con.executemany('INSERT INTO osm_ingress_meta VALUES(?,?)',[('path',str(path.resolve())),('profile',storage_profile),('schema','d10.2')])
            con.execute('CREATE TABLE osm_ingress_receipts(execution_id TEXT PRIMARY KEY,content_hash TEXT NOT NULL,receipt_json TEXT NOT NULL)')
            con.execute('CREATE TABLE osm_ingress_links(source_record_id TEXT PRIMARY KEY,source_version TEXT NOT NULL,content_hash TEXT NOT NULL,policy_hash TEXT NOT NULL,execution_id TEXT NOT NULL)')
            con.execute('CREATE TABLE osm_ingress_audit(execution_id TEXT PRIMARY KEY,actor TEXT NOT NULL,created_at TEXT NOT NULL,policy_hash TEXT NOT NULL,package_hash TEXT NOT NULL)')
            con.execute('CREATE TABLE osm_ingress_policies(policy_hash TEXT PRIMARY KEY,policy_json TEXT NOT NULL)')
        return cls(path,package)

    def __init__(self,database,package,query=None):
        self.database=Path(database).resolve();protect(self.database);self.package=package;self.query=query
        with self.connect() as con:meta=dict(con.execute('SELECT key,value FROM osm_ingress_meta'))
        if meta.get('path')!=str(self.database) or meta.get('schema')!='d10.2':raise ValueError('osm_target_binding_changed')
        self.profile=meta['profile'];self._profile(package,self.profile)

    @contextmanager
    def connect(self,write=False):
        protect(self.database)
        if self.database.is_symlink() or self.database.stat().st_nlink!=1:raise ValueError('osm_target_denied')
        con=sqlite3.connect(self.database.as_uri()+'?mode=rw',uri=True,timeout=15)
        try:
            if write:con.execute('BEGIN IMMEDIATE')
            else:con.execute('PRAGMA query_only=ON')
            yield con
            if write:con.commit()
        except BaseException:
            if write:con.rollback()
            raise
        finally:con.close()

    def receipt(self,provider,execution_id):
        if provider!='osm':return None
        return self.read_receipt(self.database,execution_id)

    @staticmethod
    def read_receipt(database,execution_id):
        path=Path(database);protect(path)
        if path.is_symlink() or not path.is_file() or path.stat().st_nlink!=1:raise ValueError('osm_target_denied')
        with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as con:
            meta=dict(con.execute('SELECT key,value FROM osm_ingress_meta'))
            if meta.get('path')!=str(path.resolve()) or meta.get('schema') not in {'d10.1','d10.2'}:raise ValueError('osm_target_binding_changed')
            r=con.execute('SELECT receipt_json FROM osm_ingress_receipts WHERE execution_id=?',(execution_id,)).fetchone()
        return json.loads(r[0]) if r else None

    @staticmethod
    def reviewed_policy_hash(database,candidate):
        """Resolve the grant bound to a committed object, never the newest grant."""
        path=Path(database);protect(path)
        if path.is_symlink() or not path.is_file() or path.stat().st_nlink!=1:return None
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as con:
            meta=dict(con.execute('SELECT key,value FROM osm_ingress_meta'))
            if meta.get('path')!=str(path.resolve()) or meta.get('schema')!='d10.2' or meta.get('profile')!='isolated_odbl_business':
                return None
            row=con.execute('''SELECT l.policy_hash,a.package_hash,r.receipt_json,p.policy_json
                FROM osm_ingress_links l
                JOIN osm_ingress_audit a ON a.execution_id=l.execution_id AND a.policy_hash=l.policy_hash
                JOIN osm_ingress_receipts r ON r.execution_id=l.execution_id
                JOIN osm_ingress_policies p ON p.policy_hash=l.policy_hash
                WHERE l.source_record_id=? AND l.source_version=? AND l.content_hash=?''',
                (candidate.source_record_id,candidate.source_version,fingerprint(candidate.model_dump(mode='json')))).fetchone()
        if not row:return None
        policy,package,receipt,stored=row
        receipt=json.loads(receipt)
        if (package!=candidate.metadata.get('package_sha256') or fingerprint(json.loads(stored))!=policy
            or receipt.get('committed') is not True or receipt.get('synthetic') is not False
            or receipt.get('policy_hash')!=policy or receipt.get('package_sha256')!=package):
            return None
        return policy

    def persist(self,batch,*,execution_id,plan_id,actor,countries,guard=lambda:None,failpoint=lambda stage:None):
        if countries!=['SG']:raise ValueError('osm_country_denied')
        if not execution_id or not plan_id or not actor:raise ValueError('osm_operation_identity_required')
        self._profile(self.package,self.profile);self.package.verify(batch,self.query)
        digest=fingerprint(batch.model_dump(mode='json'))
        with self.connect(True) as con:
            old=con.execute('SELECT content_hash,receipt_json FROM osm_ingress_receipts WHERE execution_id=?',(execution_id,)).fetchone()
            if old:
                value=json.loads(old[1])
                if old[0]!=digest or value['plan_id']!=plan_id:raise ValueError('osm_operation_conflict')
                return value
            guard();counts=dict(created=0,updated=0,duplicate=batch.duplicates,skipped=0,pending_review=0,rejected=0)
            for row in batch.records:
                candidate=row.retained_place;old=con.execute('SELECT content_json FROM osm_records WHERE source_record_id=?',(row.source_record_id,)).fetchone()
                refreshed=False
                if old:
                    prior=json.loads(old[0])
                    if prior['source_version']==candidate.source_version:
                        replacement=candidate.model_dump(mode='json')
                        before,after=self._compare_object(prior,replacement)
                        if before!=after:raise ValueError('osm_same_version_content_conflict')
                        refreshed=self._refresh_review(con,prior,candidate)
                if refreshed:
                    created=False;decision='review_refreshed'
                else:
                    created,decision=ODbLStore.save_in_transaction(con,candidate,dict(status='pending_review',facility='unknown',sales='not_approved'),self.package.policy_hash)
                if created:counts['created']+=1
                elif decision=='version_advanced_history_retained':counts['updated']+=1
                elif refreshed:counts['refreshed']=counts.get('refreshed',0)+1
                elif old and json.loads(old[0])['source_version']==candidate.source_version:counts['duplicate']+=1
                else:counts['skipped']+=1
                if created or decision=='version_advanced_history_retained' or refreshed:
                    counts['pending_review']+=1
                    stored=con.execute('SELECT content_json FROM osm_records WHERE source_record_id=?',(row.source_record_id,)).fetchone()[0]
                    con.execute('INSERT INTO osm_ingress_links VALUES(?,?,?,?,?) ON CONFLICT(source_record_id) DO UPDATE SET source_version=excluded.source_version,content_hash=excluded.content_hash,policy_hash=excluded.policy_hash,execution_id=excluded.execution_id',
                        (row.source_record_id,row.source_version,fingerprint(json.loads(stored)),self.package.policy_hash,execution_id))
                failpoint('record')
            guard();self.package.check();failpoint('before_commit')
            changed=counts['created']+counts['updated']+counts.get('refreshed',0)
            receipt=dict(execution_id=execution_id,plan_id=plan_id,content_hash=digest,committed=True,ingested=bool(changed),
                business_ingested=bool(changed and not batch.synthetic),synthetic=batch.synthetic,storage_scope=self.profile,
                production_authorized=False,partition='odbl',counts=counts,package_sha256=self.package.policy.package_sha256,
                policy_hash=self.package.policy_hash,attribution='© OpenStreetMap contributors; ODbL 1.0',sales_status='not_approved',
                lead_ids=[stable_id('map_place','osm',r.source_record_id) for r in batch.records],
                completed_at=datetime.now(timezone.utc).isoformat())
            con.execute('INSERT INTO osm_ingress_receipts VALUES(?,?,?)',(execution_id,digest,json.dumps(receipt,sort_keys=True)))
            con.execute('INSERT INTO osm_ingress_audit VALUES(?,?,?,?,?)',(execution_id,actor,receipt['completed_at'],self.package.policy_hash,self.package.policy.package_sha256))
            con.execute('INSERT OR IGNORE INTO osm_ingress_policies VALUES(?,?)',(self.package.policy_hash,self.package.policy.model_dump_json()))
            return receipt

    def _compare_object(self,prior,replacement):
        # Provenance bindings and industry derivations can change between captures.
        def normalize(value):
            value=json.loads(json.dumps(value))
            metadata=value.get('metadata',{})
            for key in ('package_sha256','snapshot_base','file_provenance','observation_history'):
                metadata.pop(key,None)
            if self.package.policy.region==SG_PBF_REVIEW:
                for key in ('basic_category','taxonomy'):value.pop(key,None)
            return value
        left,right=normalize(prior),normalize(replacement)
        if self.package.policy.region==SG_PBF_REVIEW:
            # The original SG projection did not capture these optional raw tags.
            # Comparable tags still have to match for the same OSM object version.
            old_tags=left.get('metadata',{}).get('tags',{})
            new_tags=right.get('metadata',{}).get('tags',{})
            for key in SG_REVIEW_TAGS-TAGS:
                if key not in old_tags or key not in new_tags:
                    old_tags.pop(key,None);new_tags.pop(key,None)
        return left,right

    def _refresh_review(self,con,prior,candidate):
        if self.profile!='isolated_odbl_business' or self.package.policy.region!=SG_PBF_REVIEW:
            return False
        old=con.execute('''SELECT l.policy_hash,l.content_hash,p.policy_json FROM osm_ingress_links l
            JOIN osm_ingress_policies p ON p.policy_hash=l.policy_hash WHERE l.source_record_id=?''',
            (candidate.source_record_id,)).fetchone()
        if not old or old[0]==self.package.policy_hash or old[1]!=fingerprint(prior):return False
        old_policy=json.loads(old[2])
        if fingerprint(old_policy)!=old[0]:raise ValueError('osm_existing_policy_changed')
        from .osm_package import OsmPackagePolicy
        if self.package.policy.grant.reviewed_at<=OsmPackagePolicy.model_validate(old_policy).grant.reviewed_at:
            return False
        replacement=candidate.model_copy(deep=True)
        if 'observation_history' in prior['metadata']:
            replacement.metadata['observation_history']=prior['metadata']['observation_history']
        con.execute('UPDATE osm_records SET content_json=?,last_seen_at=? WHERE source_record_id=?',
            (replacement.model_dump_json(),datetime.now(timezone.utc).isoformat(),candidate.source_record_id))
        return True

    def projection(self,candidate):
        """Review fields require a current, explicitly reviewed API permission."""
        if self.profile!='isolated_odbl_business' or candidate.metadata.get('synthetic'):return None
        try:
            self.package.check(execution=False)
            with self.connect() as con:link=con.execute('SELECT content_hash,policy_hash,execution_id FROM osm_ingress_links WHERE source_record_id=?',(candidate.source_record_id,)).fetchone()
            if not link or link[0]!=fingerprint(candidate.model_dump(mode='json')) or link[1]!=self.package.policy_hash or self.package.policy.api_review!='permitted':return None
            return dict(fields=list(self.package.policy.grant.fields),geometry=self.package.policy.geometry=='permitted',
                association=self.package.policy.association=='permitted',business_evidence=self.package.policy.business_evidence=='permitted',
                execution_id=link[2],policy_hash=link[1])
        except (ValueError,sqlite3.Error,OSError):return None
