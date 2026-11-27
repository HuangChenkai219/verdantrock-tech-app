"""Prepare a Windows-user protected, executable-pinned Owner host (never enroll).

No key, account identifier or protected payload is printed. Existing bindings
are immutable: a mismatch is an error, including after a native rebuild.
"""
import argparse
import base64
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import secrets

HOST_ENTROPY = b"VerdantRock.OwnerHost.v1"


def validate_workspace(path):
    try:
        path = Path(path).resolve(strict=True)
    except OSError:
        raise ValueError("isolated_workspace_required") from None
    if not path.is_dir() or path.parent.name != "test_tmp" or not path.name.startswith("d1_3_"):
        raise ValueError("isolated_workspace_required")
    return path


def _windows():
    if os.name != "nt":
        raise RuntimeError("windows_required")
    return ctypes.WinDLL("advapi32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)


def current_sid_sha256():
    advapi, kernel = _windows()
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    advapi.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    advapi.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    advapi.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    token = wintypes.HANDLE()
    if not advapi.OpenProcessToken(kernel.GetCurrentProcess(), 8, ctypes.byref(token)):
        raise RuntimeError("windows_identity_unavailable")
    try:
        size = wintypes.DWORD()
        advapi.GetTokenInformation(token, 1, None, 0, ctypes.byref(size))
        if not 0 < size.value <= 65536:
            raise RuntimeError("windows_identity_unavailable")
        buffer = ctypes.create_string_buffer(size.value)
        if not advapi.GetTokenInformation(token, 1, buffer, size, ctypes.byref(size)):
            raise RuntimeError("windows_identity_unavailable")
        sid_pointer = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0]
        sid_text = ctypes.c_void_p()
        if not advapi.ConvertSidToStringSidW(sid_pointer, ctypes.byref(sid_text)):
            raise RuntimeError("windows_identity_unavailable")
        try:
            return hashlib.sha256(ctypes.wstring_at(sid_text).encode("utf-8")).hexdigest()
        finally:
            kernel.LocalFree(sid_text)
    finally:
        kernel.CloseHandle(token)


def protect(data, entropy=HOST_ENTROPY, *, decrypt=False):
    _windows()
    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    data_buffer = ctypes.create_string_buffer(data)
    entropy_buffer = ctypes.create_string_buffer(entropy)
    input_blob = Blob(len(data), ctypes.cast(data_buffer, ctypes.POINTER(ctypes.c_ubyte)))
    entropy_blob = Blob(len(entropy), ctypes.cast(entropy_buffer, ctypes.POINTER(ctypes.c_ubyte)))
    output = Blob()
    function = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    function.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    try:
        if not function(ctypes.byref(input_blob), None, ctypes.byref(entropy_blob), None, None, 1, ctypes.byref(output)):
            raise RuntimeError("owner_protection_failed")
        try:
            return ctypes.string_at(output.pbData, output.cbData)
        finally:
            ctypes.memset(output.pbData, 0, output.cbData)
            kernel.LocalFree(output.pbData)
    finally:
        ctypes.memset(data_buffer, 0, len(data))


def load_host(workspace, native_exe=None):
    from verdantrock_leads.management.owner_runtime import load_host_binding

    workspace = validate_workspace(workspace)
    binding = load_host_binding(workspace)
    if binding.sid_sha256 != current_sid_sha256():
        raise ValueError("owner_host_binding_mismatch")
    if native_exe and binding.native_exe_sha256 != hashlib.sha256(Path(native_exe).read_bytes()).hexdigest():
        raise ValueError("owner_host_binding_mismatch")
    return {"version": 1, "key_hex": binding.key.hex(), "workspace_path": str(binding.workspace_path),
            "sid_sha256": binding.sid_sha256, "native_exe_sha256": binding.native_exe_sha256}


def provision(workspace, native_exe):
    workspace = validate_workspace(workspace)
    from verdantrock_leads.legacy_archive import RETIRED, is_d22_archive
    if is_d22_archive(workspace):
        raise ValueError(RETIRED)
    native_exe = Path(native_exe).resolve(strict=True)
    if not native_exe.is_file() or native_exe.name.lower() not in {"verdantrock-desktop.exe","verdantrock-desktop-d22.exe"}:
        raise ValueError("native_executable_required")
    path = workspace / "owner-host.json"
    if path.exists():
        load_host(workspace, native_exe)
        return {"status": "existing_binding_verified", "version": 1}
    if (workspace / "owner-bound").exists() or (workspace / "owner-session.dpapi").exists():
        raise ValueError("owner_binding_replacement_denied")
    host = {"version": 1, "key_hex": secrets.token_hex(32), "workspace_path": str(workspace),
            "sid_sha256": current_sid_sha256(), "native_exe_sha256": hashlib.sha256(native_exe.read_bytes()).hexdigest()}
    envelope = {"version": 1, "protected_key": base64.b64encode(protect(json.dumps(host, separators=(",", ":")).encode())).decode("ascii")}
    # Exclusive creation also prevents an accidental concurrent overwrite.
    with path.open("x", encoding="utf-8") as stream:
        json.dump(envelope, stream, separators=(",", ":"))
    return {"status": "host_prepared_no_owner_enrolled", "version": 1}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--native-exe", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(provision(args.workspace, args.native_exe)))
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError):
        raise SystemExit("owner_host_preparation_denied") from None


if __name__ == "__main__":
    main()

