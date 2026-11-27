"""Inspect tool files without executing any build tool or loading npm/Rust code."""
import importlib.util,json,os,sys,tomllib
from pathlib import Path
from audit import ROOT,OUT,dump,sha

def main():
    spec=importlib.util.spec_from_file_location('verified_windows_query',OUT.parent/'d22_01/inspect_windows.py');wm=importlib.util.module_from_spec(spec);spec.loader.exec_module(wm)
    rust=ROOT/'.desktop-tools/rustup/toolchains/stable-x86_64-pc-windows-msvc'
    entries=[('system_python',Path('D:/Python/python.exe')),('project_python',ROOT/'.venv/Scripts/python.exe'),
        ('node',Path('C:/Program Files/nodejs/node.exe')),('npm_wrapper',Path('C:/Program Files/nodejs/npm.cmd')),
        ('npm_javascript',Path('C:/Program Files/nodejs/node_modules/npm/bin/npm-cli.js')),
        ('rustc',rust/'bin/rustc.exe'),('cargo',rust/'bin/cargo.exe'),
        ('tauri_wrapper',ROOT/'desktop/node_modules/.bin/tauri.cmd'),
        ('tauri_javascript',ROOT/'desktop/node_modules/@tauri-apps/cli/tauri.js'),
        ('tauri_native_binding',ROOT/'desktop/node_modules/@tauri-apps/cli-win32-x64-msvc/cli.win32-x64-msvc.node')]
    for version in sorted((ROOT/'.desktop-tools/msvc/VC/Tools/MSVC').glob('*')):
        for tool in ['cl.exe','link.exe']:entries.append(('msvc_'+tool,version/'bin/Hostx64/x64'/tool))
    for version in sorted((ROOT/'.desktop-tools/msvc/Windows Kits/10/bin').glob('*')):
        if version.is_dir():entries.append(('sdk_rc',version/'x64/rc.exe'))
    tools=[]
    for name,p in entries:
        row=dict(tool=name,path=str(p),security=wm.descriptor(p),executed=False,version_probe='NOT RUN: build preflight only')
        if p.is_file():row.update(sha256=sha(p),bytes=p.stat().st_size)
        label=row['security'].get('mandatory_label_sddl')
        row['explicit_low']=bool(label and ';;;LW)' in label)
        row['file_label_status']='BLOCKED' if row['explicit_low'] else 'UNKNOWN' if row['security'].get('mandatory_label_query_error') else 'CONDITIONAL' if p.exists() else 'BLOCKED'
        row['origin_status']='Local file identified; full origin/runtime closure not accepted for build'
        tools.append(row)
    packages=[]
    for name,p in [('npm',Path('C:/Program Files/nodejs/node_modules/npm/package.json')),
                   ('tauri',ROOT/'desktop/node_modules/@tauri-apps/cli/package.json'),
                   ('tauri_win32',ROOT/'desktop/node_modules/@tauri-apps/cli-win32-x64-msvc/package.json')]:
        if p.is_file():
            d=json.loads(p.read_text('utf-8'));packages.append(dict(name=name,path=str(p),sha256=sha(p),declared_version=d.get('version'),version_evidence='Installed package JSON only; CLI not run'))
    declared=[]
    for name in ['multirust-channel-manifest.toml','multirust-config.toml']:
        p=rust/'lib/rustlib'/name
        if p.is_file():
            d=tomllib.loads(p.read_text('utf-8'));declared.append(dict(path=str(p),sha256=sha(p),rustc_declared_version=d.get('pkg',{}).get('rustc',{}).get('version'),evidence='Local rustup declaration, not executed compiler attestation'))
    rid=wm.token_rid();low=[r['tool'] for r in tools if r['explicit_low']]
    result=dict(status='BLOCKED',current_process_rid=rid,current_process_use='Read-only audit, not build',
        python_audit=dict(path=sys.executable,version=sys.version,isolated=bool(sys.flags.isolated),no_site=bool(sys.flags.no_site)),
        tools=tools,installed_package_metadata=packages,rustup_declarations=declared,
        blockers=[dict(id='BUILD-IL-01',reason='Current process RID is Low (4096), not approved normal Medium build context'),
                  dict(id='BUILD-IL-02',reason='Existing Rust/Cargo/Tauri/MSVC-related tool files inherit explicit Low labels',tools=low),
                  dict(id='BUILD-SOURCE-01',reason='Complete toolchain/dependency origin and offline completeness not established; do not execute to discover gaps')],
        build_allowed=False,tools_executed=[],help_compatibility_probe='NOT RUN',offline_build='NOT RUN',mic_changed=False,alternate_runtime_created=False)
    dump('preflight.json',result)
    print(json.dumps(dict(status='BLOCKED',rid=rid,low_tools=low,tool_files_inspected=len(tools),build_tools_executed=0)),flush=True)
if __name__=='__main__':main()
