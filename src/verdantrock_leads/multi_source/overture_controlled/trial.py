"""Opt-in local trial stages. Current default preflight is offline and blocked.

Discovery pauses for actual-version, asset and licence review. Data execution can
only resume that explicit checkpoint; a crash or failed HTTP is never replayable.
"""
from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from typing import Literal
from xml.etree import ElementTree as ET

from pydantic import Field

from ...b2b_sources.models import SafeModel
from ...b2b_sources.acra.network_environment import network_permission,environment_snapshot
from ...lead_collection.contracts import fingerprint,LeadQuery
from ...lead_collection.overture_bridge import OvertureMapPermission
from ...lead_collection.map_sample import MapSampleManifest
from ...lead_collection.service import LeadCollectionService
from ...lead_collection.trial_preparation import BBOX,DATABASES,database_snapshot
from ...classifier import classify
from ...config import load_config
from ...providers import adapt_overture
from ...rules import rule_hash
from .budget import Campaign,Approval,Caps,ROOT,CAMPAIGN_ID
from .http import ControlledHTTP,STAC,DOC_URLS,ORIGIN,list_url,asset_valid
from .parquet import batches
from . import TrialError


class Admission(SafeModel):
    release:str=Field(pattern=r'^[A-Za-z0-9_.-]{1,80}$')
    assets:list[dict]=Field(min_length=1,max_length=1)
    document_sha256:dict[str,str]
    map_permission:OvertureMapPermission
    reviewer:str=Field(min_length=1,max_length=100)
    approved_at:datetime
    # A technical footer may contain non-selected columns' min/max business
    # values. An unverified assertion is insufficient: require auditable evidence
    # for each exact asset/ETag BEFORE receiving its footer.
    footer_safety_evidence:dict[str,str]
    footer_sha256:dict[str,str]


def current_release(raw):
    try:value=json.loads(raw)['latest']
    except (ValueError,KeyError,TypeError):raise TrialError('response_format') from None
    if (not isinstance(value,str) or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]{0,79}',value)
        or '..' in value):raise TrialError('response_format')
    return value


def parse_directory(raw,release):
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():raise TrialError('response_format')
    try:
        root=ET.fromstring(raw)
        if root.tag.split('}')[-1]!='ListBucketResult':raise TrialError('response_format')
        def tag(element):return element.tag.split('}')[-1]
        values=[];truncated=None
        for element in root:
            if tag(element)=='IsTruncated':
                if element.text not in {'true','false'}:raise TrialError('response_format')
                truncated=element.text=='true'
            if tag(element)!='Contents':continue
            item={tag(x):x.text for x in element}
            asset=dict(url=ORIGIN+'/'+item['Key'],size=int(item['Size']),etag=item['ETag'])
            if not asset_valid(asset,release):raise TrialError('url_denied')
            values.append(asset)
            if len(values)>1000:raise TrialError('response_format')
        if not values or truncated is None:raise TrialError('source_not_ready')
        return values,truncated
    except (ET.ParseError,KeyError,TypeError,ValueError) as exc:
        if isinstance(exc,TrialError):raise
        raise TrialError('response_format') from None


def preflight(root=ROOT):
    return dict(stage='preflight',actual_http_requests=0,execution_ready=False,
        scope_hash=Campaign.scope_hash(),caps=Caps().model_dump(),
        environment=environment_snapshot(),databases={n:database_snapshot(root/'data'/n) for n in DATABASES},
        blockers=['new_explicit_approval_required','http_entity_byte_metric_requires_confirmation',
            'current_release_and_assets_unverified','current_licence_and_map_permission_unapproved',
            'unselected_footer_statistics_safety_unverified','existing_global_daily_limit_is_5'],
        phases=['prepared','discovery','waiting_admission','data','completed_or_partial'],
        native_remote_filesystems=False,formal_authorizations_issued=0)


def prepare(directory,approval,*,authority=None,campaign_type=Campaign,protect_directory=None,copy_business=True):
    """Future explicitly approved append-only audit writes; no schema changes."""
    approval=campaign_type.approval_model.model_validate(approval.model_dump());campaign_type.check_approval(approval)
    authority=Path(authority or ROOT/'data/leads.sqlite3').resolve()
    with sqlite3.connect(authority.as_uri()+'?mode=ro',uri=True) as con:
        if con.execute('SELECT 1 FROM provider_runs WHERE id=?',(campaign_type.campaign_id,)).fetchone():
            raise TrialError('campaign_exists')
    directory=Path(directory).resolve()
    if not directory.is_relative_to(ROOT/'data/diagnostics') or directory.exists():raise TrialError('output_exists')
    directory.mkdir(parents=True)
    if protect_directory is not None:protect_directory(directory)
    before={n:database_snapshot(ROOT/'data'/n) for n in DATABASES};rows_before=protected_rows(campaign_type.campaign_id)
    for name in DATABASES:
        with sqlite3.connect((ROOT/'data'/name).as_uri()+'?mode=ro',uri=True) as source,sqlite3.connect(directory/('backup_'+name)) as dest:
            source.backup(dest)
            if dest.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise TrialError('io_error')
    # Reuse the existing canonical provider_usage. Business writes use ONLY copies.
    campaign=campaign_type.prepare(authority,approval)
    for source,target in ([('backup_leads.sqlite3','isolated_leads.sqlite3'),('backup_osm_leads.sqlite3','isolated_osm.sqlite3')] if copy_business else []):
        with sqlite3.connect(directory/source) as src,sqlite3.connect(directory/target) as dst:src.backup(dst)
    campaign.checkpoint('prepared',output_directory=str(directory),protected_before=before,protected_rows_before=rows_before)
    return campaign.snapshot()


def validate_admission(campaign,admission):
    admission=Admission.model_validate(admission.model_dump())
    state=campaign.snapshot()['state'];permission=admission.map_permission
    if (admission.release!=state.get('release') or permission.source_version!=admission.release
        or permission.grant.dataset_id!=admission.release):raise TrialError('source_version_changed')
    if (admission.approved_at>datetime.now(timezone.utc) or admission.document_sha256!=state.get('document_sha256')
        or permission.synthetic!=campaign.approval.synthetic):raise TrialError('admission_required')
    grant=permission.grant;now=datetime.now(timezone.utc)
    if (grant.provider_id!='overture' or grant.product_id!='places' or grant.countries!=['SG']
        or grant.identity_kinds!=['place'] or grant.license_url!='https://cdla.dev/permissive-2-0/'
        or set(grant.fields)!={'company_name','address','industry_category'}
        or grant.reviewed_at>now or grant.expires_at and grant.expires_at<=now
        or grant.restricted_for_marketing or permission.geometry!='permitted'
        or any(value!='permitted' for value in (grant.commercial_internal,grant.b2b_prospecting,
            grant.crm_storage,grant.retention,grant.csv_export))):raise TrialError('rights_denied')
    for asset in admission.assets:
        if asset not in state.get('discovered_assets',[]) or not asset_valid(asset,admission.release):
            raise TrialError('url_denied')
        if (len(admission.footer_safety_evidence.get(asset['url'],''))<20
            or not re.fullmatch('[a-f0-9]{64}',admission.footer_sha256.get(asset['url'],''))):
            raise TrialError('admission_required')
    return admission


def execute(campaign,*,admission=None,sender=None,network_confirmed=False):
    from ..types import legacy_network_client
    if legacy_network_client(sender):raise TrialError('worker_execution_required')
    campaign.check_approval(campaign.approval)
    if not campaign.approval.synthetic and network_permission(explicitly_authorized=network_confirmed)!='explicitly_authorized':
        raise TrialError('network_prohibited')
    state=campaign.snapshot();phase=state['status']
    if phase=='prepared':
        if admission is not None:raise TrialError('phase_conflict')
        campaign.claim('prepared');http=ControlledHTTP(campaign,sender=sender,network_confirmed=network_confirmed)
        try:
            release=current_release(http.get('stac',STAC,max_bytes=262144))
            campaign.checkpoint('running',release=release)
            hashes={}
            directory=Path(campaign.snapshot()['state']['output_directory'])
            for index,url in enumerate(DOC_URLS):
                raw=http.get('licence',url,max_bytes=262144)
                hashes[url]=sha256(raw).hexdigest()
                with (directory/f'licence_{index}.txt').open('xb') as stream:stream.write(raw)
            assets,truncated=parse_directory(http.get('directory',list_url(release),max_bytes=1048576),release)
            campaign.checkpoint(campaign.discovery_checkpoint,document_sha256=hashes,discovered_assets=assets,
                directory_truncated=truncated,phase='admission',data_requests=0)
        except TrialError as exc:
            if not campaign.snapshot()['needs_reconciliation']:campaign.checkpoint('blocked',last_error=exc.code)
            raise
        return campaign.snapshot()
    if phase!='waiting_admission':raise TrialError('execution_claimed')
    if admission is None:raise TrialError('admission_required')
    admission=validate_admission(campaign,admission)
    campaign.claim('waiting_admission')
    campaign.checkpoint('running',assets=admission.assets,footer_sha256=admission.footer_sha256,
        locked_scope_hash=fingerprint(dict(
        business_scope=campaign.scope_hash(),admission=admission.model_dump(mode='json'))),phase='data')
    http=ControlledHTTP(campaign,sender=sender,network_confirmed=network_confirmed)
    records=[];source_asset=None
    config=load_config(ROOT/'config')
    targets=[x for x in config.industries if x.id in {'ready_mix_concrete','precast_concrete','concrete_products','cement'}]
    try:
        if current_release(http.get('stac',STAC,max_bytes=262144))!=admission.release:raise TrialError('source_version_changed')
        for asset in admission.assets:
            for batch in batches(http,asset,BBOX):
                raw=batch.to_pylist()[0]
                record=adapt_overture(raw,admission.release,'SG','sg_west_tile8')
                if record is None:continue
                w,s,e,n=BBOX
                if not w<=record.longitude<=e or not s<=record.latitude<=n:continue
                address=raw.get('addresses') or []
                if not address or address[0].get('country')!='SG':continue
                sources=raw.get('sources') or []
                if not sources or any(x.get('license')!='CDLA-Permissive-2.0' for x in sources):
                    raise TrialError('rights_denied')
                match=classify(record,targets,config.scoring,config.taxonomy_map,config.roles)
                if match.status in {'unmatched','excluded'}:continue
                if source_asset is not None and source_asset!=asset:
                    # Each sample manifest binds one asset; do not misattribute others.
                    raise TrialError('sample_limit')
                source_asset=asset
                if len(records)>=campaign.caps.max_places:raise TrialError('place_limit')
                trial=records+[raw]
                if len(json.dumps(trial,ensure_ascii=False).encode())>campaign.caps.max_sample_bytes:
                    raise TrialError('sample_limit')
                records=trial
                campaign.change(lambda con,status,state:state.update(places=len(records)) and None)
                if len(records)>=campaign.caps.max_places:raise TrialError('place_limit')
        if current_release(http.get('stac',STAC,max_bytes=262144))!=admission.release:raise TrialError('source_version_changed')
        directory=Path(campaign.snapshot()['state']['output_directory'])
        output=directory/'projected_sample.json';content=json.dumps(records,ensure_ascii=False).encode()
        with output.open('xb') as stream:stream.write(content)
        app=LeadCollectionService(directory/'isolated_leads.sqlite3',directory/'isolated_osm.sqlite3',
            config_dir=ROOT/'config',allow_writes=True,overture_permission=admission.map_permission)
        if records:
            manifest=MapSampleManifest(source_version=admission.release,source_url=source_asset['url'],
                sha256=sha256(content).hexdigest(),source_authorization_reference=campaign.approval.authorization_id,
                received_at=datetime.now(timezone.utc),synthetic=campaign.approval.synthetic)
            first=app.import_map_sample(output,manifest);repeat=app.import_map_sample(output,manifest)
        else:first=repeat={'processed_records':0,'outcomes':{}}
        registry=app.query(LeadQuery(country_code='SG',provider='sg_acra',limit=100))
        suggestions=sum(item.get('place_provider')=='overture' for row in registry.items for item in app.suggestions(row.candidate_id))
        # Legal review CSV only. Never automatically confirm a relation or sales.
        export=app.export(LeadQuery(country_code='SG',provider='overture',limit=100),directory/'review.csv') if records else None
        partial=bool(state['state'].get('directory_truncated')) or len(admission.assets)<len(state['state'].get('discovered_assets',[]))
        campaign.checkpoint('partial' if partial else 'completed',phase='done',partial=partial,
            regional_coverage='unknown',import_result=first,
            repeated_import=repeat,association_suggestions=suggestions,review_export=export,
            independent_confirmed_links=0,production_confirmations=0,sales_qualifications=0,
            rules_hash=rule_hash(config))
    except TrialError as exc:
        if not campaign.snapshot()['needs_reconciliation']:
            limited=exc.code in {'request_limit','byte_limit','decode_limit','scan_limit','place_limit','sample_limit','row_group_too_large'}
            campaign.checkpoint('partial' if limited else 'blocked',last_error=exc.code,partial=limited,
                business_import_completed=False,regional_coverage='unknown')
        raise
    except Exception:
        if not campaign.snapshot()['needs_reconciliation']:
            campaign.checkpoint('blocked',last_error='configuration_error',business_import_completed=False)
        raise TrialError('configuration_error') from None
    return campaign.snapshot()


def verify(campaign):
    """Read-only; report expected audit appends separately from protected business rows."""
    result=campaign.snapshot();state=result['state']
    result['databases']={n:database_snapshot(ROOT/'data'/n) for n in DATABASES}
    if 'protected_before' in state:
        before=state['protected_before'];now=result['databases']
        protected={'companies','business_locations','source_records','acra_candidates','review_queue','field_evidence',
            'review_actions','acra_actions','acra_observations','provider_identifiers'}
        result['protected_business_counts_unchanged']=all(
            before['leads.sqlite3']['counts'].get(k)==now['leads.sqlite3']['counts'].get(k) for k in protected)
        result['source_databases_unchanged']=all(before[n]['sha256']==now[n]['sha256'] for n in DATABASES[1:])
        result['protected_row_hashes_unchanged']=state.get('protected_rows_before')==protected_rows(campaign.run_id)
        result['no_formal_business_writes']=result['protected_row_hashes_unchanged']
    return result


def protected_rows(campaign_id=CAMPAIGN_ID):
    """Hash all retained rows except THIS campaign's expected audit appends."""
    result={}
    for name in DATABASES:
        with sqlite3.connect((ROOT/'data'/name).as_uri()+'?mode=ro',uri=True) as con:
            con.execute('PRAGMA query_only=ON')
            tables=[row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
            for table in tables:
                query='SELECT * FROM "'+table.replace('"','""')+'"';args=()
                if name=='leads.sqlite3' and table in {'provider_runs','provider_usage'}:
                    query+=' WHERE '+('id' if table=='provider_runs' else 'run_id')+'!=?';args=(campaign_id,)
                rows=sorted(json.dumps(tuple(row),default=str,ensure_ascii=False) for row in con.execute(query,args))
                result[name+':'+table]=sha256(json.dumps(rows).encode()).hexdigest()
    return result
