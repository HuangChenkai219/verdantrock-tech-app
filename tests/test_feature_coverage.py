"""Bookkeeping gates must fail closed without running providers or opening databases."""
from copy import deepcopy
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location('feature_coverage',Path(__file__).parents[1]/'scripts/feature_coverage.py')
coverage=importlib.util.module_from_spec(spec)
spec.loader.exec_module(coverage)


def test_product_register_requires_scoped_acceptance_and_preserves_reference_ids():
    catalog, _ = fixture()
    feature = catalog['features'][0]
    feature['module'] = '线索查询'
    report = 'docs/acceptance/d-series/D1_4A_ACCEPTANCE.md'
    feature['requirements'].append(report)
    catalog['product_register'] = {'schema_version': 1, 'reviewed_on': '2026-12-07'}
    assert coverage.product_state(feature) == 'IMPLEMENTED'
    feature['product'] = {'acceptance': {'scope': 'Windows 隔离读取', 'report': report,
                                         'path': 'proof.json', 'pointer': '/checks/read'}}
    assert coverage.validate_register(catalog) == []
    assert coverage.product_state(feature) == 'COMPLETED'
    feature['product']['acceptance']['pointer'] = '/checks/other-feature'
    assert 'matching native assertion' in coverage.validate_register(catalog)[0]
    feature['product'] = {'reference_reason': '旧模板，当前需求另行登记。'}
    view = coverage.render_register(catalog)
    assert '计划功能 **0 项**' in view and '`LEAD-READ`' in view


def test_product_status_distinguishes_partial_planning_and_blockers():
    feature = {'backend_status': 'missing', 'ui_status': 'mock', 'wiring': 'not_wired'}
    assert coverage.product_state(feature) == 'PLANNED'
    feature['backend_status'] = 'implemented'
    assert coverage.product_state(feature) == 'PARTIAL'
    feature['product'] = {'blocker': '来源权限不足'}
    assert coverage.product_state(feature) == 'BLOCKED'
    feature['product'] = {'verification_gap': '当前运行证据不足'}
    assert coverage.product_state(feature) == 'UNKNOWN'

def fixture():
    feature={'id':'LEAD-READ','backend_status':'implemented','ui_status':'wired','wiring':'wired',
             'production':'not_authorized','e2e':'historical_native','evidence':[{'path':'proof.json','pointer':'/checks/read','value':True}],
             'apis':['GET /v1/leads'],'backend':['service.py'],'requirements':['user:read'],'issue':'','priority':'P1','task':'D1.3',
             'module':'leads','name':'read','description':'read','page':'/leads/database','entry':'refresh','permission':'server RBAC'}
    live={'controls':[{'id':'desktop:c:1','signature':'c'}],'apis':{'GET /v1/leads':'a'},'sources':{'service.py':'s'},'requirements':{'requirements.md':'r'}}
    catalog={'user_requirements':{'user:read':'explicit user read requirement'},'features':[feature],'controls':{'desktop:c:1':{'feature':'LEAD-READ','status':'wired','signature':'c'}},'apis':{'GET /v1/leads':{'features':['LEAD-READ'],'signature':'a'}},'sources':{'service.py':{'features':['LEAD-READ'],'signature':'s'}},'requirements':{'requirements.md':{'features':['LEAD-READ'],'signature':'r'}}}
    return catalog,live

def check(catalog,live):
    return coverage.validate(catalog,live,exists=lambda p:True,read_json=lambda p:{'checks':{'read':True}})

def test_valid_mapping_is_bookkeeping_pass_only():
    assert check(*fixture())==[]

def test_unknown_and_changed_control_fail():
    c,l=fixture();l['controls'].append({'id':'desktop:new:1','signature':'new'})
    assert any('control' in e for e in check(c,l))
    c,l=fixture();l['controls'][0]['signature']='changed'
    assert any('control' in e for e in check(c,l))

def test_new_api_and_backend_and_requirement_require_review():
    for surface in ('apis','sources','requirements'):
        c,l=fixture();l[surface]['new']='changed'
        assert any(surface in e for e in check(c,l))

def test_changed_api_schema_fails_even_same_http_path():
    c,l=fixture();l['apis']['GET /v1/leads']='changed DTO'
    assert any('apis' in e for e in check(c,l))

def test_mock_cannot_be_promoted_by_http200_or_route():
    c,l=fixture();c['features'][0]['ui_status']='mock'
    assert any('mock' in e for e in check(c,l))

def test_native_claim_requires_asserted_evidence_not_file_existence():
    c,l=fixture();c['features'][0]['evidence'][0]['value']=False
    assert any('evidence' in e for e in check(c,l))
    c,l=fixture();c['features'][0]['evidence']=[]
    assert any('evidence' in e for e in check(c,l))

def test_unknown_receipt_pointer_fails():
    c,l=fixture();c['features'][0]['evidence'][0]['pointer']='/checks/absent'
    assert any('evidence' in e for e in check(c,l))

def test_production_authorization_never_inferred():
    c,l=fixture();c['features'][0]['production']='authorized'
    assert any('production' in e for e in check(c,l))

def test_removed_control_and_invalid_feature_reference_fail():
    c,l=fixture();l['controls']=[]
    assert any('control' in e for e in check(c,l))
    c,l=fixture();c['controls']['desktop:c:1']['feature']='nonexistent'
    assert any('feature' in e for e in check(c,l))

def test_wired_requires_api_and_server_source():
    c,l=fixture();c['features'][0]['apis']=[]
    assert any('wired' in e for e in check(c,l))

def test_csv_cells_cannot_inject_formula():
    for value in ['=HYPERLINK("x")',' +1','\t@SUM(A1)','-1']:
        assert coverage.csv_cell(value).startswith("'")

def test_inconsistent_backend_and_ui_cannot_claim_wired():
    for field,value in [('backend_status','missing'),('backend_status','in_progress'),('ui_status','blocked')]:
        c,l=fixture();c['features'][0][field]=value
        assert any('wired' in e for e in check(c,l))

def test_mock_unwired_cannot_borrow_generic_native_evidence():
    c,l=fixture();f=c['features'][0];f['ui_status']='mock';f['wiring']='not_wired';c['controls']['desktop:c:1']['status']='mock'
    assert any('native evidence' in e for e in check(c,l))

def test_invented_requirement_fails_even_when_file_exists():
    for source in ['invented-requirement.md','user:invented']:
        c,l=fixture();c['features'][0]['requirements']=[source]
        assert any('requirement' in e for e in check(c,l))

def test_cli_and_route_regression_are_detected():
    c,l=fixture();l['cli']=[{'id':'cli:new','signature':'new'}];c['cli']={}
    assert any('cli' in e for e in check(c,l))
    c,l=fixture();l['routes']={'desktop':['/missing'],'template':['/kept']};l['navigation']={'desktop':['/onlyone'],'template':['/a','/b']}
    assert any('routes' in e for e in check(c,l))


def test_desktop_launcher_native_harness_and_permissions_are_change_surfaces():
    root=Path(__file__).parents[1]
    paths={p.relative_to(root).as_posix() for p in coverage.source_extras(root)}
    assert {'desktop/scripts/launch-d13.ps1','desktop/scripts/verify-d14b.mjs',
            'desktop/src-tauri/build.rs','desktop/src-tauri/capabilities/main.json',
            'desktop/tests/export-flow.test.mjs','tests/test_d14b_export.py',
            'desktop/src-tauri/permissions/autogenerated/api_config.toml',
            'desktop/src-tauri/Cargo.lock','desktop/package-lock.json'} <= paths


def test_worker_schema_migrations_are_reviewed_change_surfaces():
    paths={p.relative_to(coverage.ROOT).as_posix() for p in coverage.source_extras(coverage.ROOT)}
    assert {'worker_migrations/env.py','worker_migrations/versions/worker0004_safe_controls.py',
        'worker_migrations/versions/worker0005_collection_control.py'}<=paths
    c,l=fixture();name='worker_migrations/versions/worker0005_collection_control.py'
    c['sources'][name]={'features':['LEAD-READ'],'signature':'reviewed'}
    l['sources'][name]='unreviewed migration change'
    assert any('sources' in e and name in e for e in check(c,l))


def test_schema_form_spread_attributes_expose_locked_state_and_dynamic_field_name():
    live=coverage.inventory()
    fields=[c for c in live['controls'] if c['scope']=='desktop' and c['file']=='src/api/ConfigurationForm.tsx' and c['tag'] in {'input','select','textarea'}]
    assert fields and all(c['attributes'].get('disabled')=='{locked}' for c in fields)
    assert all('p.prefix' in c['attributes'].get('aria-label','') for c in fields)

def test_generated_markdown_goes_to_acceptance_without_moving_csv_authority():
    assert coverage.report_path('FEATURE_MATRIX.md')==coverage.ROOT/'docs/acceptance/platform/generated/FEATURE_MATRIX.md'
    assert coverage.report_path('FEATURE_MATRIX.csv')==coverage.OUT/'FEATURE_MATRIX.csv'
