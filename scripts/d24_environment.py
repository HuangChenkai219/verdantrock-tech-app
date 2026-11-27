"""Synthetic collection composition for the one registered DEV_LOCAL workspace."""
from datetime import timedelta

from verdantrock_leads.api.auth import ApiError, Principal
from verdantrock_leads.lead_collection.contracts import fingerprint
from verdantrock_leads.management.contracts import ConfigurationWrite, EmployeeWrite
from verdantrock_leads.management.identity import FixtureIdentityAdapter
from verdantrock_leads.management.service import ManagementService
from verdantrock_leads.worker.autonomy import CollectionControlService
from verdantrock_leads.worker.autonomy_contracts import OfflineGrant
from verdantrock_leads.worker.service import WorkerService

from d4_workspaces import ROOT, base_path, read_json, workspace_path

PROFILE = 'dev_local_fixture_v1'
DELAY = 5
GRANT_REASON = 'D24 synthetic offline development only'


def registered(directory):
    if not (directory / 'windows-dev-profile.json').exists():
        return False
    from windows_dev import validate_local
    validate_local(directory)
    pointer = read_json(base_path() / 'windows-dev-local.json')
    if pointer != {'profile': 'DEV_LOCAL', 'workspace_id': directory.name[5:]} or workspace_path(pointer['workspace_id']) != directory:
        raise ValueError('dev_local_collection_workspace_mismatch')
    return True


def services(directory):
    worker = WorkerService(directory / 'worker.sqlite3', collection_only=True)
    with worker.store.connect() as con:
        if con.execute('SELECT version_num FROM alembic_version').fetchone()[0] != 'worker0005':
            raise ValueError('dev_local_collection_schema_mismatch')
        source = con.execute("SELECT approved,license_version FROM worker_sources WHERE provider='fixture'").fetchone()
        if source is None or tuple(source) != (1, 'fixture-v1'):
            raise ValueError('dev_local_collection_fixture_mismatch')
    return worker, ManagementService(directory / 'management.sqlite3', isolated_root=directory)


def fixture_operator(management, directory, *, create=False):
    subject = directory.name + '-collection-fixture'
    key = fingerprint(dict(issuer=FixtureIdentityAdapter.issuer, subject=subject))
    with management.connect() as con:
        row = con.execute("SELECT id FROM objects WHERE kind='employee' AND natural_key=?", (key,)).fetchone()
        actor_row = management.get(row['id'], con=con) if row else None
    if actor_row is None and create:
        actor_row = management.bootstrap_employee(EmployeeWrite(issuer=FixtureIdentityAdapter.issuer, subject=subject,
            display_name='DEV_LOCAL · synthetic collection', role='admin', countries=['SG', 'MY']))
    value = actor_row['value'] if actor_row else {}
    if value.get('role') != 'admin' or value.get('countries') != ['SG', 'MY'] or value.get('enabled') is not True:
        raise ValueError('dev_local_collection_operator_unavailable')
    return Principal(employee_id=actor_row['id'], role='admin', countries=['SG', 'MY'])


def _ensure_offline_grant(control, actor):
    """Renew only the fixed zero-network fixture scope after natural expiry."""
    grants = [g for g in control.catalog(actor)['grants']
              if g['employee_id'] == actor.employee_id
              and g['definition']['reason'] == GRANT_REASON
              and g['definition']['provider_ids'] == ['fixture']
              and g['definition']['countries'] == actor.countries
              and all(g['definition'][key] == 0 for key in (
                  'max_requests', 'daily_max_requests', 'max_cost_microusd', 'daily_max_cost_microusd'))]
    latest = grants[0] if grants else None
    now = control.worker.clock()
    if latest:
        end = OfflineGrant.model_validate(latest['definition']).valid_until
        if latest['revoked'] or now < end:
            return
    key = PROFILE + '-grant' if latest is None else PROFILE + '-renew-' + latest['grant_id']
    control.issue_grant(actor, key, OfflineGrant(employee_id=actor.employee_id, countries=actor.countries,
        provider_ids=['fixture'], valid_from=now, valid_until=now + timedelta(days=7), maximum_runs=100,
        max_requests=0, daily_max_requests=0, max_cost_microusd=0, daily_max_cost_microusd=0,
        reason=GRANT_REASON))


def prepare(directory, *, renew_offline=False):
    """Idempotent metadata seed. No business databases or existing queue rows are migrated."""
    if not registered(directory):
        raise ValueError('dev_local_collection_workspace_required')
    worker, management = services(directory)
    with worker.store.connect() as con:
        marker = con.execute('SELECT value FROM worker_meta WHERE key=?', (PROFILE,)).fetchone()
    if marker:
        control, scoped_principal = compose(directory)
        if renew_offline:
            _ensure_offline_grant(control, fixture_operator(management, directory))
        return control, scoped_principal
    actor = fixture_operator(management, directory, create=True)
    control = CollectionControlService(worker, management, config_dir=ROOT / 'config', fixture_step_delay_seconds=DELAY)
    def seed(operation, kind, **value):
        return management.configuration(actor, PROFILE + '-' + operation, [ConfigurationWrite(kind=kind, value=value)])

    industry = 'ready_mix_concrete_manufacturer'
    seed('industry', 'industry', key=industry, name='预拌混凝土 · 合成示例', priority=1)
    for code, name in [('SG', '新加坡'), ('MY', '马来西亚')]:
        seed(code, 'country', code=code, name=name+' · DEV_LOCAL 合成示例')
        parent = seed(code+'-region', 'region', country_code=code, key='d24_'+code.lower()+'_region',
            name=name+' · 合成地区', level='district' if code == 'SG' else 'state')
        seed(code+'-city', 'region', country_code=code, key='d24_'+code.lower()+'_city',
            name=name+' · 合成下级城市', level='city', parent_id=parent['id'])
        seed(code+'-keyword', 'keyword', country_code=code, industry=industry, language='zh-CN',
            terms=['预拌混凝土'], exclusions=['咨询'])
    _ensure_offline_grant(control, actor)
    with worker.store.connect(True) as con:
        con.execute('INSERT INTO worker_meta VALUES (?,?)', (PROFILE, actor.employee_id))
    return compose(directory)


def compose(directory):
    worker, management = services(directory)
    actor = fixture_operator(management, directory)
    with worker.store.connect() as con:
        marker = con.execute('SELECT value FROM worker_meta WHERE key=?', (PROFILE,)).fetchone()
        if marker is None or marker[0] != actor.employee_id:
            raise ValueError('dev_local_collection_profile_mismatch')
    control = CollectionControlService(worker, management, config_dir=ROOT / 'config', bind=False,
        fixture_step_delay_seconds=DELAY)
    parent_id = read_json(directory / 'd14b-employees.json')['admin']

    def scoped_principal(principal):
        if principal.employee_id != parent_id or principal.role != 'admin':
            raise ApiError('scope_forbidden', 403)
        from dev_local_owner import owner_employee

        with management.connect() as con:
            parent = management._actor(con, principal, admin=True)['value']
            owner = owner_employee(management, con)
            if owner:
                if owner['id'] != parent_id:
                    raise ApiError('scope_forbidden', 403)
            elif parent['issuer'] != FixtureIdentityAdapter.issuer or parent['subject'] != directory.name + '-admin':
                raise ApiError('scope_forbidden', 403)
        return actor

    return control, scoped_principal
