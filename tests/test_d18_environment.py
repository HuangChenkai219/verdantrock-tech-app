"""D18 composition must require an explicit owned offline workspace."""
import json
from pathlib import Path
import sys
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))


@pytest.mark.parametrize('change',[{'d18_mode':'other'},{'real_network_enabled':True},{'control_writes':False},{'directory':'wrong'}])
def test_composition_rejects_wrong_mode_before_opening_any_database(tmp_path,change):
    from d18_environment import compose
    marker=dict(d18_mode='collection_control_offline',real_network_enabled=False,control_writes=True,directory=str(tmp_path))
    marker.update(change)
    (tmp_path/'d13-manifest.json').write_text(json.dumps(marker),encoding='utf-8')
    with pytest.raises(ValueError,match='d18_offline_workspace_required'):
        compose(tmp_path)
    assert list(tmp_path.glob('*.sqlite3'))==[]
