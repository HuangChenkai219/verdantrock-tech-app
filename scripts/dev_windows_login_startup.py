"""Owner-managed launch of the existing normal desktop at Windows login."""

from subprocess import list2cmdline

import d4_workspaces as workspaces
from d22_windows import current_integrity_rid
from dev_acra_c_readiness import safe_listener
from dev_local_owner import DevLocalOwner
from windows_dev import ROOT, check_artifact, get_local_api, validate_local

_RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
_VALUE = 'VerdantRockDevLocalDesktop'


def _command():
    python=workspaces.safe_path(ROOT/'.venv/Scripts/pythonw.exe')
    launcher=workspaces.safe_path(ROOT/'scripts/windows_dev.py')
    if not python.is_file() or not launcher.is_file():
        raise ValueError('windows_login_startup_launcher_unavailable')
    value=list2cmdline([str(python),'-I','-X','utf8',str(launcher),'--normal'])
    if len(value)>260:
        raise ValueError('windows_login_startup_path_too_long')
    return value


def _read(key, api, command):
    try:
        value,kind=api.QueryValueEx(key,_VALUE)
    except FileNotFoundError:
        return 'off'
    return 'on' if kind==api.REG_SZ and value==command else 'conflict'


def login_startup_status():
    try:
        import winreg

        command=_command()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,_RUN_KEY,0,winreg.KEY_QUERY_VALUE) as key:
            return _read(key,winreg,command)
    except FileNotFoundError:
        return 'off'
    except (ImportError,OSError,ValueError):
        return 'unavailable'


def _write(enabled, expected, api, command):
    with api.CreateKeyEx(api.HKEY_CURRENT_USER,_RUN_KEY,0,api.KEY_QUERY_VALUE|api.KEY_SET_VALUE) as key:
        current=_read(key,api,command)
        if current!=expected or current=='conflict':
            raise ValueError('windows_login_startup_changed')
        if enabled:
            api.SetValueEx(key,_VALUE,0,api.REG_SZ,command)
        else:
            api.DeleteValue(key,_VALUE)
        if _read(key,api,command)!=('on' if enabled else 'off'):
            raise ValueError('windows_login_startup_result_unconfirmed')


def _require_registry_access(api):
    try:
        try:
            with api.OpenKey(api.HKEY_CURRENT_USER,_RUN_KEY,0,api.KEY_QUERY_VALUE|api.KEY_SET_VALUE):
                return
        except FileNotFoundError:
            with api.OpenKey(api.HKEY_CURRENT_USER,_RUN_KEY.rsplit('\\',1)[0],0,api.KEY_CREATE_SUB_KEY):
                return
    except PermissionError as error:
        raise ValueError('windows_login_startup_registry_access_denied') from error


def review_login_startup(directory,connection,enabled,dialog):
    import winreg

    owner=DevLocalOwner(directory,read_only=True)
    owner.require_existing(connection)
    listener=safe_listener(connection['port'])
    health=get_local_api(connection['port'],'/v1/health')['data']
    if listener[2]!=health.get('startup_profile') or (enabled and listener[2]!='DEV_LOCAL_NORMAL'):
        raise ValueError('windows_login_startup_normal_required')
    initial=login_startup_status()
    if initial not in {'on','off'}:
        raise ValueError('windows_login_startup_unavailable')
    if (initial=='on')==enabled:
        return dict(state='startup_configured')
    try:
        integrity = current_integrity_rid()
    except RuntimeError as error:
        raise ValueError('windows_login_startup_unavailable') from error
    if integrity < 0x2000:
        raise ValueError('windows_login_startup_low_integrity')
    _require_registry_access(winreg)
    summary=('在当前 Windows 用户登录后打开现有主窗口并使用本机正常模式？自动采集仍以原常设授权、计划及额度为准。'
             if enabled else '取消当前 Windows 用户登录时的自动打开？当前窗口和采集计划保持。')
    if dialog(None,summary,'绿磐科技 · Windows 登录启动',0x124)!=6:
        return dict(state='cancelled')
    check_artifact()
    with workspaces.file_lock(directory/'windows-login-startup.lock'):
        current=validate_local(directory)
        owner.require_existing(current)
        if listener!=safe_listener(current['port']):
            raise ValueError('windows_login_startup_changed')
        try:
            _write(enabled,initial,winreg,_command())
        except PermissionError as error:
            raise ValueError('windows_login_startup_registry_access_denied') from error
    return dict(state='startup_configured')
