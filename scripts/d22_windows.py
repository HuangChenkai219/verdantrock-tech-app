"""Retired D22 entry and shared Windows window/integrity helpers."""
from pathlib import Path
import ctypes
from ctypes import wintypes
import os
import time

ROOT=Path(__file__).resolve().parents[1]
WORKSPACE_ID='d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1'
WORKSPACE=ROOT/'data/test_tmp'/('d1_3_'+WORKSPACE_ID)
EXE=ROOT/'desktop/src-tauri/target/debug/verdantrock-desktop.exe'


def current_integrity_rid():
    """Read only the mandatory integrity level, never the account SID or token."""
    if os.name!='nt':raise RuntimeError('windows_required')
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    security=ctypes.WinDLL('advapi32',use_last_error=True)
    kernel.GetCurrentProcess.restype=wintypes.HANDLE
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    security.OpenProcessToken.argtypes=[wintypes.HANDLE,wintypes.DWORD,ctypes.POINTER(wintypes.HANDLE)]
    security.GetTokenInformation.argtypes=[wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(wintypes.DWORD)]
    security.GetSidSubAuthorityCount.argtypes=[ctypes.c_void_p]
    security.GetSidSubAuthorityCount.restype=ctypes.POINTER(ctypes.c_ubyte)
    security.GetSidSubAuthority.argtypes=[ctypes.c_void_p,wintypes.DWORD]
    security.GetSidSubAuthority.restype=ctypes.POINTER(wintypes.DWORD)
    token=wintypes.HANDLE()
    if not security.OpenProcessToken(kernel.GetCurrentProcess(),8,ctypes.byref(token)):
        raise RuntimeError('launch_integrity_unavailable')
    try:
        size=wintypes.DWORD()
        security.GetTokenInformation(token,25,None,0,ctypes.byref(size))
        if not 0<size.value<=65536:raise RuntimeError('launch_integrity_unavailable')
        buffer=ctypes.create_string_buffer(size.value)
        if not security.GetTokenInformation(token,25,buffer,size,ctypes.byref(size)):
            raise RuntimeError('launch_integrity_unavailable')
        sid=ctypes.c_void_p.from_buffer(buffer).value
        count=security.GetSidSubAuthorityCount(sid).contents.value
        if not 0<count<=15:raise RuntimeError('launch_integrity_unavailable')
        return security.GetSidSubAuthority(sid,count-1).contents.value
    finally:kernel.CloseHandle(token)


class DesktopWindowError(RuntimeError):
    """A safe diagnostic for an owned desktop child."""


def wait_for_window(process, timeout=60, *, expected_title=None):
    """Wait for a visible top-level window owned by the exact child EXE."""
    user32=ctypes.WinDLL('user32',use_last_error=True)
    callback_type=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    user32.EnumWindows.argtypes=[callback_type,wintypes.LPARAM]
    user32.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    user32.IsWindowVisible.argtypes=[wintypes.HWND]
    user32.IsIconic.argtypes=[wintypes.HWND]
    user32.ShowWindowAsync.argtypes=[wintypes.HWND,ctypes.c_int]
    user32.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    visible=False

    @callback_type
    def inspect_window(hwnd, _):
        nonlocal visible
        pid=wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
        if pid.value==process.pid and user32.IsWindowVisible(hwnd):
            if expected_title is not None:
                title=ctypes.create_unicode_buffer(256)
                user32.GetWindowTextW(hwnd,title,len(title))
                if title.value!=expected_title:
                    return True
                if user32.IsIconic(hwnd):
                    user32.ShowWindowAsync(hwnd,9)  # SW_RESTORE
                    return True
            visible=True
            return False
        return True

    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        exit_code=process.poll()
        if exit_code is not None:
            raise DesktopWindowError(f'd22_desktop_exited_before_window: {exit_code}')
        user32.EnumWindows(inspect_window,0)
        if visible:
            return
        time.sleep(.25)
    raise DesktopWindowError(f'd22_desktop_window_not_visible: PID {process.pid}')


def main():
    print('D22 is retired (LEGACY_RETIRED / READ_ONLY_ARCHIVE). '
          'Use DEV_LOCAL: desktop/scripts/launch-windows-dev.cmd')
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
