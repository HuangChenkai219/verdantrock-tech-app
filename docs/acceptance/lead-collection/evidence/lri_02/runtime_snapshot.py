"""Observe process paths/ports, never command lines, environment, credentials or HTTP."""
from datetime import datetime, timezone
import json
from pathlib import Path
import psutil
from audit import ROOT, OUT, dump, sha

if __name__=='__main__':
    workspaces=json.loads((OUT/'workspace-audit.json').read_text('utf-8'))
    wanted=['66709c82-9db4-4896-903c-546aa261a430','d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1']
    ports={w['settings.json']['port']:w['path'] for w in workspaces['workspaces'] if 'settings.json' in w and any(w['path'].endswith(x) for x in wanted)}
    natives=[]
    for p in psutil.process_iter(['pid','name','exe','create_time']):
        try:
            if 'verdantrock' in (p.info['name'] or '').lower():natives.append(p.info)
        except (psutil.NoSuchProcess,psutil.AccessDenied):pass
    listeners=[];status='PASS'
    try:
        for conn in psutil.net_connections(kind='tcp'):
            if conn.status!='LISTEN' or not conn.laddr or conn.laddr.port not in ports:continue
            row=dict(port=conn.laddr.port,address=conn.laddr.ip,pid=conn.pid,configured_workspace=ports[conn.laddr.port],process_owner_verified=False)
            try:
                proc=psutil.Process(conn.pid);row.update(executable=proc.exe(),created=proc.create_time())
            except (psutil.NoSuchProcess,psutil.AccessDenied):row['process_details']='UNKNOWN'
            listeners.append(row)
    except (psutil.AccessDenied,RuntimeError,OSError) as exc:
        status='BLOCKED'
        listeners.append(dict(status='BLOCKED',reason=type(exc).__name__,scope='OS TCP-table observation unavailable; no HTTP fallback attempted'))
    artifacts=[]
    for rel in ['desktop/src-tauri/target/debug/verdantrock-desktop.exe','desktop/artifacts/windows/verdantrock-desktop-d22.exe']:
        p=ROOT/rel
        artifacts.append(dict(path=rel,exists=p.is_file(),sha256=sha(p) if p.is_file() else None,trust='UNKNOWN: no DPAPI host unprotect or executable launch'))
    dump('runtime-snapshot.json',dict(utc=datetime.now(timezone.utc).isoformat(),status=status,native_processes=natives,configured_ports=ports,listeners=listeners,artifacts=artifacts,
        last_launch_is_historical=True,http_health='NOT RUN',native_database_read='NOT RUN',host_identity='BLOCKED',
        limits='No command-line/environment/desktop-connection/token/session/host-key contents read. A listener is not proof of API identity or actual UI database binding.'))
    print(json.dumps(dict(status=status,native_processes=len(natives),listeners=listeners,artifacts=artifacts)),flush=True)
