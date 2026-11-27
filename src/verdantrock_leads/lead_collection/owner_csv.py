"""Versioned Single Owner CSV admission; legacy dual-review seals unchanged."""
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

from .acra_reception import AcraReception, current_rights
from .acra_csv import _pending, _pending_records, processing_sha, validate_registered_asset
from .contracts import fingerprint
from ..api.auth import ApiError
from ..b2b_sources.acra.models import ACRAEnterprise
from ..b2b_sources.models import RightsGrant

PROTOCOL = 'official_csv_single_owner.v1'


def require_original_asset(workspace, value):
    """Verify the original without parsing or retaining its raw columns."""
    if value['synthetic'] is True:
        return
    validate_registered_asset(value)
    directory = workspace / 'owner-csv'
    path = directory / (value['file_sha256'] + '.csv')
    reference = directory / 'original-path.txt'
    expected_size = value['bytes']
    digest = sha256()
    size = 0
    try:
        if reference.exists() or reference.is_symlink():
            if reference.resolve(strict=True) != reference or not reference.is_file() or reference.stat().st_size > 4096:
                raise ValueError('owner_original_csv_path_invalid')
            with reference.open(encoding='utf-8-sig') as stream:
                lines = stream.read(4097).strip().splitlines()
            if len(lines) != 1:
                raise ValueError('owner_original_csv_path_invalid')
            path = Path(lines[0])
            if not path.is_absolute() or Path(path.anchor) != Path(workspace.anchor) or path.suffix.lower() != '.csv':
                raise ValueError('owner_original_csv_path_invalid')
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError('owner_original_csv_unavailable')
        if path.stat().st_size != expected_size:
            raise ValueError('owner_original_csv_mismatch')
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                size += len(block)
                if size > expected_size:
                    raise ValueError('owner_original_csv_mismatch')
                digest.update(block)
    except OSError:
        raise ValueError('owner_original_csv_unavailable') from None
    except UnicodeError:
        raise ValueError('owner_original_csv_path_invalid') from None
    if size != expected_size or digest.hexdigest() != value['file_sha256']:
        raise ValueError('owner_original_csv_mismatch')


class OwnerCsvReception(AcraReception):
    def __init__(self, management, capture_id, *, config_dir, runtime):
        self.runtime = runtime
        if runtime.service.path.resolve() != management.path.resolve():
            raise ValueError('owner_authority_mismatch')
        super().__init__(management, capture_id, config_dir=config_dir)

    def _payload(self):
        value = super()._payload()
        if value['payload'].get('protocol') != PROTOCOL:
            raise ValueError('owner_csv_protocol_required')
        return value

    def _validate(self, con, *, verify_original=False):
        payload = self._payload()['payload']
        policy = self.runtime.validate_policy(con, payload['owner_policy_id'])
        subject = self.management.get(payload['owner_subject_id'], con=con)
        if subject['kind'] != 'owner_csv_subject' or subject['revision'] != '0':
            raise ValueError('owner_subject_changed')
        value = subject['value']
        if value['subject_sha256'] != fingerprint(value['subject']):
            raise ValueError('owner_subject_changed')
        spec = value['subject']
        if spec['policy_id'] != policy['id'] or spec['policy_revision'] != policy['revision']:
            raise ValueError('owner_policy_changed')
        if spec['processing_sha256'] != processing_sha(): raise ValueError('owner_processing_changed')
        for action, key in (('source_review', 'source_decision_id'), ('seal', 'seal_decision_id')):
            self.runtime.validate_decision(con, payload[key], action, value['subject_sha256'])
        if getattr(self,'execution_decision_id',None) is not None:
            self.runtime.validate_decision(con,self.execution_decision_id,'worker_execution',value['subject_sha256'])
        pending, original = _pending(self.management, spec['pending_id'], con)
        if pending['revision'] != spec['pending_revision'] or pending['value']['sha256'] != spec['pending_sha256']:
            raise ValueError('owner_pending_changed')
        records, grant, config = _pending_records(original, self.config_dir)
        if spec['rights_sha256']!=fingerprint(grant.model_dump(mode='json')) or spec['config_sha256']!=fingerprint(config.model_dump(mode='json')):
            raise ValueError('owner_source_configuration_changed')
        expected = [dict(registry=r.model_dump(mode='json'), grant=grant.model_dump(mode='json')) for r in records]
        if payload['rows'] != expected or payload['synthetic'] != original['synthetic']:
            raise ValueError('owner_source_changed')
        if datetime.fromisoformat(payload['retention_until']) <= datetime.now(timezone.utc):
            raise ValueError('csv_retention_expired')
        # A manual declaration cannot override a denied grant or current rules.
        for row in payload['rows']:
            current_rights(ACRAEnterprise.model_validate(row['registry']), RightsGrant.model_validate(row['grant']), config)
        if verify_original:
            try:
                require_original_asset(self.root, original)
            except ValueError as exc:
                raise ApiError(str(exc), 409) from None
        return payload

    @contextmanager
    def admission_guard(self, *, verify_original=False):
        with self.management.connect(True) as con:
            self._validate(con, verify_original=verify_original)
            self._admission_con = con
            try: yield
            finally: self._admission_con = None

    def _rows(self):
        try:
            if getattr(self, '_admission_con', None) is not None:
                payload = self._validate(self._admission_con)
            else:
                with self.management.connect() as con: payload = self._validate(con)
        except ApiError as error:
            raise ValueError('owner_approval_changed') from error
        for row in payload['rows']:
            yield ACRAEnterprise.model_validate(row['registry']), RightsGrant.model_validate(row['grant'])
