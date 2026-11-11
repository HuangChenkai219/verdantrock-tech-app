"""Start the fixed D22 development EXE and the original owned D18 workspace.

No Owner enrollment, policy activation, approval, seal or provider request.
"""
from pathlib import Path
from uuid import uuid4
import argparse
import ctypes
from ctypes import wintypes
import json
import os
import subprocess
import sys
import time
import urllib.request
import urllib.error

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


def manager(command):
    result=subprocess.run([sys.executable,'-I','-X','utf8',str(ROOT/'scripts/d4_workspaces.py'),command,
        '--id',WORKSPACE_ID,'--role','admin','--operation-id',str(uuid4())],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    if result.returncode:raise RuntimeError('owned_workspace_'+command+'_failed')
    value=json.loads(result.stdout)
    if not value.get('ok'):raise RuntimeError('owned_workspace_'+command+'_failed')
    return value['data']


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
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--restart-owned',action='store_true')
    parser.add_argument('--prepare-only',action='store_true')
    args=parser.parse_args()
    if not args.prepare_only:
        integrity=current_integrity_rid()
        if integrity<8192:
            raise RuntimeError(f'normal_windows_desktop_launch_required: integrity RID {integrity}')
    sys.path.insert(0,str(ROOT/'scripts'))
    from d22_owner_host import provision
    if not EXE.is_file():raise RuntimeError('d22_development_exe_missing')
    prepared=provision(WORKSPACE,EXE)
    if args.restart_owned:manager('stop')
    workspace=manager('start')
    connection=json.loads((WORKSPACE/'desktop-connection.json').read_text('utf-8'))
    port=connection['port']
    if type(port) is not int or not 1024<=port<=65535:raise RuntimeError('invalid_local_port')
    # Process ownership is not API readiness. Only show the GUI after the
    # original local API actually binds its verified health endpoint.
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    ready=False;deadline=time.monotonic()+90
    while time.monotonic()<deadline:
        try:
            with opener.open('http://127.0.0.1:'+str(port)+'/v1/health',timeout=2) as response:
                value=json.load(response)
            if value.get('api_version')=='lead-http.v1':ready=True;break
        except (OSError,ValueError,urllib.error.URLError):pass
        time.sleep(.5)
    if not ready:raise RuntimeError('owned_api_not_ready_window_not_launched')
    print(json.dumps(dict(host=prepared,workspace=workspace,owner_enrolled_by_launcher=False),ensure_ascii=False))
    if not args.prepare_only:
        environment=dict(os.environ,VERDANTROCK_D13_CONFIG=str(WORKSPACE/'desktop-connection.json'),
            WEBVIEW2_USER_DATA_FOLDER=str(WORKSPACE/'d22-native-profile'))
        print('API ready. Waiting for the desktop window...',flush=True)
        # The debug EXE can inherit a console. Give its GUI a lifetime independent of the batch window.
        process=subprocess.Popen([str(EXE)],cwd=ROOT/'desktop',env=environment,
            creationflags=subprocess.CREATE_NO_WINDOW)
        wait_for_window(process)


if __name__=='__main__':main()
