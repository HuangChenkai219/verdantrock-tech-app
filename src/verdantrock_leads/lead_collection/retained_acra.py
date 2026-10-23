"""Hash-bound, retained real ACRA input. No network client, new grant or path API."""
from datetime import datetime,timezone
import hashlib,json,sqlite3
from pathlib import Path

from ..b2b_sources.acra.config import load_acra
from ..b2b_sources.acra.models import ACRAEnterprise
from ..b2b_sources.acra.service import _check_projection
from ..b2b_sources.models import RightsGrant
from .bridges import RegistryBridge
from .contracts import fingerprint,stable_id
from .provider_protocol import ProviderQuery,ProviderRecord,ProviderBatch,SourceRights


def check(record,grant,config):
    if record.synthetic:raise ValueError('real_retained_required')
    _check_projection(record,grant,config)
    if not RegistryBridge(config).permits(record,grant,'crm'):raise ValueError('current_source_rights_denied')
    if not record.source_version or record.last_observed_at>datetime.now(timezone.utc):raise ValueError('source_version_invalid')


def freeze_snapshot(source,root):
    """Explicit host operation. Only copies currently permitted retained evidence."""
    root=Path(root).resolve();source=Path(source).resolve();path=root/'retained-acra.json';meta=root/'retained-acra-manifest.json'
    if path.exists() or meta.exists():raise ValueError('snapshot_already_exists')
    config=load_acra(Path(__file__).resolve().parents[3]/'config')
    rows=[]
    with sqlite3.connect(source.as_uri()+'?mode=ro',uri=True) as con:
        con.execute('PRAGMA query_only=ON')
        for candidate,dto,rights in con.execute('SELECT id,dto_json,rights_json FROM acra_candidates ORDER BY id LIMIT 101'):
            record=ACRAEnterprise.model_validate_json(dto);grant=RightsGrant.model_validate_json(rights);check(record,grant,config)
            rows.append(dict(original_candidate_id=candidate,registry=record.model_dump(mode='json'),grant=grant.model_dump(mode='json')))
    if not 1<=len(rows)<=100:raise ValueError('retained_record_limit')
    payload=dict(origin='retained_local_no_new_collection',rows=rows)
    raw=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    digest=hashlib.sha256(raw).hexdigest()
    with path.open('xb') as f:f.write(raw)
    with meta.open('x',encoding='utf-8') as f:json.dump(dict(version=1,snapshot_id=digest,origin=payload['origin'],source_database_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),records=len(rows),created_at=datetime.now(timezone.utc).isoformat()),f,indent=2)
    return digest


class RetainedAcraSnapshot:
    def __init__(self,root,*,config_dir='config'):
        self.root=Path(root).resolve();self.config_dir=Path(config_dir);self.config=load_acra(config_dir)
        self.meta=json.loads((self.root/'retained-acra-manifest.json').read_text(encoding='utf-8'))
        if self.meta.get('version')!=1 or self.meta.get('origin')!='retained_local_no_new_collection':raise ValueError('snapshot_invalid')
        self.snapshot_id=self.meta['snapshot_id'];self._payload()

    def _payload(self):
        path=self.root/'retained-acra.json'
        if path.is_symlink() or path.stat().st_nlink!=1 or path.stat().st_size>2097152:raise ValueError('snapshot_invalid')
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=self.snapshot_id:raise ValueError('snapshot_changed')
        payload=json.loads(raw)
        if payload.get('origin')!='retained_local_no_new_collection' or not 1<=len(payload.get('rows',[]))<=100:raise ValueError('snapshot_invalid')
        return payload

    def verify(self,row):
        # DTO flags and caller declarations are insufficient: exact retained
        # evidence AND grant must match this trusted snapshot, then current M1.
        current=next((x for x in self._payload()['rows'] if x['registry']['source_record_id']==row.source_record_id
            and x['registry']['source_version']==row.source_version),None)
        if not current or current['registry']!=row.registry.model_dump(mode='json') or current['grant']!=row.grant.model_dump(mode='json'):
            raise ValueError('retained_evidence_mismatch')
        if (row.evidence_reference!='retained:'+self.snapshot_id+':'+current['original_candidate_id']
                or row.source_url!=row.registry.facts['company_name'].source_url or row.observed_at!=row.registry.last_observed_at):
            raise ValueError('retained_evidence_mismatch')
        if any(getattr(row.rights,k)!=getattr(row.grant,k) for k in ('commercial_internal','b2b_prospecting','crm_storage','csv_export','retention')):
            raise ValueError('retained_rights_mismatch')
        check(row.registry,row.grant,load_acra(self.config_dir))

    def batch(self,query,selection=None):
        query=ProviderQuery.model_validate(query.model_dump());rows=[];skipped=0
        if query.provider!='sg_acra' or query.country_code!='SG' or query.purposes!=['registry_identity'] or query.budget.max_requests!=0:
            raise ValueError('retained_scope_denied')
        payload=self._payload();config=load_acra(self.config_dir)
        if (self.root/'retained-acra.json').stat().st_size>query.budget.max_bytes:raise ValueError('retained_byte_limit')
        for item in payload['rows']:
            record=ACRAEnterprise.model_validate(item['registry']);grant=RightsGrant.model_validate(item['grant']);check(record,grant,config)
            if selection and (record.dataset_id!=selection.dataset_id or getattr(record,selection.side+'_ssic_code')!=selection.code):skipped+=1;continue
            if query.source_version and query.source_version!=record.source_version:skipped+=1;continue
            known={config.ssic.versions.get(record.ssic_version,{}).get(code).industry for code in (record.primary_ssic_code,record.secondary_ssic_code) if config.ssic.versions.get(record.ssic_version,{}).get(code)}
            industry=query.industry if query.industry in known else next(iter(sorted(known)),'unknown')
            rows.append(ProviderRecord(id=stable_id('retained-source',record.source_record_id,record.source_version),provider='sg_acra',
                source_record_id=record.source_record_id,source_version=record.source_version,observed_at=record.last_observed_at,
                country_code='SG',region='',industry=industry,kind='registry_candidate',fields={'company_name':record.raw_company_name},
                source_url=record.facts['company_name'].source_url,rights=SourceRights(source_license=record.source_license,
                    license_url=record.source_license_url,attribution='ACRA / data.gov.sg; retained registry evidence',storage_partition='registry',
                    scope='retained_local_licensed',**{k:getattr(grant,k) for k in ['commercial_internal','b2b_prospecting','crm_storage','csv_export','retention']}),
                synthetic=False,registry=record,grant=grant,permitted_destinations=['source_review'],
                evidence_reference='retained:'+self.snapshot_id+':'+item['original_candidate_id'],
                quality_flags=['registry_identity_only','region_unknown','facility_unknown','production_unknown','sales_not_approved']))
        if len(rows)>query.budget.max_records:raise ValueError('retained_record_limit')
        return ProviderBatch(query_id=query.query_id,provider='sg_acra',fixture_id='retained:'+self.snapshot_id,records=rows,
            scanned=len(payload['rows']),duplicates=0,rejected=skipped,bytes_read=(self.root/'retained-acra.json').stat().st_size,
            strategy='retained_registry_snapshot',synthetic=False)

    def summary(self):
        payload=self._payload();allowed=0;blocked=[]
        for row in payload['rows']:
            try:check(ACRAEnterprise.model_validate(row['registry']),RightsGrant.model_validate(row['grant']),load_acra(self.config_dir));allowed+=1
            except ValueError:blocked.append('current_source_rights_denied')
        return dict(snapshot_id=self.snapshot_id,origin=payload['origin'],records=len(payload['rows']),currently_permitted=allowed,
            blocked_reasons=sorted(set(blocked)),adapter_fields=['company_name'],allowed_fields=['company_name'] if allowed else [],blocked_fields=['address','phone','email','geometry','registration'],
            new_collection=False,external_requests=0,production_authorized=False,other_providers={'overture':'no_current_business_grant','osm':'odbl_partition_no_central_admission'})
