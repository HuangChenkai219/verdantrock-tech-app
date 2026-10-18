"""M1.3.2.1: one proven release URL, original wire reader and UsageLedger.

No source admission, business ingestion, remote filesystem or automatic follow.
No live authorization is issued by importing or preflighting this module.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from typing import Literal
from urllib.parse import urljoin
from uuid import uuid5, NAMESPACE_URL

from pydantic import Field

from ...b2b_sources.models import SafeModel
from ...lead_collection.contracts import fingerprint
from . import TrialError
from . import supplemental as base
from .budget import ROOT

RELEASE = '2026-09-23.1'
URL = 'https://stac.overturemaps.org/2026-09-23.1/catalog.json'
EVIDENCE_HASHES = {
    'stac.raw.json': '5336b76af0b630f05c51c8c8bf3106a2466f7a5110df28081202c7c1775bd7f3',
    'apache.raw.txt': 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30',
    'notice.raw.txt': 'c5b92cfb81b0df1c7c3412bdd125ac4e957118658c5a5088e384dae89b17199d',
}


class ReleaseCaps(SafeModel):
    max_requests: Literal[1] = 1
    max_bytes: Literal[262144] = 262144
    max_response_bytes: Literal[262144] = 262144


class ReleaseApproval(base.SupplementalApproval):
    task: str = 'm1_3_2_1'
    authorization_id: str = Field(pattern=r'^m1_3_2_1_[a-f0-9-]{36}$')
    technical_use_approved: bool = False
    technical_review_reference: str = Field(min_length=10, max_length=1000)
    cost_confirmed_zero: bool = False


def _source_proof(con, *, synthetic):
    row = con.execute('SELECT * FROM provider_runs WHERE id=?', (base.SupplementalCampaign.campaign_id,)).fetchone()
    if row is None or row[4] != 'completed_pending_review':
        raise TrialError('source_not_ready')
    parameters, state = json.loads(row[5]), json.loads(row[6])
    if (parameters['scope_hash'] != base.SupplementalCampaign.scope_hash() or
        parameters['approval']['synthetic'] != synthetic or state['pending'] or len(state['calls']) != 3):
        raise TrialError('scope_changed')
    folder = Path(state['output_directory'])
    if not synthetic and folder.resolve() != (ROOT/'data/diagnostics/m1_3_2_supplemental_live_approved').resolve():
        raise TrialError('configuration_error')
    for index, name in enumerate(base.FILENAMES):
        raw = (folder/name).read_bytes()
        item = json.loads((folder/f'evidence_{index}.json').read_text(encoding='utf-8'))
        call = state['calls'][index]
        usage = con.execute('SELECT provider,run_id,operation,status FROM provider_usage WHERE id=?', (call['usage_id'],)).fetchone()
        if (len(raw) > 262144 or sha256(raw).hexdigest() != EVIDENCE_HASHES[name] or
            item not in state.get('response_evidence', []) or item['sha256'] != EVIDENCE_HASHES[name] or
            item['bytes'] != len(raw) or item['request_id'] != call['request_id'] or
            item['usage_id'] != call['usage_id'] or item['url'] != base.URLS[index] or
            call['status'] != 'ok' or call['http_status'] != 200 or call['received'] != len(raw) or
            usage != ('overture', base.SupplementalCampaign.campaign_id, base.OPERATIONS[index], 'ok')):
            raise TrialError('needs_reconciliation')
    root = json.loads((folder/'stac.raw.json').read_bytes())
    if root.get('latest') != RELEASE or not any(x.get('rel') == 'child' and x.get('href') == URL for x in root['links']):
        raise TrialError('source_version_changed')
    return dict(run_id=base.SupplementalCampaign.campaign_id, row_sha256=fingerprint(tuple(row)),
        authorization_id=parameters['approval']['authorization_id'], execution_id=parameters['execution_id'],
        folder=str(folder), evidence_sha256=EVIDENCE_HASHES)


class ReleaseCampaign(base.SupplementalCampaign):
    campaign_id = str(uuid5(NAMESPACE_URL, 'verdantrock:m1.3.2.1:release-catalog:2026-09-23.1:v1'))
    task_name = 'm1_3_2_1'
    approval_model = ReleaseApproval
    caps_model = ReleaseCaps
    urls = (URL,)
    operations = ('release_catalog',)
    filenames = ('release.raw.json',)
    analysis_filename = 'release_analysis.json'

    @staticmethod
    def scope_hash():
        return fingerprint(dict(task='m1_3_2_1_v1', parent_scope=base.MetadataCampaign.scope_hash(),
            source_scope=base.SupplementalCampaign.scope_hash(), source_documents=EVIDENCE_HASHES,
            release=RELEASE, urls=[URL], method='GET', caps=ReleaseCaps().model_dump(), daily_limit=24,
            retries=0, redirects=False, links_followed=False, parquet=False, registry=False,
            business=False, rights_issuance=False, zero_cost_confirmation_required=True,
            limited_technical_use_approval_required=True))

    @classmethod
    def check_approval(cls, approval):
        super().check_approval(approval)
        if not approval.technical_use_approved or not approval.cost_confirmed_zero or not approval.technical_review_reference.strip():
            raise TrialError('approval_required')

    @classmethod
    def validate_initialization(cls, con, parameters):
        super().validate_initialization(con, parameters)
        if parameters['parent_binding']['release'] != RELEASE or len(parameters['parent_binding']['assets']) != 16:
            raise TrialError('source_version_changed')
        parameters['source_binding'] = _source_proof(con, synthetic=parameters['approval']['synthetic'])

    def check_parent(self, *, require_active=True):
        state = super().check_parent(require_active=require_active)
        with self.ledger.connect() as con:
            actual = _source_proof(con, synthetic=self.approval.synthetic)
        if actual != self.parameters()['source_binding']:
            raise TrialError('scope_changed')
        return state

    def analyse(self, raw, url):
        return parse_release(raw, self.check_parent(), url)


def parse_release(raw: bytes, parent_state: dict, base_url: str) -> dict:
    """Catalog claims only; all links/assets retained, never fetched or promoted."""
    def constant(value): raise ValueError('non_finite')
    def pairs(items):
        value = {}
        for key, item in items:
            if key in value: raise ValueError('duplicate_key')
            value[key] = item
        return value
    try:
        root = json.loads(raw, parse_constant=constant, object_pairs_hook=pairs)
    except (ValueError, UnicodeError, RecursionError):
        raise TrialError('response_format') from None
    analysis = base.parse_stac(raw, parent_state, base_url)
    if not isinstance(root.get('id'), str) or not root['id'] or not isinstance(root.get('stac_version'), str):
        raise TrialError('response_format')
    explicit = []
    ids = re.findall(r'\d{4}-\d{2}-\d{2}\.\d+', root['id'])
    explicit.extend(ids)
    for owner in [root, root.get('properties', {})]:
        if isinstance(owner, dict):
            explicit.extend(owner[k] for k in ['release', 'overture:release'] if k in owner)
    if any(x != RELEASE for x in explicit):
        raise TrialError('source_version_changed')
    all_assets, all_links, spatial = [], [], []
    queue = [(root, '$')]
    while queue:
        node, path = queue.pop(0)
        for field in ['bbox', 'geometry', 'extent']:
            if field in node:
                spatial.append(dict(node_path=path, field=field, value=node[field], file_level_confirmed=False))
        for link in node.get('links', []):
            item = dict(link)
            item.update(metadata=dict(link), node_path=path, node_id=node.get('id'),
                resolved_href=urljoin(base_url, link['href']), automatically_requested=False,
                evidence_sha256=sha256(raw).hexdigest())
            all_links.append(item)
        for key, asset in node.get('assets', {}).items():
            resolved = urljoin(base_url, asset['href'])
            known = next((x for x in parent_state['discovered_assets'] if x['url'] == resolved), None)
            if known and (('file:size' in asset and asset['file:size'] != known['size']) or
                          ('etag' in asset and asset['etag'] != known['etag']) or
                          ('s3:etag' in asset and asset['s3:etag'] != known['etag'])):
                raise TrialError('asset_changed')
            all_assets.append(dict(node_path=path, asset_key=key, metadata=asset, resolved_href=resolved,
                matches_known_asset=known is not None, file_spatial_mapping_confirmed=False,
                automatically_requested=False))
        for field in ['children', 'features', 'collections']:
            queue.extend((child, f'{path}.{field}[{i}]') for i, child in enumerate(node.get(field, [])) if isinstance(child, dict))
    places = [x for x in all_links if re.search(r'(?<![a-z])places?(?![a-z])',
        (x['href']+' '+str(x.get('title', ''))).lower())]
    analysis.update(node_type=root['type'], node_id=root['id'], release_identity='explicit' if explicit else 'provenance_only_unknown_in_body',
        links=all_links, all_assets=all_assets, spatial_claims=spatial, places_entries=places,
        file_level_spatial_mapping_confirmed=False, single_asset_selected=False,
        exploration_stopped=True, next_action='human_review' if analysis['asset_reference_count'] else
        'evaluate_locator_or_authorized_alternative_no_automatic_follow')
    return analysis


def prepare(directory, approval, *, authority=None, protect_directory=None):
    from . import trial
    if not approval.synthetic and base.network_permission(explicitly_authorized=approval.confirm_live_network) != 'explicitly_authorized':
        raise TrialError('network_prohibited')
    if not approval.synthetic and protect_directory is None:
        raise TrialError('configuration_error')
    snapshots = [base.database_snapshot(trial.ROOT/'data'/name) for name in base.DATABASES]
    if any(x['integrity'] != 'ok' or x['foreign_key_errors'] for x in snapshots):
        raise TrialError('configuration_error')
    # Original backup, row protection and one authority; no business-copy DBs.
    return trial.prepare(directory, approval, authority=authority, campaign_type=ReleaseCampaign,
        protect_directory=protect_directory, copy_business=False)


execute = base.execute
verify = base.verify


def public_summary(result):
    summary = base.public_summary(result)
    parsed = result.get('stac')
    if parsed:
        summary['release_analysis'] = dict(node_type=parsed['node_type'], node_id=parsed['node_id'],
            release_identity=parsed['release_identity'], places_entry_candidates=len(parsed['places_entries']),
            all_asset_count=len(parsed['all_assets']), spatial_claim_count=len(parsed['spatial_claims']),
            file_level_spatial_mapping_confirmed=False, exploration_stopped=True, next_action=parsed['next_action'])
    return summary


def preflight():
    result = base.preflight()
    with sqlite3.connect((ROOT/'data/leads.sqlite3').as_uri()+'?mode=ro', uri=True) as con:
        proof = _source_proof(con, synthetic=False)
        registered = bool(con.execute('SELECT 1 FROM provider_runs WHERE id=?', (ReleaseCampaign.campaign_id,)).fetchone())
    result.update(scope_hash=ReleaseCampaign.scope_hash(), investigation_registered=registered,
        limits=ReleaseCaps().model_dump(), release=RELEASE, url=URL, method='GET',
        source_evidence_verified=True, source_execution_id=proof['execution_id'],
        source_authorization_id=proof['authorization_id'], new_explicit_authorization_required=True,
        technical_use_approval_required=True, zero_cost_confirmation_required=True, execution_ready=False)
    return result
