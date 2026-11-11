"""Only the acceptance fixture gets the closed Worker write surface."""
import importlib.util
from pathlib import Path

import pytest


@pytest.fixture
def acceptance(monkeypatch):
    scripts = Path(__file__).resolve().parents[1]/'scripts'
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location('d2651_acceptance_test', scripts/'d2651_acceptance.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_closed_write_surface(acceptance):
    identity = '9de593a0-fd80-4f94-af67-2ed616cdb58f'
    assert acceptance.permits('controls', 'PUT', '/v1/worker/plans/'+identity)
    assert acceptance.permits('controls', 'POST', '/v1/collection-control/emergency')
    for path in ('/v1/owner/control','/v1/publications','/v1/collection-control/grants','/v1/crm/customers',
                 '/v1/worker/plans/'+identity+'/unknown'):
        assert not acceptance.permits('controls', 'POST', path)
    assert not acceptance.permits('evidence', 'POST', '/v1/collection-control/emergency')


def test_fixture_validation_refuses_the_daily_workspace(acceptance, monkeypatch, tmp_path):
    identity = '9de593a0-fd80-4f94-af67-2ed616cdb58f'
    daily = tmp_path/('d1_3_'+identity)
    monkeypatch.setattr(acceptance.ws, 'base_path', lambda:tmp_path)
    monkeypatch.setattr(acceptance.ws, 'workspace_path', lambda key:tmp_path/('d1_3_'+key))
    monkeypatch.setattr(acceptance.ws, 'read_json', lambda path: {'workspace_id':identity})
    with pytest.raises(ValueError, match='acceptance_workspace_scope_mismatch'):
        acceptance.validate_workspace('controls',daily)
