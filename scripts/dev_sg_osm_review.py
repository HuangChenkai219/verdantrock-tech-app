"""Native Owner approval for locally received Singapore OSM evidence packages."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
import sqlite3

from verdantrock_leads.lead_collection.osm_ingress import OsmIngress
from verdantrock_leads.lead_collection.contracts import fingerprint
from verdantrock_leads.lead_collection.osm_package import (
    OsmPackage,OsmPackagePolicy,SG_PBF_REVIEW_DIRECTORY,SG_PBF_REVIEW_MAX_RECORDS,singapore_pbf_review_scope)
from verdantrock_leads.lead_collection.osm_pbf import validate_pbf_evidence, published_singapore_pbf
from verdantrock_leads.lead_collection.osm_package import date
from verdantrock_leads.worker.store import protect
from dev_local_owner import DevLocalOwner
from windows_dev import ROOT, get_local_api, validate_local
from dev_acra_c_readiness import safe_listener
import d4_workspaces as workspaces


def _bundle():
    source = ROOT / 'data/osm_pending/sg-osm-review.json'
    if not source.is_file() or source.is_symlink() or source.resolve()!=source or source.stat().st_nlink!=1:
        return None
    with source.open('rb') as stream:
        raw = stream.read(1048577)
    if not 0 < len(raw) <= 1048576:
        raise ValueError('osm_projected_package_size')
    payload = json.loads(raw)
    items = payload.get('elements')
    base=date(payload.get('osm3s',{}).get('timestamp_osm_base'))
    if payload.get('synthetic') is not False or not isinstance(items,list) or not 1 <= len(items) <= SG_PBF_REVIEW_MAX_RECORDS:
        raise ValueError('osm_pending_review_scope')
    capture=payload.get('capture',{})
    validate_pbf_evidence(capture,base,config_dir=ROOT/'config')
    if not published_singapore_pbf(capture.get('source_url','')):
        raise ValueError('osm_pending_review_source')
    if not datetime.now(timezone.utc)-timedelta(days=3)<=base<=datetime.now(timezone.utc):
        raise ValueError('osm_pending_review_expired')
    return raw,sha256(raw).hexdigest(),len(items)


def _create(path,data):
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def _review_status(database,digest):
    workspaces.safe_path(database)
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro',uri=True)) as con:
        tables={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'osm_ingress_meta' not in tables:
            if (tables!={'alembic_version','osm_records','osm_assessments'}
                or con.execute('SELECT count(*) FROM osm_records').fetchone()[0]):
                raise ValueError('osm_existing_target_requires_migration')
            return False,False
        meta=dict(con.execute('SELECT key,value FROM osm_ingress_meta'))
        if (meta.get('path')!=str(database) or meta.get('schema')!='d10.2'
            or meta.get('profile')!='isolated_odbl_business'):
            raise ValueError('osm_target_binding_changed')
        rows=con.execute('''SELECT a.policy_hash,r.receipt_json FROM osm_ingress_audit a
            JOIN osm_ingress_receipts r ON r.execution_id=a.execution_id WHERE a.package_hash=?''',(digest,)).fetchall()
    for policy,raw in rows:
        receipt=json.loads(raw)
        if (receipt.get('committed') is True and receipt.get('synthetic') is False
            and receipt.get('policy_hash')==policy and receipt.get('package_sha256')==digest):
            return True,True
    return True,False


def native_review(directory,connection,action,operation,dialog):
    owner=DevLocalOwner(directory)
    employee=owner.require_existing(connection)
    asset=_bundle()
    if asset is None:
        return dict(state='no_asset',records=0)
    raw,digest,count=asset
    database=directory/'osm_leads.sqlite3'
    protect(database)
    _,already_committed=_review_status(database,digest)
    if action=='status':
        return dict(state='already_installed' if already_committed else 'ready',records=count)
    if not operation or already_committed:
        return dict(state='already_installed')
    listener=safe_listener(connection['port'])
    if (listener[2]!='DEV_LOCAL_NORMAL'
        or get_local_api(connection['port'],'/v1/health')['data'].get('startup_profile')!=listener[2]):
        raise ValueError('osm_normal_mode_required')
    now=datetime.now(timezone.utc)
    scope=singapore_pbf_review_scope(ROOT/'config')
    visible='新加坡 OSM 来源 · 本地接收与展示'
    description=(f'BBBike 新加坡 OpenStreetMap PBF 投影 · {count} 个目标场所。\n'
        '批准在中国本机独立 ODbL 库保留最多 30 日，并在现有地图里展示。\n'
        '允许逐条人工核实登记企业和地点关系，及使用经核实的关系作为内部商业相关性证据。\n'
        '仅显示获准的名称、经营地址、地图类别、坐标和来源。地图数据不得复制到正式线索或 CRM，不允许导出。\n'
        '本次确认不得创建客户，也不会发送任何外部请求。')
    if dialog(None,description,visible,0x124)!=6:
        return dict(state='cancelled')
    with workspaces.file_lock(directory/'sg-osm-review.lock'):
        current=validate_local(directory)
        person=owner.require_existing(current)
        if person['id']!=employee['id'] or _bundle()!=asset or safe_listener(current['port'])!=listener:
            raise ValueError('osm_owner_or_pending_changed')
        initialized,already_committed=_review_status(database,digest)
        if already_committed:
            return dict(state='already_installed')
        policy=OsmPackagePolicy(package_sha256=digest,source_kind='real_provider',
            country_code='SG',region=scope['region'],bbox=scope['bbox'],boundary_sha256=scope['boundary_sha256'],
            review_reference='DEV_LOCAL Windows Owner native scoped SG OSM review '+str(operation),
            valid_from=now-timedelta(seconds=10),valid_until=now+timedelta(minutes=20),
            api_review='permitted',geometry='permitted',association='permitted',business_evidence='permitted',
            grant=dict(provider_id='osm',product_id='osm_objects',dataset_id=digest,
                contract_reference='Singapore BBBike PBF | ODbL v1.0 | internal separate database',
                license_url='https://www.openstreetmap.org/copyright',countries=['SG'],identity_kinds=['place'],
                fields=['company_name','address','industry_category'],commercial_internal='permitted',
                b2b_prospecting='permitted',retention='permitted',crm_storage='denied',csv_export='denied',
                reviewer=person['id'],reviewed_at=now,expires_at=now+timedelta(days=30)))
        root=workspaces.safe_path(directory/SG_PBF_REVIEW_DIRECTORY)
        root.mkdir(exist_ok=True)
        edition=workspaces.safe_path(root/fingerprint(policy.model_dump(mode='json')))
        edition.mkdir()
        package_path=edition/'osm-package.json'
        policy_path=edition/'osm-policy.json'
        receipt=None
        try:
            _create(package_path,raw)
            _create(policy_path,policy.model_dump_json().encode('utf-8'))
            package=OsmPackage(edition,config_dir=ROOT/'config')
            batch=package.batch()
            if len(batch.records)!=count:raise ValueError('osm_scope_count_changed')
            store=(OsmIngress(database,package) if initialized else OsmIngress.initialize(
                database,package,storage_profile='isolated_odbl_business'))

            def require_owner():
                if owner.require_existing(current)['id']!=person['id']:
                    raise ValueError('osm_owner_changed')

            receipt=store.persist(batch,execution_id=str(operation),plan_id='sg-osm-owner-'+digest,
                actor=person['id'],countries=['SG'],guard=require_owner)
        finally:
            # The checked package is needed for ingestion only. Preserve the
            # per-edition policy for committed projections and later revocation.
            package_path.unlink(missing_ok=True)
            if receipt is None:
                try:
                    durable=OsmIngress.read_receipt(database,str(operation))
                except (ValueError,OSError,sqlite3.Error):
                    durable=True
                if durable is None:
                    policy_path.unlink(missing_ok=True)
                    edition.rmdir()
        counts=receipt['counts']
        return dict(state='committed',records=counts['created']+counts['updated']+counts.get('refreshed',0))
