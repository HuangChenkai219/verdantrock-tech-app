"""One-time, owner-unenrolled rebind of the fixed D22 isolated workspace.

Run only after the user authorizes the exact workspace and rebuilt native EXE.
This does not enroll an Owner or issue a session, policy, or business approval.
"""
from __future__ import annotations

from datetime import datetime, timezone
import base64
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from d22_owner_host import load_host, protect, validate_workspace  # noqa: E402
from d4_workspaces import file_lock, foreign_running, process_owned, read_run, validate_workspace as validate_full  # noqa: E402

WORKSPACE = ROOT / "data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1"
OLD_EXE = ROOT / "desktop/artifacts/windows/verdantrock-desktop-d22.exe"
NEW_EXE = ROOT / "desktop/src-tauri/target/debug/verdantrock-desktop.exe"


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _no_owner_or_live_challenge(workspace: Path) -> None:
    if (workspace / "owner-bound").exists() or (workspace / "owner-session.dpapi").exists():
        raise RuntimeError("owner_binding_replacement_denied")
    database = workspace / "management.sqlite3"
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as con:
        con.execute("PRAGMA query_only=ON")
        if con.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise RuntimeError("management_integrity_failed")
        for kind, value in con.execute("SELECT kind,value FROM objects WHERE kind LIKE 'owner_%'"):
            if kind != "owner_challenge":
                raise RuntimeError("owner_binding_replacement_denied")
            challenge = json.loads(value)
            expiry = datetime.fromisoformat(challenge["expires_at"])
            if expiry > datetime.now(timezone.utc):
                raise RuntimeError("owner_challenge_still_live")


def rebind() -> dict[str, str]:
    from verdantrock_leads.legacy_archive import RETIRED, is_d22_archive
    workspace = validate_workspace(WORKSPACE)
    if is_d22_archive(workspace):
        raise RuntimeError(RETIRED)
    if workspace != WORKSPACE.resolve(strict=True):
        raise RuntimeError("unexpected_workspace")
    old_exe = OLD_EXE.resolve(strict=True)
    new_exe = NEW_EXE.resolve(strict=True)
    if old_exe != OLD_EXE or new_exe != NEW_EXE or not old_exe.is_file() or not new_exe.is_file():
        raise RuntimeError("unexpected_executable")
    with file_lock(workspace / "d4-start.lock"):
        validate_full(workspace)
        run = read_run(workspace)
        if (run and process_owned(run, workspace)) or foreign_running(workspace):
            raise RuntimeError("owned_service_must_be_stopped")
        for process in psutil.process_iter(["exe"]):
            try:
                executable = process.info["exe"]
                if executable and Path(executable).resolve() in (old_exe, new_exe):
                    raise RuntimeError("desktop_window_must_be_closed")
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        _no_owner_or_live_challenge(workspace)
        host = load_host(workspace, old_exe)
        old_hash, new_hash = _digest(old_exe), _digest(new_exe)
        if old_hash == new_hash:
            raise RuntimeError("no_executable_change")
        if host["native_exe_sha256"] != old_hash:
            raise RuntimeError("old_binding_mismatch")
        path = workspace / "owner-host.json"
        backup = workspace / "owner-host.pre-d22-fix.json"
        pending = workspace / "owner-host.d22-fix.pending"
        audit = workspace / "owner-host-rebind-audit.jsonl"
        for target in (path, backup, pending, audit):
            if target.is_symlink() or getattr(target, "is_junction", lambda: False)():
                raise RuntimeError("unsafe_host_path")
        if backup.exists() or pending.exists() or audit.exists():
            raise RuntimeError("rebind_already_started")
        before = path.read_bytes()
        updated = dict(host, native_exe_sha256=new_hash)
        envelope = {"version": 1, "protected_key": base64.b64encode(
            protect(json.dumps(updated, separators=(",", ":")).encode("utf-8"))
        ).decode("ascii")}
        record = {"at": datetime.now(timezone.utc).isoformat(), "workspace_id": workspace.name[5:],
                  "old_exe_sha256": old_hash, "new_exe_sha256": new_hash,
                  "old_envelope_sha256": hashlib.sha256(before).hexdigest(),
                  "action": "owner_unenrolled_exe_rebind", "owner_enrolled": False}
        # Both backup and audit are durable before replacing the encrypted host.
        with backup.open("xb") as stream:
            stream.write(before)
            stream.flush()
            os.fsync(stream.fileno())
        with audit.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(record, separators=(",", ":")) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        with pending.open("x", encoding="utf-8") as stream:
            json.dump(envelope, stream, separators=(",", ":"))
            stream.flush()
            os.fsync(stream.fileno())
        if path.read_bytes() != before or _digest(new_exe) != new_hash:
            raise RuntimeError("rebind_inputs_changed")
        os.replace(pending, path)
        if load_host(workspace, new_exe)["native_exe_sha256"] != new_hash:
            raise RuntimeError("new_host_binding_invalid")
        with audit.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(),
                                     "action": "owner_unenrolled_exe_rebind_verified",
                                     "new_exe_sha256": new_hash}, separators=(",", ":")) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        return {"status": "rebound_unenrolled_host", "old_exe_sha256": old_hash,
                "new_exe_sha256": new_hash, "backup_sha256": hashlib.sha256(before).hexdigest()}


if __name__ == "__main__":
    try:
        print(json.dumps(rebind()))
    except (OSError, ValueError, RuntimeError, sqlite3.DatabaseError, KeyError, TypeError):
        raise SystemExit("d22_fix_rebind_denied") from None
