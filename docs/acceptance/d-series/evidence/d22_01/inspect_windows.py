"""Read-only Windows token, integrity-label and prospective directory inspection."""
import ctypes,hashlib,json,os,sys
from ctypes import wintypes as W
from pathlib import Path
import importlib.metadata as metadata
from audit import ROOT,OUT,dump,sha

def token_rid():
    k=ctypes.WinDLL('kernel32',use_last_error=True);a=ctypes.WinDLL('advapi32',use_last_error=True)
    k.GetCurrentProcess.restype=W.HANDLE;k.CloseHandle.argtypes=[W.HANDLE]
    a.OpenProcessToken.argtypes=[W.HANDLE,W.DWORD,ctypes.POINTER(W.HANDLE)]
    a.GetTokenInformation.argtypes=[W.HANDLE,ctypes.c_int,ctypes.c_void_p,W.DWORD,ctypes.POINTER(W.DWORD)]
    a.GetSidSubAuthorityCount.argtypes=[ctypes.c_void_p];a.GetSidSubAuthorityCount.restype=ctypes.POINTER(ctypes.c_ubyte)
    a.GetSidSubAuthority.argtypes=[ctypes.c_void_p,W.DWORD];a.GetSidSubAuthority.restype=ctypes.POINTER(W.DWORD)
    token=W.HANDLE()
    if not a.OpenProcessToken(k.GetCurrentProcess(),8,ctypes.byref(token)):raise OSError(ctypes.get_last_error())
    try:
        size=W.DWORD();a.GetTokenInformation(token,25,None,0,ctypes.byref(size));buf=ctypes.create_string_buffer(size.value)
        if not a.GetTokenInformation(token,25,buf,size,ctypes.byref(size)):raise OSError(ctypes.get_last_error())
        sid=ctypes.c_void_p.from_buffer(buf).value
        return a.GetSidSubAuthority(sid,a.GetSidSubAuthorityCount(sid).contents.value-1).contents.value
    finally:k.CloseHandle(token)

def descriptor(path):
    a=ctypes.WinDLL('advapi32',use_last_error=True);k=ctypes.WinDLL('kernel32',use_last_error=True)
    a.GetNamedSecurityInfoW.argtypes=[W.LPWSTR,ctypes.c_int,W.DWORD,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.POINTER(ctypes.c_void_p)];a.GetNamedSecurityInfoW.restype=W.DWORD
    a.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes=[ctypes.c_void_p,W.DWORD,W.DWORD,ctypes.POINTER(ctypes.c_void_p),ctypes.c_void_p];a.ConvertSecurityDescriptorToStringSecurityDescriptorW.restype=W.BOOL
    k.LocalFree.argtypes=[ctypes.c_void_p]
    result=dict(path=str(path),exists=path.exists())
    if not path.exists():return result
    for name,flag in [('mandatory_label',0x10),('dacl',4)]:
        sd=ctypes.c_void_p();code=a.GetNamedSecurityInfoW(str(path),1,flag,None,None,None,None,ctypes.byref(sd))
        if code:result[name+'_query_error']=code;continue
        try:
            text=ctypes.c_void_p()
            if not a.ConvertSecurityDescriptorToStringSecurityDescriptorW(sd,1,flag,ctypes.byref(text),None):result[name+'_query_error']=ctypes.get_last_error();continue
            try:value=ctypes.wstring_at(text)
            finally:k.LocalFree(text)
            if name=='dacl':
                import re
                result['dacl_sddl_sha256']=hashlib.sha256(value.encode()).hexdigest()
                result['dacl_sddl_redacted']=re.sub(r'S-1-5-21-(?:[0-9]+-)*[0-9]+','LOCAL_ACCOUNT_SID_REDACTED',value)
            else:result[name+'_sddl']=value
        finally:k.LocalFree(sd)
    return result

def main():
    candidate=Path('D:/Thoma/VerdantRock-D22-Trusted')
    paths=[Path('D:/'),Path('D:/Thoma'),candidate,ROOT,ROOT/'.venv',ROOT/'.venv/Scripts/python.exe',Path('D:/Python'),Path('D:/Python/python.exe'),ROOT/'desktop/src-tauri/target/debug/verdantrock-desktop.exe']
    versions={}
    for name in ['fastapi','starlette','uvicorn','pydantic','SQLAlchemy','alembic','psutil','requests','pyarrow','PyYAML','shapely','rapidfuzz']:
        try:versions[name]=metadata.version(name)
        except metadata.PackageNotFoundError:versions[name]=None
    result=dict(current_process_rid=token_rid(),python=sys.version,executable=sys.executable,base_executable=sys._base_executable,packages=versions,
        paths=[descriptor(p) for p in paths],runtime_directory=str(candidate),runtime_created=False,security_descriptors_modified=False,
        low_write_rejection_test='NOT RUN: no runtime directory created because native binding mismatch requires human decision')
    dump('windows-and-toolchain.json',result)
    artifacts=[ROOT/'desktop/src-tauri/target/debug/verdantrock-desktop.exe',*sorted((ROOT/'desktop/artifacts/windows').glob('*.exe')),*sorted((ROOT/'desktop/src-tauri/target/debug/deps').glob('verdantrock_desktop*.exe'))]
    dump('native-artifact-manifest.json',[dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in artifacts if p.is_file()])
    print(json.dumps(dict(current_process_rid=result['current_process_rid'],runtime_created=False,packages=versions,inspected_paths=len(result['paths']),native_artifacts=len(artifacts))),flush=True)

if __name__=='__main__':main()
