"""Provision the DEV_LOCAL ACRA C review sidecars without enabling reception."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
from hashlib import file_digest
import json
from pathlib import Path
from shutil import copyfile
import sqlite3
from tempfile import TemporaryDirectory

from alembic import command
from alembic.config import Config

import d4_workspaces as workspaces
from dev_acra_c_pilot import _authority
from dev_local_owner import DevLocalOwner
from verdantrock_leads.b2b_sources.acra.batch import BatchStore
from verdantrock_leads.b2b_sources.acra.filtered_transport import download_body
from verdantrock_leads.b2b_sources.acra.isolated_candidates import CandidateStore, FILENAME
from verdantrock_leads.b2b_sources.acra.pilot_rights import CandidateObservationRights
from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsError, RightsRegistry
from verdantrock_leads.worker.acra_pilot import DATASET_ID, LIVE_ACRA_C_ENABLED, PILOT_PROTOCOL_DB
from verdantrock_leads.worker.observed_live import approved_store_seal
from windows_dev import DEV_LOCAL_PACKAGE, PROFILE, ROOT, artifact_path, check_artifact, local_workspace, validate_local


DEPLOYMENT = 'acra-c-review-v1'
MANIFEST = 'review-binding.json'
PROTOCOL_REVISION = 'acra_batch0003'
FIXTURE = ROOT / '.pytest-tmp' / 'oss015214-native-fixture'
FIXTURE_PREFIX = '[合成验收] '
PACKAGE = 'desktop/artifacts/windows/dev-local/oss-01.5.2.14/verdantrock-desktop.exe'


def sha256(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def read_db(path):
    path = workspaces.safe_path(path)
    if not path.is_file() or any(Path(str(path) + suffix).exists() for suffix in ('-wal', '-shm', '-journal')):
        raise ValueError('acra_review_store_unavailable')
    return closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True))


def inspect(path):
    with read_db(path) as db:
        integrity = db.execute('PRAGMA integrity_check').fetchall()
        if integrity != [('ok',)] or db.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('acra_review_database_integrity')
        tables = [name for name, in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        counts = {name: db.execute('SELECT count(*) FROM "' + name.replace('"', '""') + '"').fetchone()[0]
                  for name in tables}
        revision, = db.execute('SELECT version_num FROM alembic_version').fetchone()
        result = dict(path=str(path), sha256=sha256(path), revision=revision, integrity='ok',
                      foreign_key_violations=0, counts=counts)
        if 'acra_candidates' in counts:
            indexes = db.execute("SELECT name FROM pragma_index_list('acra_candidates') WHERE [unique]=1").fetchall()
            if not any(db.execute('SELECT name FROM pragma_index_info(?)', index).fetchall() == [('uen',)]
                       for index in indexes):
                raise ValueError('acra_review_uen_constraint')
            result['uen_unique'] = True
        if 'acra_c_candidate_schema' in counts:
            result['candidate_revision'], result['candidate_authority'] = db.execute(
                'SELECT revision,authority_id FROM acra_c_candidate_schema').fetchone()
        if 'datasets' in counts:
            result['catalog'] = db.execute('SELECT dataset_id,shard,enabled,synthetic FROM datasets').fetchall()
        return result


def require_empty(report):
    if (report['revision'] != '0007' or not report.get('uen_unique')
            or any(count for table, count in report['counts'].items() if table != 'alembic_version')):
        raise ValueError('acra_review_original_not_empty')


def reopen_stores(target, binding, management=None):
    target = workspaces.safe_path(target)
    manifest = workspaces.read_json(target / MANIFEST)
    if manifest.get('binding') != binding or manifest.get('schema') != DEPLOYMENT:
        raise ValueError('acra_review_binding_mismatch')
    candidate = target / FILENAME
    protocol = target / PILOT_PROTOCOL_DB
    if CandidateStore(candidate).installed() != manifest['candidate_authority']:
        raise ValueError('acra_review_binding_mismatch')
    hashes=dict(candidate_sha256=manifest['candidate_sha256'],protocol_sha256=manifest['protocol_sha256'])
    stores=dict(candidate=candidate,protocol=protocol,content_enabled=False,provisioned_hashes=hashes)
    registry=RightsRegistry(management,review_binding(binding,stores)) if management is not None else None
    if registry is not None:
        stores['observed_seal']=approved_store_seal(registry,hashes)
    if not stores.get('observed_seal') and any(
            sha256(workspaces.safe_path(stores[key]))!=hashes[key+'_sha256'] for key in ('candidate','protocol')):
        raise ValueError('acra_review_binding_mismatch')
    return stores


def provision_stores(target, original_candidate, binding):
    target = workspaces.safe_path(target)
    if target.is_dir():
        reopen_stores(target, binding)
        return workspaces.read_json(target / MANIFEST)
    initial = inspect(original_candidate)
    require_empty(initial)
    staging_root = workspaces.safe_path(ROOT / '.pytest-tmp')
    staging_root.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix='acra-review-', dir=staging_root) as temporary:
        staged = Path(temporary) / DEPLOYMENT
        backup = staged / 'backup' / FILENAME
        backup.parent.mkdir(parents=True)
        with read_db(original_candidate) as source, closing(sqlite3.connect(backup)) as destination:
            source.backup(destination)
            if list(source.iterdump()) != list(destination.iterdump()):
                raise ValueError('acra_review_backup_mismatch')
        require_empty(inspect(backup))
        candidate = staged / FILENAME
        copyfile(backup, candidate)
        authority = CandidateStore.initialize_fixture(candidate).installed()

        protocol = staged / PILOT_PROTOCOL_DB
        store = BatchStore(protocol)
        store.initialize()
        # The new empty store uses the existing Alembic revision. The historical
        # file and its grants are outside this path and never passed to upgrade.
        migration = Config()
        migration.set_main_option('script_location', str(ROOT / 'acra_batch_migrations'))
        migration.set_main_option('sqlalchemy.url', 'sqlite:///' + protocol.as_posix())
        command.upgrade(migration, PROTOCOL_REVISION)
        store.import_catalog([dict(dataset_id=DATASET_ID, shard='C',
            name="ACRA Information on Corporate Entities ('C')", source_version=None)], source='official_page')
        candidate_info, protocol_info = inspect(candidate), inspect(protocol)
        if (not authority or protocol_info['revision'] != PROTOCOL_REVISION
                or protocol_info['catalog'] != [(DATASET_ID, 'C', 0, 0)]
                or any(value for key, value in protocol_info['counts'].items() if key not in {'alembic_version', 'datasets'})):
            raise ValueError('acra_review_store_invariant')
        if sha256(original_candidate) != initial['sha256']:
            raise ValueError('acra_review_source_drift')
        manifest = dict(schema=DEPLOYMENT, binding=binding, candidate_authority=authority,
                        candidate_sha256=candidate_info['sha256'], protocol_sha256=protocol_info['sha256'],
                        backup_sha256=sha256(backup), original_candidate_sha256=initial['sha256'])
        workspaces.atomic_json(staged / MANIFEST, manifest)
        staged.rename(target)
    reopen_stores(target, binding)
    return manifest


def workspace_binding(directory, connection, *, background=False):
    if LIVE_ACRA_C_ENABLED or directory != local_workspace(create=False):
        raise ValueError('acra_review_workspace_mismatch')
    owner = DevLocalOwner(directory, read_only=True)
    if background:
        with owner.service.connect() as con:
            employee=owner._current(con)
        if not employee:
            raise ValueError('acra_review_owner_scope')
    else:
        employee=owner.require_existing(connection)
    if 'SG' not in employee['value']['countries']:
        raise ValueError('acra_review_owner_scope')
    authority, _, _ = _authority(owner, None)
    return dict(workspace_id=directory.name[5:], owner_id=employee['id'], worker_authority=authority,
                management_path=str(owner.service.path), worker_path=str(directory / 'worker.sqlite3'))


def actual_stores(directory, connection, *, background=False):
    target = workspaces.safe_path(directory / DEPLOYMENT)
    if not target.exists():
        return None
    binding=workspace_binding(directory, connection,background=background)
    owner=DevLocalOwner(directory,read_only=True)
    stores=reopen_stores(target,binding,owner.service)
    stores['rights_registry']=RightsRegistry(owner.service,review_binding(binding,stores))
    return stores


def review_binding(binding, stores):
    return dict(workspace_id=binding['workspace_id'],worker_authority=binding['worker_authority'],
                candidate=str(stores['candidate']),protocol=str(stores['protocol']),
                candidate_authority=CandidateStore(stores['candidate']).installed())


def fixture_stores():
    candidate, protocol = (workspaces.safe_path(FIXTURE / name) for name in (FILENAME, PILOT_PROTOCOL_DB))
    with read_db(candidate) as db, BatchStore(protocol).connect() as batch:
        labels = db.execute("SELECT json_extract(dto_json,'$.entity_name') FROM acra_observations").fetchall()
        catalog = [tuple(row) for row in batch.execute(
            "SELECT dataset_id,shard,synthetic FROM datasets WHERE shard='C' OR dataset_id=?", (DATASET_ID,))]
        if (not labels or any(not isinstance(label, str) or not label.startswith(FIXTURE_PREFIX) for label, in labels)
                or db.execute('SELECT 1 FROM companies LIMIT 1').fetchone()
                or catalog != [(DATASET_ID, 'C', 1)]):
            raise ValueError('acra_review_fixture_rejected')
    return {'candidate': candidate, 'protocol': protocol, 'content_enabled': True}


def rights_status(directory, registry=None):
    """Report historical scope/expiry without issuing, extending or copying it."""
    now = datetime.now(timezone.utc)
    scopes = []
    with read_db(directory / 'management.sqlite3') as db:
        rows = db.execute("SELECT result FROM commands WHERE json_type(result, '$.scope.observation_rights')='object'")
        for result, in rows:
            result = json.loads(result)
            scope = result['scope']
            try:
                rights = CandidateObservationRights.model_validate(scope['observation_rights'])
                deadline = min(rights.grant.expires_at, datetime.fromisoformat(scope['retention_until']),
                               datetime.fromisoformat(scope['expires_at']))
            except (KeyError, TypeError, ValueError):
                continue
            expected = download_body(live_company_only=True)
            scopes.append(dict(pilot=scope.get('pilot'), dataset_matches=scope.get('dataset_id') == DATASET_ID,
                projection_matches=scope.get('columns') == expected['columnNames'],
                filters_match=scope.get('filters') == expected['filters'], retention_until=scope['retention_until'],
                scope_valid_until=deadline.isoformat(), time_current=rights.grant.reviewed_at <= now < deadline,
                active_for_deployment=False))
    if registry is not None:
        try:
            current=registry.require()
        except RightsError:
            pass
        else:
            return dict(status='APPROVED',historical_scopes=scopes,current_revision=current.revision_id,
                        review_expires_at=current.review_expires_at.isoformat(),
                        retention=current.terms.retention.model_dump(),content_enabled=True,execution_authorized=False)
    return dict(status='BLOCKED', historical_scopes=scopes, current_revision=None, retention_until=None,
                content_enabled=False, dpapi_policy='existing sealed envelope and earliest deadline',
                reason='no_current_rights_bound_to_new_review_sidecars')


def update_profile(*, restore=False):
    """Switch only the supported path/digest pair. Keep the previous EXE and its pin."""
    executable = workspaces.safe_path(ROOT / PACKAGE)
    backup = executable.with_name('windows-dev.previous.json')
    with workspaces.file_lock(workspaces.base_path() / 'windows-dev-launch.lock'):
        current = check_artifact()
        if restore:
            if current.get('desktop_path') != PACKAGE:
                raise ValueError('acra_review_rollback_target_mismatch')
            previous = workspaces.read_json(backup)
            if (previous.get('desktop_path') != DEV_LOCAL_PACKAGE
                    or sha256(workspaces.safe_path(artifact_path(previous))) != previous.get('desktop_sha256')
                    or {k: v for k, v in previous.items() if k not in {'desktop_path', 'desktop_sha256'}}
                    != {k: v for k, v in current.items() if k not in {'desktop_path', 'desktop_sha256'}}):
                raise ValueError('acra_review_rollback_pin_mismatch')
            workspaces.atomic_json(PROFILE, previous)
        else:
            if current.get('desktop_path') != DEV_LOCAL_PACKAGE:
                raise ValueError('acra_review_desktop_pin_unexpected')
            with executable.open('rb') as stream:
                if stream.read(2) != b'MZ':
                    raise ValueError('acra_review_desktop_not_windows_pe')
            if not backup.exists():
                with backup.open('xb') as stream:
                    stream.write(PROFILE.read_bytes())
            if workspaces.read_json(backup) != current:
                raise ValueError('acra_review_profile_backup_mismatch')
            workspaces.atomic_json(PROFILE, current | dict(desktop_path=PACKAGE, desktop_sha256=sha256(executable)))
        return check_artifact()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--provision', action='store_true')
    action.add_argument('--activate-desktop', action='store_true')
    action.add_argument('--restore-desktop-profile', action='store_true')
    args = parser.parse_args()
    check_artifact()
    directory = local_workspace(create=False)
    connection = validate_local(directory)
    binding = workspace_binding(directory, connection)
    if args.activate_desktop or args.restore_desktop_profile:
        print(json.dumps(update_profile(restore=args.restore_desktop_profile), ensure_ascii=False, indent=2))
        return
    old_protocol = inspect(directory / PILOT_PROTOCOL_DB)
    if old_protocol['catalog'] != [(DATASET_ID, 'C', 0, 0)]:
        raise ValueError('acra_review_protocol_scope')
    if args.provision:
        with (workspaces.file_lock(directory / 'acra-c-pilot-readiness.lock'),
              workspaces.file_lock(directory / 'd4-start.lock'), workspaces.file_lock(directory / 'd4-run.lock')):
            run = workspaces.read_run(directory)
            if (run and workspaces.process_owned(run, directory)) or workspaces.foreign_running(directory):
                raise ValueError('acra_review_backend_active')
            provision_stores(directory / DEPLOYMENT, directory / FILENAME, workspace_binding(directory, connection))
    stores = actual_stores(directory, connection)
    if inspect(directory / PILOT_PROTOCOL_DB)['sha256'] != old_protocol['sha256']:
        raise ValueError('acra_review_historical_protocol_drift')
    print(json.dumps(dict(binding=binding, old_protocol=old_protocol, rights=rights_status(directory,stores['rights_registry'] if stores else None),
        sidecars={key: inspect(stores[key]) for key in ('candidate', 'protocol')} if stores else None,
        network_requests=0, worker_started=False), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    raise SystemExit(main())
