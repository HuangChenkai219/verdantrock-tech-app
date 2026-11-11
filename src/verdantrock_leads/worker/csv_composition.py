"""Dormant CSV composition using the original authority, ledger and ingress.

No network, grant issuance, policy switch, publication or run is performed.
Real sources stay closed until a separately approved governance activation
and its real identity/decision integration are implemented and verified.
"""
from pathlib import Path
import sqlite3
from ..api.auth import ApiError
from ..lead_collection.acra_csv import CsvReception
from ..lead_collection.business_ingress import BusinessIngress
from ..management.publication import PublicationService
from .csv_acra_provider import CsvAcraProvider, CsvAcraRegistry
from .service import WorkerService


def compose_csv(*, management, worker_path, database, config_dir, capture_id, initialize=False):
    source = CsvReception(management, capture_id, config_dir=config_dir)
    if not source.synthetic:
        raise ValueError('single_owner_governance_not_active')
    root = management.path.resolve().parent
    database, worker_path = Path(database), Path(worker_path)
    for path, name in ((database, 'leads.sqlite3'), (worker_path, 'worker.sqlite3')):
        if (path.is_symlink() or path.resolve() != root / name or not path.is_file()
                or path.stat().st_nlink != 1):
            raise ValueError('isolated_csv_composition_required')
    # Validate the existing authority before any optional target DDL.
    worker = WorkerService(worker_path)
    with source.admission_guard():
        # Check the publication recovery barrier under the same management
        # lock, BEFORE the original initializer commits any target metadata.
        con = source._admission_con
        if con.execute("SELECT 1 FROM objects WHERE kind='lifecycle_recovery' LIMIT 1").fetchone():
            raise ApiError('management_recovery_required', 403)
        with sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True) as con:
            con.execute('PRAGMA query_only=ON')
            initialized = con.execute("SELECT 1 FROM sqlite_master WHERE name='business_ingress_meta'").fetchone()
        if initialize and not initialized:
            BusinessIngress.initialize(database, source.snapshot_id, received_source=source)
        adapter = CsvAcraProvider(management=management, database=database,
                                  config_dir=config_dir, capture_id=capture_id)
        worker.provider_registry = CsvAcraRegistry(adapter)
        publication = PublicationService(management, worker, isolated_root=root)
    return dict(worker=worker, adapter=adapter, publication=publication,
                writes_authorized=False, external_requests_enabled=False)
