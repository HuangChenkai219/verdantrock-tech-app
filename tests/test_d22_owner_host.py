import importlib.util
from pathlib import Path
import pytest
import os

spec = importlib.util.spec_from_file_location("d22_owner_host", Path(__file__).parents[1] / "scripts/d22_owner_host.py")
host = importlib.util.module_from_spec(spec)
spec.loader.exec_module(host)

def test_host_workspace_must_be_existing_closed_workspace(tmp_path):
    # Removing this validation would permit provisioning outside the isolated root.
    workspace = tmp_path / "test_tmp" / "d1_3_owner"
    workspace.mkdir(parents=True)
    assert host.validate_workspace(workspace) == workspace.resolve()
    for bad in (tmp_path, tmp_path / "test_tmp", tmp_path / "test_tmp" / "other"):
        with pytest.raises(ValueError):
            host.validate_workspace(bad)


@pytest.mark.skipif(os.name != "nt", reason="Windows DPAPI integration")
def test_host_provision_is_dpapi_protected_and_existing_binding_is_immutable(tmp_path):
    workspace = tmp_path / "test_tmp" / "d1_3_owner"
    workspace.mkdir(parents=True)
    executable = tmp_path / "verdantrock-desktop.exe"
    executable.write_bytes(b"synthetic fixture executable, never launched")
    assert host.provision(workspace, executable)["status"] == "host_prepared_no_owner_enrolled"
    path = workspace / "owner-host.json"
    before = path.read_bytes()
    loaded = host.load_host(workspace, executable)
    assert loaded["key_hex"].encode() not in before
    assert loaded["sid_sha256"] == host.current_sid_sha256()
    assert host.provision(workspace, executable)["status"] == "existing_binding_verified"
    executable.write_bytes(b"modified fixture executable")
    with pytest.raises(ValueError, match="owner_host_binding_mismatch"):
        host.provision(workspace, executable)
    assert path.read_bytes() == before
