"""Read-only production preparation and executable isolated storage rehearsals.

No CLI switch can initialize production. Physical deployment, trusted operator
identity and OS access-control evidence are still missing production prerequisites.
"""
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3

from ..lead_collection.contracts import fingerprint
from ..worker.store import protect
from .service import ManagementService,REVISION,stamp


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ManagementLifecycle:
    def __init__(self,isolated_root):
        self.root=Path(isolated_root).resolve()
        project=Path(__file__).resolve().parents[3]
        if (project/'data').is_relative_to(self.root): raise ValueError('isolated_root_required')

    def _isolated(self,path):
        path=Path(path).resolve();protect(path)
        if not path.is_relative_to(self.root): raise ValueError('isolated_path_required')
        return path

    def plan(self,path):
        """May describe a future physical path; never creates it or selects a host."""
        path=Path(path).resolve();protect(path)
        current=None;compatible=True
        if path.exists():
            try:
                with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as con:
                    con.execute('PRAGMA query_only=ON')
                    current=con.execute('SELECT version FROM management_version').fetchone()[0]
                    compatible=current==REVISION
            except sqlite3.Error:compatible=False
        value=dict(target=str(path),schema_version=REVISION,current_version=current,compatible=compatible,
            operation='initialize' if not path.exists() else 'verify_noop' if compatible else 'migration_not_supported',
            production_execution_ready=False,physical_deployment='Undecided',
            prerequisites=['trusted_operator_identity','explicit_initialization_approval','private_os_acl_evidence',
                'backup_and_restore_rehearsal','unique_worker_authority_binding','sensitive_storage_and_retention_review'],
            budget_authority_created=False)
        return dict(value,plan_hash=fingerprint(value))

    def initialize_rehearsal(self,path,*,actor,reference):
        if len(reference)<10 or not actor:raise ValueError('operator_reference_required')
        path=self._isolated(path)
        service=ManagementService.create(path,isolated_root=self.root)
        if os.name!='nt':os.chmod(path,0o600)
        with service.connect(True) as con:
            service._audit(con,actor,None,'lifecycle_initialize',detail=dict(reference=reference,synthetic=True))
        return dict(status='isolated_initialized',schema_version=REVISION,production_initialized=False,
            permissions='requires_NTFS_ACL_review' if os.name=='nt' else 'owner_only_file',plan_hash=self.plan(path)['plan_hash'])

    def backup(self,source,target,*,actor):
        source=self._isolated(source);target=self._isolated(target)
        service=ManagementService(source,isolated_root=self.root)
        with target.open('xb'):pass
        try:
            with sqlite3.connect(source.as_uri()+'?mode=ro',uri=True) as origin,sqlite3.connect(target) as backup:
                origin.execute('PRAGMA query_only=ON');origin.backup(backup)
                if backup.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('backup_integrity')
            if os.name!='nt':os.chmod(target,0o600)
            manifest=dict(kind='management_backup_v1',file=str(target),source=str(source),sha256=sha(target),
                version=REVISION,actor=actor,created_at=stamp(),contains_session_hashes=True,contains_budget=False,
                protected_storage_required=True)
            with target.with_suffix(target.suffix+'.manifest.json').open('x',encoding='utf-8') as stream:json.dump(manifest,stream,indent=2)
            with service.connect(True) as con:service._audit(con,actor,None,'lifecycle_backup')
            return manifest
        except BaseException:
            # Preserve failed artifacts for inspection. Never restore an older
            # business/Worker database as a side effect of backup failure.
            raise

    def restore(self,manifest,target,*,actor):
        source=self._isolated(manifest['file']);target=self._isolated(target)
        if manifest['kind']!='management_backup_v1' or manifest['version']!=REVISION or sha(source)!=manifest['sha256']:
            raise ValueError('backup_manifest_mismatch')
        with target.open('xb'):pass  # An existing database is never overwritten.
        with sqlite3.connect(source.as_uri()+'?mode=ro',uri=True) as backup,sqlite3.connect(target) as restored:
            backup.execute('PRAGMA query_only=ON');backup.backup(restored)
            if restored.execute('SELECT version FROM management_version').fetchone()[0]!=REVISION:
                raise ValueError('unsupported_management_version')
            restored.execute('UPDATE management_version SET bound_path=?',(str(target),))
            restored.execute('UPDATE sessions SET revoked=1')
        service=ManagementService(target,isolated_root=self.root)
        with service.connect(True) as con:
            service._insert(con,'lifecycle_recovery',actor,dict(status='needs_reconciliation',budget_restored=False,
                reason='Compare worker authority, identity lifecycle, publications and revocations before reactivation'))
            service._audit(con,actor,None,'lifecycle_restore',detail=dict(sessions_revoked=True,budget_restored=False))
        if os.name!='nt':os.chmod(target,0o600)
        return dict(status='restored_isolated_copy',integrity='ok',sessions_revoked=True,
            requires_authority_reconciliation=True,budget_restored=False,production_initialized=False)
