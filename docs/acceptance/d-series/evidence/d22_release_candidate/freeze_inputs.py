"""Freeze source bytes for review, never execute this Low-labelled input snapshot."""
import json,os,stat,tomllib
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
from audit import ROOT,OUT,dump,sha,load,git

def safe_url(s):
    if not isinstance(s,str):return s
    if '://' in s:
        try:
            u=urlsplit(s)
            if u.username is not None or u.password is not None:return urlunsplit((u.scheme,u.hostname or '',u.path,'',''))+' [userinfo redacted]'
        except ValueError:return '[invalid URL not retained]'
    return s

def main():
    assert load('preflight.json')['status']=='BLOCKED'
    snap=ROOT/'.pytest-tmp/d22-release-candidate/inputs-01'
    if snap.exists():raise FileExistsError('Do not overwrite existing input snapshot')
    chosen={};restrictions=[]
    prefixes=['desktop/src','desktop/public','desktop/src-tauri/src','desktop/src-tauri/icons','desktop/src-tauri/capabilities','desktop/src-tauri/permissions','src','scripts']
    for rel in prefixes:
        folder=ROOT/rel
        if not folder.is_dir():continue
        for p in folder.rglob('*'):
            if any(x in {'__pycache__','node_modules','target','.git','.venv'} for x in p.parts):continue
            if not p.is_file():continue
            if any(x.startswith('.env') or 'private-key' in x or 'secret-key' in x for x in p.parts):restrictions.append(dict(path=p.relative_to(ROOT).as_posix(),reason='Sensitive file excluded'));continue
            if p.stat(follow_symlinks=False).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                restrictions.append(dict(path=p.relative_to(ROOT).as_posix(),reason='Reparse file not followed'));continue
            chosen[p.relative_to(ROOT).as_posix()]=p
    for pattern in ['desktop/*.json','desktop/*.ts','desktop/*.html','desktop/src-tauri/*.toml','desktop/src-tauri/*.json','desktop/src-tauri/*.rs','desktop/src-tauri/Cargo.lock','pyproject.toml','requirements*.txt','uv.lock']:
        for p in ROOT.glob(pattern):
            if p.is_file():chosen[p.relative_to(ROOT).as_posix()]=p
    for rel in ['.cargo/config.toml','desktop/.cargo/config.toml','desktop/src-tauri/.cargo/config.toml']:
        p=ROOT/rel
        if p.is_file():restrictions.append(dict(path=rel,sha256=sha(p),reason='Additional Cargo config present; separate source/config review required before any build; not copied'))
    tracked=set(git('ls-files','--cached','-z').split('\0'));status={r[3:]:r[:2] for r in load('baseline.json')['git']['status']}
    snap.mkdir(parents=True,exist_ok=False);records=[]
    for rel,p in sorted(chosen.items()):
        before=sha(p);dest=snap/rel;dest.parent.mkdir(parents=True,exist_ok=True)
        with p.open('rb') as incoming,dest.open('xb') as outgoing:
            while data:=incoming.read(1024*1024):outgoing.write(data)
        copied=sha(dest);after=sha(p)
        assert before==copied==after, 'Input changed during freeze: '+rel
        records.append(dict(path=rel,snapshot_path=dest.relative_to(ROOT).as_posix(),sha256=before,bytes=p.stat().st_size,
            source='Actual local workspace bytes, including existing uncommitted changes',vcs_status=status.get(rel,'tracked clean' if rel in tracked else 'untracked or ignored source'),
            participates_in_native_frontend_build=rel.startswith('desktop/'),participates_in_current_build=False,
            verification='PASS: source/snapshot/source SHA equal; does not confer trusted execution eligibility'))
    dump('D22_RELEASE_BUILD_INPUT_MANIFEST.json',dict(status='CONDITIONAL',source_snapshot_status='PASS' if not restrictions else 'CONDITIONAL',
        build_input_closure_status='BLOCKED',snapshot_root=snap.relative_to(ROOT).as_posix(),snapshot_purpose='Review-only byte freeze; never executed; inherits existing Low workspace context',
        actual_git=load('baseline.json')['git'],files=records,restrictions=restrictions,
        native_frontend_inputs=sum(r['participates_in_native_frontend_build'] for r in records),
        uncommitted_inputs=sum(r['vcs_status']!='tracked clean' for r in records),
        excluded=['original desktop/dist','original target','node_modules executable closure','Cargo cache executable closure','production .venv','all databases/DPAPI/.env'],
        tools='preflight.json',tool_closure_frozen=False,dependencies_frozen=False,build_executed=False))
    cargo=tomllib.loads((ROOT/'desktop/src-tauri/Cargo.lock').read_text('utf-8'))
    npm=json.loads((ROOT/'desktop/package-lock.json').read_text('utf-8'))
    rust_packages=[dict(name=r['name'],version=r['version'],source=safe_url(r.get('source')),declared_checksum=r.get('checksum'),actual_cache_checksum_verified=False) for r in cargo.get('package',[])]
    npm_packages=[dict(path=p,version=r.get('version'),resolved=safe_url(r.get('resolved')),declared_integrity=r.get('integrity'),actual_installed_closure_verified=False) for p,r in npm.get('packages',{}).items()]
    paths=[ROOT/'.desktop-tools/cargo/registry/cache',ROOT/'.desktop-tools/cargo/registry/src',ROOT/'.desktop-tools/npm-cache',ROOT/'desktop/node_modules']
    dump('D22_RELEASE_DEPENDENCY_PROVENANCE.json',dict(status='BLOCKED',cargo_lock_sha256=sha(ROOT/'desktop/src-tauri/Cargo.lock'),npm_lock_sha256=sha(ROOT/'desktop/package-lock.json'),
        cargo_packages=rust_packages,npm_packages=npm_packages,cache_locations=[dict(path=str(p),exists=p.exists()) for p in paths],
        completeness='NOT RUN: stopped at Low-toolchain gate; presence and lock-declared hashes do not prove complete/verified offline closure',
        python_runtime='Existing Python 3.14.5 audit only; production environment not copied, imported, installed or upgraded',
        tools='preflight.json',no_download_install_or_upgrade=True))
    dump('D22_RELEASE_ARTIFACT_INTEGRITY.json',dict(status='BLOCKED',candidate=None,actual_exe_sha256=None,exe_generated=False,
        pe_validation='NOT RUN',release_validation='NOT RUN',custom_protocol_validation='NOT RUN',two_independent_sha_methods='NOT RUN: no artifact',
        candidate_mic_sddl=None,candidate_dacl_sddl=None,second_build='NOT RUN',runtime_qualification='BLOCKED',reason='Toolchain preflight rejected build before invoking any compiler/CLI'))
    (OUT/'D22_RELEASE_CANDIDATE_SHA256.txt').write_text('BLOCKED: No Release candidate EXE was generated.\nActual candidate SHA256: unavailable.\nNo previous or expected digest is substituted.\n',encoding='utf-8')
    (OUT/'D22_RELEASE_BUILD_LOG_01.txt').write_text('STATUS: NOT RUN\nBuild prerequisite: BLOCKED (see preflight.json).\nPlanned, NOT EXECUTED: tauri build --no-bundle --features custom-protocol -- --locked --offline\nBuild command exit code: N/A; command was never invoked.\nNo compiler output, no EXE and no second build.\n',encoding='utf-8')
    print(json.dumps(dict(source_files=len(records),native_frontend_inputs=sum(r['participates_in_native_frontend_build'] for r in records),uncommitted=sum(r['vcs_status']!='tracked clean' for r in records),snapshot_status='DATA_ONLY',build='NOT RUN',dependency_closure='BLOCKED')),flush=True)
if __name__=='__main__':main()
