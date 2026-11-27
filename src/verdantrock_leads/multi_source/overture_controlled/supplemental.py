"""One bounded metadata-only investigation, on the ORIGINAL UsageLedger.

No business reads, rights issuance, Parquet, arbitrary URLs, retries or recovery
resends. The original M1.3.2 row is bound by identity AND its complete row hash.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import sqlite3
from typing import Literal
from urllib.parse import urljoin
from uuid import uuid5, NAMESPACE_URL

from pydantic import Field

from ...b2b_sources.models import SafeModel
from ...b2b_sources.acra.network_environment import network_permission
from ...lead_collection.contracts import fingerprint
from ...lead_collection.trial_preparation import DATABASES, database_snapshot
from . import TrialError
from .budget import Approval, Campaign, ROOT
from .http import ControlledHTTP, STAC
from .metadata import MetadataApproval, MetadataCampaign
from .trial import prepare as legacy_prepare, protected_rows

URLS = (STAC, 'https://www.apache.org/licenses/LICENSE-2.0',
        'https://opensource.foursquare.com/places-notice-txt/')
OPERATIONS = ('supplemental_stac', 'supplemental_apache', 'supplemental_notice')
FILENAMES = ('stac.raw.json', 'apache.raw.txt', 'notice.raw.txt')


class SupplementalCaps(SafeModel):
    max_requests: Literal[3] = 3
    max_bytes: Literal[786432] = 786432
    max_response_bytes: Literal[262144] = 262144


class SupplementalApproval(Approval):
    task: str = 'm1_3_2_supplemental'
    authorization_id: str = Field(pattern=r'^m1_3_2_supplemental_[a-f0-9-]{36}$')
    parent_authorization_id: str = Field(pattern=r'^m1_3_2_[a-f0-9-]{36}$')
    parent_execution_id: str = Field(min_length=36, max_length=36)
    confirm_live_network: bool = False
    network_permission_reference: str | None = Field(default=None, min_length=1, max_length=1000)


def _parent(con):
    row = con.execute('SELECT * FROM provider_runs WHERE id=?', (MetadataCampaign.campaign_id,)).fetchone()
    if row is None:
        raise TrialError('source_not_ready')
    # Original provider_runs schema is deliberately retained.
    parameters, state = json.loads(row[5]), json.loads(row[6])
    return row, parameters, state


class SupplementalCampaign(Campaign):
    campaign_id = str(uuid5(NAMESPACE_URL, 'verdantrock:m1.3.2:supplemental-discovery:sg_west_tile8:v1'))
    task_name = 'm1_3_2_supplemental'
    approval_model = SupplementalApproval
    caps_model = SupplementalCaps
    urls = URLS
    operations = OPERATIONS
    filenames = FILENAMES
    analysis_filename = 'stac_analysis.json'

    def analyse(self, raw, url):
        return parse_stac(raw, self.check_parent(), url)

    @staticmethod
    def scope_hash():
        return fingerprint(dict(task='m1_3_2_supplemental_v1', parent_id=MetadataCampaign.campaign_id,
            parent_scope=MetadataCampaign.scope_hash(), urls=URLS, method='GET', caps=SupplementalCaps().model_dump(),
            daily_limit=24, retries=0, redirects=False, parquet=False, business=False,
            raw_evidence=True, links_followed=False, rights_issuance=False))

    @classmethod
    def check_approval(cls, approval):
        super().check_approval(approval)
        if approval.daily_http_limit != 24 or not approval.approve_daily_http_limit_override:
            raise TrialError('approval_required')
        if not approval.synthetic and (not approval.confirm_live_network or not approval.network_permission_reference):
            raise TrialError('approval_required')

    @classmethod
    def validate_initialization(cls, con, parameters):
        approval = cls.approval_model.model_validate(parameters['approval'])
        row, parent, state = _parent(con)
        parent_approval = MetadataApproval.model_validate(parent['approval'])
        MetadataCampaign.check_approval(parent_approval)
        if (row[4] != 'waiting_metadata_admission' or state.get('pending') or
            state.get('metadata_attempts', 0) or state.get('assets')):
            raise TrialError('phase_conflict')
        if (parent['scope_hash'] != MetadataCampaign.scope_hash() or
            approval.parent_authorization_id != parent_approval.authorization_id or
            approval.parent_execution_id != parent['execution_id'] or
            approval.synthetic != parent_approval.synthetic or parameters['daily_limit'] != 24):
            raise TrialError('scope_changed')
        if approval.expires_at > parent_approval.expires_at:
            raise TrialError('approval_expired')
        parameters['parent_binding'] = dict(row_sha256=fingerprint(tuple(row)),
            authorization_id=parent_approval.authorization_id, execution_id=parent['execution_id'],
            scope_hash=parent['scope_hash'], release=state['release'],
            assets=state['discovered_assets'], expires_at=parent_approval.expires_at.isoformat())

    def check_parent(self, *, require_active=True):
        with self.ledger.connect() as con:
            row, parent, state = _parent(con)
        binding = self.parameters()['parent_binding']
        if fingerprint(tuple(row)) != binding['row_sha256']:
            raise TrialError('scope_changed')
        if require_active:
            MetadataCampaign.check_approval(MetadataApproval.model_validate(parent['approval']))
        if self.approval.expires_at > datetime.fromisoformat(binding['expires_at']):
            raise TrialError('approval_expired')
        return state

    def validate_reservation(self, operation, state, *, requested_range=None, url_key=None):
        # Called while the ORIGINAL reservation txn owns SQLite's writer lock.
        parameters = self.parameters()
        if (parameters['approval'] != self.approval.model_dump(mode='json') or
            parameters['caps'] != self.caps.model_dump() or parameters['daily_limit'] != 24 or
            parameters['scope_hash'] != self.scope_hash()):
            raise TrialError('scope_changed')
        self.check_parent()
        if requested_range is not None or operation not in self.operations:
            raise TrialError('url_denied')
        index = self.operations.index(operation)
        if url_key != sha256(self.urls[index].encode()).hexdigest():
            raise TrialError('url_denied')
        if any(c['operation'] == operation for c in state['calls']):
            raise TrialError('request_limit')
        if index != len(state['calls']):
            raise TrialError('phase_conflict')


class SupplementalHTTP(ControlledHTTP):
    """Only URL policy/header evidence differ; original wire reader is reused."""
    def allowed_request(self, operation, url, byte_range, asset):
        return (byte_range is None and asset is None and operation in self.campaign.operations and
                url == self.campaign.urls[self.campaign.operations.index(operation)])

    def observe_response(self, response, request_id):
        headers = {}
        for source, target in [('ETag', 'etag'), ('Last-Modified', 'last_modified')]:
            value = response.headers.get(source)
            if value is not None and (not isinstance(value, str) or len(value) > 512 or
                                      any(ord(c) < 32 or ord(c) > 126 for c in value)):
                raise TrialError('response_format')
            headers[target] = value
        def record(con, status, state):
            if state['pending'] != request_id:
                raise TrialError('needs_reconciliation')
            state['calls'][-1]['response_headers'] = headers
        self.campaign.change(record)


def parse_stac(raw: bytes, parent_state: dict, base_url: str) -> dict:
    """Extract claims/real hrefs only. No network, asset selection or license grant."""
    if len(raw) > 262144:
        raise TrialError('byte_limit')
    try:
        root = json.loads(raw)
    except (ValueError, RecursionError, UnicodeError):
        raise TrialError('response_format') from None
    if not isinstance(root, dict) or root.get('type') not in {'Catalog', 'Collection', 'Feature'}:
        raise TrialError('response_format')
    release = parent_state['release']
    if root.get('latest') is not None and root['latest'] != release:
        raise TrialError('source_version_changed')
    known = {a['url']: a for a in parent_state['discovered_assets']}
    links, references, nodes = [], [], []
    queue = [(root, '$')]
    while queue:
        node, path = queue.pop(0)
        if len(nodes) >= 128:
            raise TrialError('response_format')
        node_id = node.get('id')
        nodes.append(dict(path=path, id=node_id if isinstance(node_id, str) else None,
                          type=node.get('type'), matches_locked_release=node_id == release))
        entries = node.get('links', [])
        if not isinstance(entries, list) or len(entries) > 512:
            raise TrialError('response_format')
        for link in entries:
            if not isinstance(link, dict) or not isinstance(link.get('href'), str) or not isinstance(link.get('rel'), str):
                raise TrialError('response_format')
            links.append(dict(href=link['href'], rel=link['rel'], node_id=node_id,
                              link_id=link.get('id') if isinstance(link.get('id'), str) else None,
                              resolved_href=urljoin(base_url, link['href']), evidence_sha256=sha256(raw).hexdigest(),
                              automatically_requested=False))
        assets = node.get('assets', {})
        if not isinstance(assets, dict) or len(assets) > 512:
            raise TrialError('response_format')
        for key, asset in assets.items():
            if not isinstance(asset, dict) or not isinstance(asset.get('href'), str):
                raise TrialError('response_format')
            url = urljoin(base_url, asset['href'])
            if url not in known:
                continue
            bbox = asset.get('bbox')  # An asset-level claim, not assumed standard/verified.
            valid_bbox = (isinstance(bbox, list) and len(bbox) == 4 and
                          all(type(x) in (float, int) and math.isfinite(x) for x in bbox) and
                          -180 <= bbox[0] <= bbox[2] <= 180 and -90 <= bbox[1] <= bbox[3] <= 90)
            references.append(dict(asset_key=key, url=url, expected=known[url],
                declared_size=asset.get('file:size'), declared_etag=asset.get('etag', asset.get('s3:etag')),
                asset_bbox_claim=bbox if valid_bbox else None,
                enclosing_node_bbox=node.get('bbox'), node_id=node_id,
                file_spatial_mapping_confirmed=False, human_review_required=True))
        for key in ('children', 'features', 'collections'):
            children = node.get(key, [])
            if not isinstance(children, list) or len(children) > 128:
                raise TrialError('response_format')
            for index, child in enumerate(children):
                if isinstance(child, dict):
                    queue.append((child, f'{path}.{key}[{index}]'))
    return dict(locked_release=release, latest=root.get('latest'), nodes=nodes, links=links,
                asset_references=references, asset_reference_count=len(references),
                single_asset_selected=False, source_evidence_sha256=sha256(raw).hexdigest(),
                mapping_decision='requires_human_review' if references else 'not_established')


def save_evidence(campaign, index: int, body: bytes) -> dict:
    directory = Path(campaign.snapshot()['state']['output_directory'])
    call = campaign.snapshot()['state']['calls'][-1]
    with (directory/campaign.filenames[index]).open('xb') as stream:
        stream.write(body)
    evidence = dict(filename=campaign.filenames[index], url=campaign.urls[index], http_status=call['http_status'],
        requested_at=call['started_at'], completed_at=call['finished_at'], bytes=len(body),
        sha256=sha256(body).hexdigest(), request_id=call['request_id'], usage_id=call['usage_id'],
        **call.get('response_headers', {'etag':None, 'last_modified':None}))
    with (directory/f'evidence_{index}.json').open('x', encoding='utf-8') as stream:
        json.dump(evidence, stream, indent=2)
    return evidence


def execute(campaign, *, sender=None, network_confirmed=False):
    from ..types import legacy_network_client
    if legacy_network_client(sender):raise TrialError('worker_execution_required')
    campaign.check_approval(campaign.approval)
    campaign.check_parent()
    if not campaign.approval.synthetic and network_permission(explicitly_authorized=network_confirmed) != 'explicitly_authorized':
        raise TrialError('network_prohibited')
    campaign.claim('prepared')  # No re-claim/resume after any attempt or interruption.
    http = SupplementalHTTP(campaign, sender=sender, network_confirmed=network_confirmed)
    for index, (operation, url) in enumerate(zip(campaign.operations, campaign.urls)):
        try:
            body = http.get(operation, url, max_bytes=262144)
            item = save_evidence(campaign, index, body)
            campaign.change(lambda con, status, state: state.setdefault('response_evidence', []).append(item))
            parsed = campaign.analyse(body, url) if index == 0 else None
            if index == 0:
                analysis = json.dumps(parsed, ensure_ascii=False, indent=2).encode('utf-8')
                with (Path(campaign.snapshot()['state']['output_directory'])/campaign.analysis_filename).open('xb') as stream:
                    stream.write(analysis)
                campaign.change(lambda con, status, state: state.update(stac_analysis_sha256=sha256(analysis).hexdigest()))
        except TrialError as error:
            if not campaign.snapshot()['needs_reconciliation'] and campaign.snapshot()['status'] == 'running':
                campaign.checkpoint('blocked', last_error=error.code)
            raise
        except Exception:
            if not campaign.snapshot()['needs_reconciliation']:
                campaign.checkpoint('needs_reconciliation', last_error='io_error')
            raise TrialError('needs_reconciliation') from None
    campaign.checkpoint('completed_pending_review', technical_admission_issued=False, business_rights_grant_issued=False)
    return verify(campaign)


def register(directory, approval, *, authority=None, protect_directory=None):
    """Future explicit local registration only; current task never calls this live."""
    if not approval.synthetic and network_permission(explicitly_authorized=approval.confirm_live_network) != 'explicitly_authorized':
        raise TrialError('network_prohibited')
    if not approval.synthetic and protect_directory is None:
        raise TrialError('configuration_error')
    return legacy_prepare(directory, approval, authority=authority, campaign_type=SupplementalCampaign,
                          protect_directory=protect_directory, copy_business=False)


def verify(campaign):
    """Read-only; safe public summary. Raw hrefs stay only in private evidence."""
    result = campaign.snapshot()
    state = result['state']; directory = Path(state.get('output_directory', '.'))
    with campaign.ledger.connect() as con:
        rows = con.execute('SELECT id,operation,status FROM provider_usage WHERE run_id=? ORDER BY id', (campaign.run_id,)).fetchall()
    journal = [(c.get('usage_id'), c['operation'], 'ok' if c['status'] == 'ok' else
                'network_error' if c['status'] == 'needs_reconciliation' else
                'reserved' if c['status'] == 'reserved' else 'http_error') for c in state['calls']]
    consistent = sorted(journal) == sorted(rows) and len({c.get('usage_id') for c in state['calls']}) == len(rows)
    complete = True
    for call in state['calls']:
        if call['status'] == 'ok':
            index = campaign.operations.index(call['operation']); path = directory/campaign.filenames[index]
            meta = directory/f'evidence_{index}.json'
            if not path.is_file() or not meta.is_file():
                complete = False; continue
            item = json.loads(meta.read_text(encoding='utf-8'))
            anchored = [x for x in state.get('response_evidence', []) if x['usage_id'] == call['usage_id']]
            if (path.stat().st_size != item['bytes'] or sha256(path.read_bytes()).hexdigest() != item['sha256'] or
                item['usage_id'] != call['usage_id'] or item['request_id'] != call['request_id'] or anchored != [item]):
                complete = False
    try: campaign.check_parent(require_active=False); parent_same = True
    except TrialError: parent_same = False
    stac_path = directory/campaign.analysis_filename
    stac = None
    if stac_path.is_file():
        raw = stac_path.read_bytes()
        if sha256(raw).hexdigest() != state.get('stac_analysis_sha256'):
            complete = False
        else:
            stac = json.loads(raw)
    history = None; databases = None; sources_same = None
    if 'protected_rows_before' in state:
        from . import trial as original_trial
        history = protected_rows(campaign.run_id) == state['protected_rows_before']
        databases = {n:database_snapshot(original_trial.ROOT/'data'/n) for n in DATABASES}
        sources_same = all(state['protected_before'][n]['sha256'] == databases[n]['sha256'] for n in DATABASES[1:])
        if not sources_same or any(x['integrity'] != 'ok' or x['foreign_key_errors'] for x in databases.values()):
            complete = False
        if not history: complete = False
    needs = result['needs_reconciliation'] or result['status'] == 'running' or not complete or not consistent or not parent_same
    return dict(status=result['status'], authorization_id=result['authorization_id'], execution_id=result['execution_id'],
        scope_hash=campaign.scope_hash(), synthetic=result['synthetic'], requests=result['requests'],
        actual_external_http_attempts=0 if result['synthetic'] else result['requests'],
        bytes_received=state['bytes_received'], byte_charge=state['byte_charge'],
        ledger_consistent=consistent, evidence_complete=complete, needs_reconciliation=needs,
        historical_rows_unchanged=history, databases=databases, source_databases_unchanged=sources_same,
        parent_unchanged=parent_same, response_evidence=state.get('response_evidence', []), stac=stac,
        technical_admission_issued=False, business_rights_grant_issued=False,
        last_error=state.get('last_error'), network_diagnostic=state.get('network_diagnostic'))


def public_summary(result):
    """Console/export projection excludes raw body, hrefs, headers and identity."""
    value = {k:v for k,v in result.items() if k not in {'stac', 'response_evidence'}}
    value['stac_summary'] = None if result.get('stac') is None else dict(
        links=len(result['stac']['links']), asset_references=result['stac']['asset_reference_count'],
        mapping_decision=result['stac']['mapping_decision'], single_asset_selected=False)
    value['evidence_files'] = [dict(filename=x['filename'], bytes=x['bytes'], sha256=x['sha256'],
                                    http_status=x['http_status'], usage_id=x['usage_id'])
                               for x in result.get('response_evidence', [])]
    return value


def preflight():
    """No authorization creation or HTTP; safe original-state/DB check."""
    databases = {n:database_snapshot(ROOT/'data'/n) for n in DATABASES}
    with sqlite3.connect((ROOT/'data/leads.sqlite3').as_uri()+'?mode=ro', uri=True) as con:
        row, parameters, state = _parent(con)
        registered = bool(con.execute('SELECT 1 FROM provider_runs WHERE id=?', (SupplementalCampaign.campaign_id,)).fetchone())
        daily = con.execute('SELECT count(*) FROM provider_usage WHERE provider=? AND substr(created_at,1,10)=?',
            ('overture', datetime.now(timezone.utc).date().isoformat())).fetchone()[0]
    return dict(stage='preflight', actual_http_requests=0, scope_hash=SupplementalCampaign.scope_hash(),
        parent_authorization_id=parameters['approval']['authorization_id'], parent_execution_id=parameters['execution_id'],
        parent_scope_hash=parameters['scope_hash'], parent_status=row[4], parent_release=state['release'],
        parent_requests=len(state['calls']), investigation_registered=registered, limits=SupplementalCaps().model_dump(),
        utc_day_overture_attempts=daily, daily_ceiling=24, snapshot_available=max(0,24-daily),
        network_permission=network_permission(), databases=databases, execution_ready=False,
        technical_admission_issued=False, business_rights_grant_issued=False)
