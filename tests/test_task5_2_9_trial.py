"""The live-entry scope and one-shot guard are checked without network."""
import importlib.util
from pathlib import Path

import pytest
from test_task5_2_9_versions import authorization


def module(monkeypatch):
    monkeypatch.syspath_prepend(str(Path('scripts').resolve()))
    spec=importlib.util.spec_from_file_location('trial529',Path('scripts/task5_2_9_version_trial.py'))
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def test_fixed_trial_rejects_other_dataset_or_larger_limits(monkeypatch):
    m=module(monkeypatch);auth=authorization();m.validate_scope(auth)
    auth['maximum_requests']=19
    with pytest.raises(ValueError,match='trial_scope'):m.validate_scope(auth)
    auth=authorization();auth['selections'][0]={**auth['selections'][0], 'code':'23959'}
    with pytest.raises(ValueError,match='trial_scope'):m.validate_scope(auth)


def test_claimed_entry_cannot_repeat_version_discovery(tmp_path,monkeypatch):
    m=module(monkeypatch);monkeypatch.setattr(m,'GUARD',tmp_path/'claimed.json');m.GUARD.write_text('{}')
    monkeypatch.setattr(m,'verify',lambda **_:pytest.fail('must stop before preflight/network'))
    with pytest.raises(ValueError,match='trial_already_claimed'):m.execute()
