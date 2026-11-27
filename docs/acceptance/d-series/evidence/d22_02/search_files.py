"""Recursive read-only inventory. Hash every .exe; also inspect backup aliases for MZ.

No reparse traversal, execution, deployment, credential access or network calls.
"""
import ctypes,hashlib,json,os,stat,struct,time
from ctypes import wintypes as W
from datetime import datetime,timezone
from pathlib import Path
from audit import ROOT,OUT,TARGET,dump,sha

ARCHIVES=('.zip','.whl','.7z','.rar','.tar','.tar.gz','.tgz','.tar.bz2','.tbz2','.tar.xz','.txz','.nupkg','.vsix','.jar','.cab','.msi','.iso','.gz','.bz2','.xz')
ROOTS=[ROOT,Path('D:/Thoma/Codex files'),Path('D:/Thoma/Workbuddy files'),Path('D:/Thoma')]

def pe_signature_directory(path):
    try:
        with path.open('rb') as f:
            head=f.read(64)
            if head[:2]!=b'MZ' or len(head)<64:return dict(pe=False)
            offset=struct.unpack_from('<I',head,60)[0]
            if offset>path.stat().st_size-24:return dict(pe=False)
            f.seek(offset);header=f.read(24)
            if header[:4]!=b'PE\0\0':return dict(pe=False)
            size=struct.unpack_from('<H',header,20)[0];optional=f.read(size)
            magic=struct.unpack_from('<H',optional)[0];base=112 if magic==0x20b else 96
            cert=struct.unpack_from('<II',optional,base+4*8) if len(optional)>=base+40 else (0,0)
            return dict(pe=True,machine=hex(struct.unpack_from('<H',header,4)[0]),embedded_certificate_offset=cert[0],embedded_certificate_bytes=cert[1])
    except (OSError,ValueError,struct.error) as e:return dict(pe='UNKNOWN',error=type(e).__name__+': '+str(e))

def verify_signature_offline(path):
    """WinVerifyTrust with cache-only URL retrieval. Does not execute the target."""
    class GUID(ctypes.Structure):_fields_=[('Data1',W.DWORD),('Data2',W.WORD),('Data3',W.WORD),('Data4',ctypes.c_ubyte*8)]
    class FILE_INFO(ctypes.Structure):_fields_=[('cbStruct',W.DWORD),('pcwszFilePath',W.LPCWSTR),('hFile',W.HANDLE),('pgKnownSubject',ctypes.c_void_p)]
    class DATA(ctypes.Structure):_fields_=[('cbStruct',W.DWORD),('pPolicyCallbackData',ctypes.c_void_p),('pSIPClientData',ctypes.c_void_p),('dwUIChoice',W.DWORD),('fdwRevocationChecks',W.DWORD),('dwUnionChoice',W.DWORD),('pFile',ctypes.POINTER(FILE_INFO)),('dwStateAction',W.DWORD),('hWVTStateData',W.HANDLE),('pwszURLReference',W.LPCWSTR),('dwProvFlags',W.DWORD),('dwUIContext',W.DWORD),('pSignatureSettings',ctypes.c_void_p)]
    file=FILE_INFO(ctypes.sizeof(FILE_INFO),str(path),None,None)
    data=DATA();data.cbStruct=ctypes.sizeof(DATA);data.dwUIChoice=2;data.dwUnionChoice=1;data.pFile=ctypes.pointer(file);data.dwProvFlags=0x1000
    action=GUID(0x00aac56b,0xcd44,0x11d0,(ctypes.c_ubyte*8)(0x8c,0xc2,0,0xc0,0x4f,0xc2,0x95,0xee))
    dll=ctypes.WinDLL('wintrust',use_last_error=True);dll.WinVerifyTrust.argtypes=[W.HWND,ctypes.POINTER(GUID),ctypes.POINTER(DATA)];dll.WinVerifyTrust.restype=ctypes.c_long
    result=dll.WinVerifyTrust(W.HWND(-1),ctypes.byref(action),ctypes.byref(data))
    return dict(status='PASS' if result==0 else 'UNVERIFIED',winverifytrust_hex=hex(result & 0xffffffff),cache_only_url_retrieval=True,revocation_check='not requested; not an online revocation validation')

def main():
    if (OUT/'filesystem-search.json').exists():raise FileExistsError('Keep first search evidence')
    start=time.time();counts={str(p):dict(exe_paths=0,matching_paths=0) for p in ROOTS}
    all_exe=[];archives=[];restrictions=[];seen_dirs=set();seen_files={};dirs=0;files=0;bytes_hashed=0;matches=[]
    log=(OUT/'filesystem-candidates.jsonl').open('x',encoding='utf-8')
    def emit(row):log.write(json.dumps(row,ensure_ascii=False)+'\n');log.flush()
    def under(path,root):
        try:path.relative_to(root);return True
        except ValueError:return False
    stack=[ROOTS[-1]]
    while stack:
        directory=stack.pop()
        try:
            ds=directory.stat(follow_symlinks=False)
            if getattr(ds,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT:
                restrictions.append(dict(path=str(directory),reason='reparse point directory skipped'));continue
            key=(ds.st_dev,ds.st_ino)
            if key in seen_dirs:
                restrictions.append(dict(path=str(directory),reason='duplicate physical directory skipped'));continue
            seen_dirs.add(key)
            entries=list(os.scandir(directory));dirs+=1
        except OSError as e:
            restrictions.append(dict(path=str(directory),reason='directory inaccessible',error=str(e)));continue
        for ent in entries:
            p=Path(ent.path)
            try:
                s=ent.stat(follow_symlinks=False)
                if getattr(s,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    restrictions.append(dict(path=str(p),reason='reparse point skipped'));continue
                if stat.S_ISDIR(s.st_mode):stack.append(p);continue
                if not stat.S_ISREG(s.st_mode):continue
                files+=1;name=ent.name.lower()
                isexe=name.endswith('.exe')
                alias=not isexe and (name.endswith(('.old','.bak','.backup','.bin','.dat','.tmp')) or 'verdantrock' in name)
                if alias:
                    # Do not inspect known credential or runtime data bodies.
                    if any(k in name for k in ['owner-host','credential','secret','token','.env']):alias=False
                    else:
                        with p.open('rb') as f:alias=f.read(2)==b'MZ'
                if name.endswith(ARCHIVES):archives.append(dict(path=str(p),bytes=s.st_size,mtime_ns=s.st_mtime_ns,physical_id=[s.st_dev,s.st_ino]))
                if not isexe and not alias:continue
                physical=(s.st_dev,s.st_ino);row=dict(path=str(p),bytes=s.st_size,mtime_ns=s.st_mtime_ns,
                    modified_utc=datetime.fromtimestamp(s.st_mtime,timezone.utc).isoformat(),physical_id=list(physical),kind='EXE' if isexe else 'MZ backup alias')
                prior=seen_files.get(physical)
                if prior and prior['bytes']==s.st_size and prior['mtime_ns']==s.st_mtime_ns:
                    row.update(sha256=prior['sha256'],hash_reused_from=prior['path'],pe=prior['pe'],signature=prior['signature'])
                else:
                    row['sha256']=sha(p);bytes_hashed+=s.st_size;row['pe']=pe_signature_directory(p)
                    if row['pe'].get('embedded_certificate_bytes'):
                        try:row['signature']=verify_signature_offline(p)
                        except Exception as e:row['signature']=dict(status='BLOCKED',error=type(e).__name__+': '+str(e))
                    else:row['signature']=dict(status='NO_EMBEDDED_SIGNATURE',note='No embedded PE certificate; catalog signing not investigated')
                    seen_files[physical]=row
                after=p.stat(follow_symlinks=False)
                row['stable_during_read']=(s.st_size,s.st_mtime_ns,s.st_ino)==(after.st_size,after.st_mtime_ns,after.st_ino)
                row['target_match']=row['sha256']==TARGET and row['stable_during_read']
                if row['target_match']:
                    # Separate second open and complete read, independent from cache.
                    with p.open('rb') as f:second=hashlib.file_digest(f,'sha256').hexdigest()
                    row['independent_sha256']=second;row['independent_match']=second==TARGET
                    matches.append(row)
                for root in ROOTS:
                    if under(p,root):counts[str(root)]['exe_paths']+=1;counts[str(root)]['matching_paths']+=int(row['target_match'])
                if not row['stable_during_read']:restrictions.append(dict(path=str(p),reason='file changed during read; match not accepted'))
                all_exe.append(row);emit(row)
            except OSError as e:restrictions.append(dict(path=str(p),reason='file metadata/read inaccessible',error=str(e)))
        if dirs%1000==0:
            dump('filesystem-progress.json',dict(directories=dirs,files_seen=files,exe_paths=len(all_exe),archives=len(archives),restrictions=len(restrictions),seconds=time.time()-start))
    log.close()
    dump('filesystem-search.json',dict(target_sha256=TARGET,requested_roots=[str(p) for p in ROOTS],effective_walk_root=str(ROOTS[-1]),
        overlapping_roots_walked_once=True,directories=dirs,files_seen=files,scope_counts=counts,exe_paths=len(all_exe),
        unique_physical_exe_files=len(seen_files),bytes_hashed=bytes_hashed,matching_files=matches,
        restrictions=restrictions,seconds=time.time()-start,no_candidates_executed_or_copied=True,
        signature_policy='Embedded signatures checked with WinVerifyTrust cache-only; no online revocation; unsigned is not a SHA mismatch reason'))
    dump('archive-inventory.json',dict(archives=archives,physical_archive_count=len({tuple(r['physical_id']) for r in archives})))
    print(json.dumps(dict(directories=dirs,files_seen=files,exe_paths=len(all_exe),archives=len(archives),matches=len(matches),restrictions=len(restrictions),seconds=time.time()-start)),flush=True)
if __name__=='__main__':main()
