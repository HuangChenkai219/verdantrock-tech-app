"""M1.1 offline admission packet. No HTTP, grant issuance, ledger or DB writes.

The legacy wire output is not sufficiently minimal. Execution deliberately stays
closed until current operator terms and a server-side projection are verified.
This is a preparation facade, not a second transport or budget authority.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

import yaml

from ..b2b_sources.acra.metadata_diagnostic import _write
from ..b2b_sources.acra.network_environment import environment_snapshot
from ..multi_source.osm import adapt_osm, overpass_query
from ..multi_source.reliability import OnlinePolicy
from ..multi_source.types import SearchBatch
from ..search_planning.planner import usage_snapshot
from .contracts import CollectionScope, LeadQuery, fingerprint
from .router import CountrySourceRouter
from .service import LeadCollectionService

BBOX = (103.72613079999996, 1.3299808999999998, 103.84691169999996, 1.40041635)
MAPPINGS = [
    {'selector': {'man_made': 'works', 'product': 'concrete'}, 'category': 'concrete_manufacturer'},
    {'selector': {'industrial': 'concrete_plant'}, 'category': 'concrete_manufacturer'},
]
DATABASES = ('leads.sqlite3', 'osm_leads.sqlite3', 'acra_tasks.sqlite3')
# Provisional validation ceiling; NOT proof that Overpass can emit this profile.
TAG_KEYS = {'name', 'name:en', 'man_made', 'product', 'industrial', 'ref:uen'}
ELEMENT_KEYS = {'type', 'id', 'version', 'timestamp', 'lat', 'lon', 'center', 'tags'}


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def protected_snapshot(root: Path) -> dict[str, str]:
    """Hash existing evidence/configuration, never .env or credential material."""
    files = set(root/'data'/name for name in DATABASES)
    for pattern in ('config/**/*.yaml', 'docs/architecture/**/*.md', 'data/authorizations/**/*.json',
                    'src/**/*.py', 'scripts/*.py', 'tests/*.py', 'TASK*.md', 'M1*.md'):
        files.update(root.glob(pattern))
    for path in (root/'data/diagnostics').rglob('*.json'):
        if not path.name.startswith('m1_1') and 'm1_1' not in path.parts:
            files.add(path)
    return {str(p.relative_to(root)): _hash(p) for p in sorted(files) if p.is_file()}


def database_snapshot(path: Path) -> dict:
    """No constructors, backups, schema changes or missing-file creation."""
    with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as con:
        con.execute('PRAGMA query_only=ON')
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        counts = {t: con.execute('SELECT count(*) FROM "' + t.replace('"', '""') + '"').fetchone()[0]
                  for t in tables}
        return dict(sha256=_hash(path), revision=con.execute('SELECT version_num FROM alembic_version').fetchone()[0],
            integrity=con.execute('PRAGMA integrity_check').fetchone()[0],
            foreign_key_errors=len(con.execute('PRAGMA foreign_key_check').fetchall()), counts=counts)


def plan(root: Path) -> dict:
    """Pin the proposed scope; no execution or authorization hash is minted."""
    root = Path(root).resolve()
    policy = OnlinePolicy.model_validate(yaml.safe_load((root/'config/source_reliability.yaml').read_text(encoding='utf-8')))
    endpoint = next(e for e in policy.endpoints if e.id == policy.selected_endpoint)
    router = CountrySourceRouter(root/'config', root/'data/leads.sqlite3')
    preview = router.plan(CollectionScope(country_code='SG', region='sg_west_tile8',
        industries=['ready_mix_concrete_manufacturer']))
    region = router.config.regions['sg_west_tile8']
    if tuple(region.bbox) != BBOX or router.providers.providers['osm'].options['endpoint'] != endpoint.url:
        raise ValueError('trial_scope_changed')
    # Inspect the real builder, without sending its unsafe legacy output.
    legacy = overpass_query(BBOX, 25, MAPPINGS)
    proposed = dict(kind='m1_1_osm_admission_draft_v1', country='SG', region='sg_west_tile8',
        bbox=list(BBOX), selectors=[x['selector'] for x in MAPPINGS], endpoint=endpoint.url,
        endpoint_id=endpoint.id, endpoint_review=endpoint.use_review, method='POST',
        limits=dict(http_attempts=1, received_bytes=1048576, processed_elements=100,
            retries=0, pages=1, fallback_sources=0, estimated_usd=0),
        timeout_seconds=dict(query=25, http=30), redirects=False, tls_validation=True,
        attribution='© OpenStreetMap contributors', license='ODbL-1.0',
        requested_tag_ceiling=sorted(TAG_KEYS), projected_wire_profile='unverified_not_executable',
        parent_plan_hash=preview.scope_hash, source_version=None,
        legacy_output_audit=dict(contributor_metadata_requested='out meta' in legacy,
            unrestricted_tags_requested=True, query_executable=False))
    return dict(**proposed, scope_hash=fingerprint(proposed), execution_ready=False,
        planning_only=True, actual_requests=0, authorization_id=None, execution_id=None,
        authorization_created=False)


def preflight(root: Path) -> dict:
    """Inspect retained real data and quota read-only; unknowns stay blockers."""
    root = Path(root).resolve()
    proposed = plan(root)
    databases = {name: database_snapshot(root/'data'/name) for name in DATABASES}
    app = LeadCollectionService(root/'data/leads.sqlite3', root/'data/osm_leads.sqlite3', config_dir=root/'config')
    registry = app.query(LeadQuery(country_code='SG', provider='sg_acra'))
    maps = app.query(LeadQuery(country_code='SG', provider='osm'))
    candidates = [dict(candidate_id=r.candidate_id, name=r.fields.get('company_name'),
        registration=r.registration, source_version=r.source_version, confirmations=r.confirmations,
        suggestions=len(app.suggestions(r.candidate_id))) for r in registry.items]
    usage = usage_snapshot(root/'data/leads.sqlite3')['providers'].get('osm', {})
    cap = CountrySourceRouter(root/'config', root/'data/leads.sqlite3').providers.limits['osm']
    reasons = ['current_endpoint_policy_unconfirmed', 'purpose_rights_review_required',
        'server_projection_protocol_unverified', 'new_trial_authorization_required',
        'formal_database_writes_not_authorized', 'sg_source_scope_not_enabled']
    if usage.get('daily_requests', 0) >= cap.max_requests_per_day:
        reasons.append('provider_daily_quota')
    if any(d['integrity'] != 'ok' or d['foreign_key_errors'] for d in databases.values()):
        reasons.append('database_integrity_failed')
    revisions = dict(zip(DATABASES, ('0007', 'osm0001', 'acra_batch0002')))
    if any(databases[name]['revision'] != expected for name, expected in revisions.items()):
        reasons.append('database_revision_requires_review')
    return dict(stage='offline_preflight', actual_requests=0, databases_modified=False,
        offline_checks_passed=not any(r in reasons for r in ('database_integrity_failed', 'database_revision_requires_review')),
        execution_ready=False, blocked_reasons=reasons, plan=proposed, databases=databases,
        environment=environment_snapshot(), usage=dict(osm=usage, reservation_created=False),
        existing_data=dict(acra_candidates=len(candidates), candidates=candidates,
            sg_osm_elements=maps.total, sg_osm_partial=maps.partial,
            persistent_relationships=len(app.relationships()), facilities_in_bbox='unknown',
            candidate_operates_in_bbox='unknown'))


def prepare(root: Path, directory: Path) -> dict:
    """Exclusive proposal only. No standing/single-use grant or quota reservation."""
    checked = preflight(root)
    if not checked['offline_checks_passed']:
        raise ValueError('trial_offline_preflight_failed')
    # Do not duplicate registry content into run diagnostics. Inspect it through
    # the existing rights-aware query/evidence service instead.
    checked.get('existing_data', {}).pop('candidates', None)
    value = dict(stage='prepared_draft', proposal_id=str(uuid4()),
        prepared_at=datetime.now(timezone.utc).isoformat(), planning_only=True,
        authorization_created=False, authorization_id=None, execution_id=None, actual_requests=0,
        plan=plan(root), preflight=checked, protected=protected_snapshot(root))
    directory.mkdir(parents=True, exist_ok=True)
    _write(directory/'prepared.json', value, exclusive=True)
    return value


def verify(root: Path, directory: Path) -> dict:
    """Verify only a preparation packet; never infer an unrecorded live success."""
    path = directory/'prepared.json'
    if not path.is_file():
        return dict(stage='offline_verify', prepared=False, actual_requests=0, execution_ready=False)
    value = json.loads(path.read_text(encoding='utf-8'))
    current = protected_snapshot(root)
    changed = [p for p, h in value['protected'].items() if current.get(p) != h]
    return dict(stage='offline_verify', prepared=True, proposal_id=value['proposal_id'],
        plan_unchanged=value['plan'] == plan(root), history_unchanged=not changed,
        changed_protected_files=changed, actual_requests=0, authorization_created=False,
        execution_ready=False, real_execution_implemented=False)


def execute(root: Path, directory: Path) -> dict:
    """Fail closed: flags, a draft or environment permission cannot admit a source.

    No Transport/ledger is instantiated here. After reviewed wire/policy evidence
    and fresh approval, a follow-up must bind the existing one-shot executor and
    UsageLedger at its current authority, not turn this packet into a grant.
    """
    return dict(stage='execute', status='blocked_source_admission', actual_requests=0,
        authorization_created=False, databases_modified=False, execution_ready=False,
        blocked_reasons=['current_endpoint_policy_unconfirmed', 'purpose_rights_review_required',
            'server_projection_protocol_unverified', 'new_trial_authorization_required'],
        receipt_kind='blocked_preflight_not_an_execution_receipt')


def validate_projected_response(value: dict) -> SearchBatch:
    """Offline acceptance ceiling for a future reviewed projection, not a wire implementation.

    Reject extra fields (including beyond the processing cap); do not claim this
    prevents receipt of data. Only server output minimization can do that. Reuse
    adapt_osm after validation; no new adapter, classifier, store or rights grant.
    """
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False).encode('utf-8')
        if len(encoded) > 1048576 or set(value) - {'version', 'generator', 'osm3s', 'elements'}:
            raise ValueError
        version = value['osm3s']['timestamp_osm_base']
        if not isinstance(version, str) or len(version) > 40 or datetime.fromisoformat(version.replace('Z', '+00:00')).tzinfo is None:
            raise ValueError
        if set(value['osm3s']) - {'timestamp_osm_base', 'copyright'} or not isinstance(value['elements'], list):
            raise ValueError
        elements = value['elements']
        for raw in elements:
            if not isinstance(raw, dict) or set(raw) - ELEMENT_KEYS:
                raise ValueError
            if raw.get('type') not in {'node', 'way', 'relation'} or type(raw.get('id')) is not int or raw['id'] <= 0:
                raise ValueError
            tags = raw['tags']
            if not isinstance(tags, dict) or set(tags) - TAG_KEYS or any(not isinstance(v, str) or len(v) > 500 for v in tags.values()):
                raise ValueError
            if not any(all(tags.get(k) == v for k, v in item['selector'].items()) for item in MAPPINGS):
                raise ValueError
            point = raw if raw['type'] == 'node' else raw['center']
            if raw['type'] != 'node' and set(point) != {'lat', 'lon'}:
                raise ValueError
            lat, lon = point['lat'], point['lon']
            if type(lat) not in {int, float} or type(lon) not in {int, float} or not (BBOX[0] <= lon <= BBOX[2] and BBOX[1] <= lat <= BBOX[3]):
                raise ValueError
            if 'version' in raw and (type(raw['version']) is not int or raw['version'] <= 0):
                raise ValueError
            if 'timestamp' in raw and (not isinstance(raw['timestamp'], str) or len(raw['timestamp']) > 40
                    or datetime.fromisoformat(raw['timestamp'].replace('Z', '+00:00')).tzinfo is None):
                raise ValueError
        candidates = [adapt_osm(raw, 'SG', 'sg_west_tile8', MAPPINGS) for raw in elements[:100]]
        return SearchBatch(candidates=candidates, returned=len(elements), decoded_bytes=len(encoded),
            truncated=len(elements) > 100, exhaustive=False, queries=0,
            source_version=version, scope='osm_selected_tags_rectangle')
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        raise ValueError('projected_response_rejected') from None
