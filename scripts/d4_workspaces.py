"""Persistent, isolated desktop workspaces. No production writes or provider startup.

The CLI is a native-host interface: credentials stay in the private connection
file; renderer callers receive only the sanitized workspace summaries.
"""
from contextlib import closing,contextmanager
from datetime import datetime, timezone
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import subprocess
import sys
import time
from uuid import UUID, uuid4

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=Path(__file__).resolve()
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from verdantrock_leads.legacy_archive import RETIRED, is_d22_archive
ROLES={'researcher','admin','readonly','sales'}
FLAGS=('review_writes','export_writes','configuration_writes','control_writes','crm_writes','material_writes')
# Includes complete existing tree/database validation and cold Python imports.
# This is bounded waiting, not a reduced integrity or ownership requirement.
CHILD_START_TIMEOUT=180
MANAGER_START_TIMEOUT=210
MANAGER_STOP_TIMEOUT=25


class WorkspaceError(ValueError):
    """Safe fixed error code, never a path, token, SQL error or provider payload."""


def now():return datetime.now(timezone.utc).isoformat()


def canonical_uuid(value):
    try:
        if str(UUID(value))!=value:raise ValueError
        return value
    except (ValueError,TypeError,AttributeError):raise WorkspaceError('invalid_id') from None


def safe_path(path):
    path=Path(path).absolute()
    for part in (path,*path.parents):
        if part.is_symlink() or getattr(part,'is_junction',lambda:False)():raise WorkspaceError('unsafe_path')
    if path!=path.resolve():raise WorkspaceError('unsafe_path')
    if path.exists() and not path.is_dir() and (not path.is_file() or path.stat().st_nlink!=1):raise WorkspaceError('unsafe_path')
    return path


def base_path():return safe_path(ROOT/'data/test_tmp')


def workspace_path(identity):
    canonical_uuid(identity)
    return safe_path(base_path()/('d1_3_'+identity))


def name_value(value):
    if not isinstance(value,str) or not 1<=len(value.strip())<=80 or any(ord(c)<32 or ord(c)==127 for c in value):raise WorkspaceError('invalid_name')
    return value.strip()


def read_json(path):
    safe_path(path)
    try:
        if path.stat().st_size>1024*1024:raise ValueError
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError,TypeError):raise WorkspaceError('metadata_invalid') from None


def atomic_json(path,value):
    safe_path(path);temporary=path.with_name(path.name+'.'+str(uuid4())+'.tmp')
    with temporary.open('x',encoding='utf-8') as stream:
        json.dump(value,stream,ensure_ascii=False,indent=2);stream.flush();os.fsync(stream.fileno())
    # Windows readers may briefly hold the destination without FILE_SHARE_DELETE.
    # Keep the complete temporary file and retry sharing violations only.
    for attempt in range(40):
        try:os.replace(temporary,path);break
        except PermissionError:
            if attempt==39:raise
            time.sleep(.025)


@contextmanager
def file_lock(path):
    safe_path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a+b') as stream:
        if stream.tell()==0:stream.write(b'0');stream.flush()
        stream.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:raise WorkspaceError('workspace_busy') from None
        try:yield
        finally:
            stream.seek(0)
            if os.name=='nt':msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(stream.fileno(),fcntl.LOCK_UN)


@contextmanager
def registry():
    base=base_path();base.mkdir(parents=True,exist_ok=True)
    path=base/'d4-workspaces.json'
    with file_lock(base/'d4-registry.lock'):
        value=read_json(path) if path.exists() else {'version':1,'bound_path':str(path),'items':{},'operations':{},'selected_id':None}
        if value.get('version')!=1 or value.get('bound_path')!=str(path) or not isinstance(value.get('items'),dict) or not isinstance(value.get('operations'),dict):raise WorkspaceError('registry_invalid')
        yield value


def save_registry(value):atomic_json(base_path()/'d4-workspaces.json',value)


def mutation(operation,command,payload,callback):
    canonical_uuid(operation)
    digest=hashlib.sha256(json.dumps([command,payload],sort_keys=True).encode()).hexdigest()
    with registry() as store:
        prior=store['operations'].get(operation)
        if prior:
            if prior['digest']!=digest:raise WorkspaceError('operation_conflict')
            if 'result' not in prior:raise WorkspaceError(prior.get('error','operation_incomplete'))
            return prior['result']
        store['operations'][operation]={'digest':digest,'command':command,'state':'pending'};save_registry(store)
        try:result=callback(store)
        except WorkspaceError as exc:
            if str(exc) in {'workspace_start_timeout','workspace_stop_timeout'}:
                run=read_run(workspace_path(payload[0]))
                store['operations'][operation].update(workspace_id=payload[0],run_id=run.get('run_id') if run else None,uncertain=True)
            else:store['operations'][operation]['error']=str(exc)
            save_registry(store);raise
        store['operations'][operation].update(state='completed',result=result);save_registry(store)
        return result


def validate_workspace(directory,*,databases=True):
    directory=safe_path(directory)
    identity=canonical_uuid(directory.name.removeprefix('d1_3_'))
    if directory!=workspace_path(identity) or not directory.is_dir():raise WorkspaceError('workspace_missing')
    # The whole tree is bounded to one isolated authority. Reject linked journals,
    # config files, artifact folders and nested reparse points before opening SQL.
    if databases:
        count=0
        for parent,folders,files in os.walk(directory,followlinks=False):
            for filename in folders+files:
                safe_path(Path(parent)/filename);count+=1
                if count>50000:raise WorkspaceError('workspace_too_large')
    manifest=read_json(directory/'d13-manifest.json')
    if manifest.get('directory')!=str(directory) or manifest.get('development_only') is not True or manifest.get('real_network_enabled') is not False:raise WorkspaceError('manifest_invalid')
    settings=read_json(directory/'settings.json');config=read_json(directory/'desktop-connection.json')
    if any(type(value.get(flag,False)) is not bool for value in (manifest,config) for flag in FLAGS):raise WorkspaceError('module_flags_mismatch')
    expected={'isolated_root':directory,'database':directory/'leads.sqlite3','osm_database':directory/'osm_leads.sqlite3','worker_database':directory/'worker.sqlite3','config_dir':ROOT/'config'}
    if settings.get('mode')!='development' or settings.get('host','127.0.0.1')!='127.0.0.1' or any(settings.get(key)!=str(path) for key,path in expected.items()):raise WorkspaceError('settings_invalid')
    if config.get('development_only') is not True or type(settings.get('port')) is not int or not 1024<=settings['port']<=65535 or config.get('port')!=settings['port']:raise WorkspaceError('settings_invalid')
    if any(bool(config.get(flag,False))!=bool(manifest.get(flag,False)) for flag in FLAGS):raise WorkspaceError('module_flags_mismatch')
    if not (directory/'management.sqlite3').is_file():raise WorkspaceError('managed_identity_required')
    if not databases:return manifest
    versions={'leads.sqlite3':('alembic_version','version_num',{'0007'}),'osm_leads.sqlite3':('alembic_version','version_num',{'osm0001'}),'worker.sqlite3':('alembic_version','version_num',{'worker0001','worker0002','worker0003','worker0004','worker0005'}),'protocol.sqlite3':('alembic_version','version_num',{'acra_batch0002'}),'management.sqlite3':('management_version','version',{'management0001'}),'crm.sqlite3':('crm_version','version',{'crm0001'}),'material.sqlite3':('material_version','version',{'material0001'})}
    if any(path.name not in versions for path in directory.rglob('*.sqlite3')):raise WorkspaceError('unsupported_database')
    required={'leads.sqlite3','osm_leads.sqlite3','worker.sqlite3'}
    if manifest.get('control_writes'):required.add('protocol.sqlite3')
    if manifest.get('export_writes') or manifest.get('configuration_writes'):required.add('management.sqlite3')
    for flag,filename in [('crm_writes','crm.sqlite3'),('material_writes','material.sqlite3')]:
        if manifest.get(flag):required.add(filename)
    for filename in required:
        if not (directory/filename).is_file():raise WorkspaceError('database_missing')
    for filename,(table,column,allowed) in versions.items():
        path=directory/filename
        if not path.exists():continue
        try:
            with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as con:
                con.execute('PRAGMA query_only=ON')
                if con.execute('PRAGMA integrity_check').fetchall()!=[('ok',)] or con.execute('PRAGMA foreign_key_check').fetchone():raise WorkspaceError('database_invalid')
                rows=con.execute(f'SELECT {column} FROM {table}').fetchall()
                if len(rows)!=1 or rows[0][0] not in allowed:raise WorkspaceError('unsupported_schema')
                if filename in {'management.sqlite3','crm.sqlite3','material.sqlite3'} and con.execute(f'SELECT bound_path FROM {table}').fetchone()[0]!=str(path):raise WorkspaceError('database_identity_mismatch')
                if filename=='worker.sqlite3':
                    meta=dict(con.execute('SELECT key,value FROM worker_meta'))
                    if meta.get('authority_path')!=str(path) or meta.get('mode')!='isolated_only':raise WorkspaceError('database_identity_mismatch')
        except sqlite3.DatabaseError:raise WorkspaceError('database_invalid') from None
    if bool(settings.get('test_ingress',False))!=(manifest.get('d7_mode')=='synthetic_test_persistence'):
        raise WorkspaceError('test_storage_mode_mismatch')
    if settings.get('test_ingress'):
        from verdantrock_leads.lead_collection.test_ingress import TestIngress,IngressError
        try:TestIngress(directory)
        except (IngressError,sqlite3.DatabaseError):raise WorkspaceError('test_storage_schema_invalid') from None
    return manifest


def discover():
    base=base_path()
    if not base.exists():return []
    result=[]
    for path in base.iterdir():
        if not path.name.startswith('d1_3_'):continue
        try:canonical_uuid(path.name[5:])
        except WorkspaceError:continue
        if not (path/'d13-manifest.json').exists():continue
        result.append(path)
    return sorted(result,key=lambda path:path.name)


def modules(manifest):
    return ['leads','worker']+[name for name,flag in [('configuration','configuration_writes'),('control','control_writes'),('crm','crm_writes'),('material','material_writes')] if manifest.get(flag)]


def process_owned(run,directory):
    try:
        import psutil
        process=psutil.Process(run['pid']);args=process.cmdline()
        return abs(process.create_time()-run['create_time'])<.01 and any(Path(arg).absolute()==SCRIPT for arg in args if arg.endswith('.py')) and '--internal-supervise' in args and run['run_id'] in args and directory.name[5:] in args
    except (ImportError,KeyError,TypeError,OSError,ValueError):return False
    except Exception:return False


def read_run(directory):
    path=directory/'d4-run.json'
    return read_json(path) if path.exists() else None


def summary(directory,entry=None):
    identity=directory.name[5:];entry=entry or {};reason=None;manifest={};cleanup_unverified=False
    try:
        manifest=validate_workspace(directory,databases=False)
        run=read_run(directory);running=bool(run and process_owned(run,directory))
        state='running' if running else 'ready' if entry else 'adoptable'
        if not running:reason='database_validation_required_before_open'
        if run and run.get('state')=='stop_incomplete':
            state='unavailable';reason='owned_shutdown_incomplete';cleanup_unverified=True
    except WorkspaceError as exc:state='unavailable';reason=str(exc);running=False
    if is_d22_archive(directory):state='unavailable';reason=RETIRED
    return dict(id=identity,name=entry.get('name','Recovered '+identity[:8]),state=state,created=entry.get('created'),last_used=entry.get('last_used'),modules=modules(manifest),role=entry.get('role','researcher'),reason=reason,running=running,worker_state='cleanup_unverified' if cleanup_unverified else 'offline_approved_queue_only' if (manifest.get('d6_mode')=='offline_compiled' or manifest.get('d8_mode')=='retained_acra_replay' or (manifest.get('d10_mode')=='approved_osm_package' or manifest.get('d12_mode')=='received_acra_synthetic_test' or manifest.get('d18_mode')=='collection_control_offline')) and running else 'stopped' if manifest.get('d6_mode')=='offline_compiled' or manifest.get('d8_mode')=='retained_acra_replay' or (manifest.get('d10_mode')=='approved_osm_package' or manifest.get('d12_mode')=='received_acra_synthetic_test' or manifest.get('d18_mode')=='collection_control_offline') else 'paused_by_workspace_policy')


def list_workspaces():
    with registry() as store:
        paths={path.name[5:]:path for path in discover()}
        paths.update({identity:workspace_path(identity) for identity in store['items']})
        return {'items':[summary(path,store['items'].get(identity)) for identity,path in paths.items()],'selected_id':store.get('selected_id')}


def adopt(identity,name,operation):
    directory=workspace_path(identity);name=name_value(name)
    def work(store):
        validate_workspace(directory)
        if identity in store['items']:raise WorkspaceError('already_adopted')
        if foreign_running(directory):raise WorkspaceError('shared_running_requires_stop')
        store['items'][identity]={'name':name,'created':now(),'last_used':None,'role':'researcher'}
        return summary(directory,store['items'][identity])
    return mutation(operation,'adopt',[identity,name],work)


def rename(identity,name,operation):
    directory=workspace_path(identity);name=name_value(name)
    def work(store):
        if identity not in store['items']:raise WorkspaceError('adoption_required')
        store['items'][identity]['name']=name
        return summary(directory,store['items'][identity])
    return mutation(operation,'rename',[identity,name],work)


def create(name,operation,*,fresh_business=False,fresh_osm=False):
    name=name_value(name)
    def work(store):
        from d1_3_desktop import prepare
        directory=prepare(material_writes=True,crm_writes=True,control_writes=True,fresh_business=fresh_business,fresh_osm=fresh_osm)
        validate_workspace(directory);identity=directory.name[5:]
        store['items'][identity]={'name':name,'created':now(),'last_used':None,'role':'researcher'}
        return summary(directory,store['items'][identity])
    return mutation(operation,'create',[name],work)


def refresh_session(directory,role):
    if role not in ROLES:raise WorkspaceError('invalid_role')
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.management.identity import FixtureIdentityAdapter,VerifiedIdentity
    if not (directory/'management.sqlite3').is_file():raise WorkspaceError('managed_identity_required')
    service=ManagementService(directory/'management.sqlite3',isolated_root=directory)
    employees=read_json(directory/'d14b-employees.json')
    try:
        employee=service.get(employees[role]);value=employee['value']
        expected_countries=['SG','MY'] if read_json(directory/'d13-manifest.json').get('configuration_writes') else ['SG']
        if employee['kind']!='employee' or value['enabled'] is not True or value['role']!=role or value['countries']!=expected_countries or value['issuer']!=FixtureIdentityAdapter.issuer or value['subject']!=directory.name+'-'+role:raise ValueError
    except (KeyError,ValueError):raise WorkspaceError('fixture_identity_unavailable') from None
    # These are new challenge/login records. Old expiries, revocations, employee
    # UUIDs, countries, role grants and Worker authorities are never rewritten.
    adapter=FixtureIdentityAdapter();challenge=service.challenge();code=secrets.token_urlsafe(48)
    adapter.register(code,VerifiedIdentity(adapter.issuer,value['subject']))
    session=service.login(challenge['state'],code,adapter)
    return {'token':session['access_token'],'expires_at':session['expires_at']}


def port_available(port):
    with socket.socket() as sock:
        try:sock.bind(('127.0.0.1',port));return True
        except OSError:return False


def child_listening(process,port):
    """Readiness belongs to our API child, never an unrelated port occupant."""
    try:
        import psutil
        parent=psutil.Process(process.pid)
        return any(connection.status==psutil.CONN_LISTEN and connection.laddr.ip=='127.0.0.1' and connection.laddr.port==port for owned in [parent,*parent.children(recursive=True)] for connection in owned.net_connections(kind='tcp'))
    except Exception:return False


def foreign_running(directory):
    # A prior D1.3 supervisor or any unknown listener is never stopped, adopted
    # into ownership, or given rewritten credentials by this manager.
    port=read_json(directory/'settings.json')['port']
    if not port_available(port):return True
    try:
        import psutil
    except ImportError:raise WorkspaceError('process_inspection_unavailable') from None
    # A Windows venv redirector can be our supervisor's ancestor. It is not a
    # second service. All other same-workspace internal processes are blockers.
    ancestors=set();ancestor=psutil.Process()
    # Do not require access to unrelated protected ancestors (e.g. the Windows
    # app host). Only a proven near ancestor can be exempted as our redirector.
    for _ in range(4):
        try:
            parent=ancestor.ppid()
            if not parent:break
            ancestors.add(parent);ancestor=psutil.Process(parent)
        except psutil.Error:break
    for process in psutil.process_iter(['pid','cmdline']):
        try:
            args=process.info['cmdline'] or []
            if process.pid!=os.getpid() and any('d1_3_desktop.py' in arg for arg in args) and str(directory) in args:return True
            if (process.pid not in ancestors|{os.getpid()} and str(SCRIPT) in args and directory.name[5:] in args
                    and any(mode in args for mode in ('--internal-api','--internal-worker','--internal-supervise'))):return True
        except (psutil.AccessDenied,psutil.NoSuchProcess):continue
    return False


def start(identity,role,operation):
    directory=workspace_path(identity)
    if is_d22_archive(directory):raise WorkspaceError(RETIRED)
    if role not in ROLES:raise WorkspaceError('invalid_role')
    def work(store):
        if identity not in store['items']:raise WorkspaceError('adoption_required')
        validate_workspace(directory)
        with file_lock(directory/'d4-start.lock'):
            run=read_run(directory)
            if run and process_owned(run,directory):
                # Login is legal even while the API is live; it reads management
                # sessions dynamically. Preserve the existing port and run nonce.
                config=read_json(directory/'desktop-connection.json')
                config.update(refresh_session(directory,role));config['system_writes']=True
                atomic_json(directory/'desktop-connection.json',config)
            else:
                with file_lock(directory/'d4-run.lock'):pass
                if foreign_running(directory):raise WorkspaceError('shared_running_requires_stop')
                config=read_json(directory/'desktop-connection.json')
                config.update(refresh_session(directory,role));config['system_writes']=True
                atomic_json(directory/'desktop-connection.json',config)
                run_id=str(uuid4());run_path=directory/'d4-runs'/run_id;safe_path(run_path);run_path.mkdir(parents=True)
                with (run_path/'supervisor.log').open('a',encoding='utf-8') as log:
                    process=subprocess.Popen([sys.executable,'-B',str(SCRIPT),'--internal-supervise','--id',identity,'--run',run_id],cwd=ROOT,stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                deadline=time.monotonic()+MANAGER_START_TIMEOUT
                while time.monotonic()<deadline:
                    if process.poll() is not None:raise WorkspaceError('workspace_start_failed')
                    run=read_run(directory)
                    if run and run.get('run_id')==run_id and run.get('state')=='running' and process_owned(run,directory):break
                    time.sleep(.1)
                else:raise WorkspaceError('workspace_start_timeout')
            store['items'][identity].update(last_used=now(),role=role);store['selected_id']=identity
            result=summary(directory,store['items'][identity]);result['configPath']=str(directory/'desktop-connection.json')
            return result
    return mutation(operation,'start',[identity,role],work)


def status(identity):
    directory=workspace_path(identity)
    with registry() as store:return summary(directory,store['items'].get(identity))


def receipt(operation):
    canonical_uuid(operation)
    with registry() as store:
        value=store['operations'].get(operation)
        if value is None:raise WorkspaceError('operation_not_found')
        result={'operation_id':operation,'command':value.get('command'),'action':value.get('command'),'state':'completed' if 'result' in value else 'failed' if 'error' in value else 'pending'}
        if 'result' in value:result['result']=value['result']
        if 'error' in value:result['error']='workspace_'+value['error'] if not value['error'].startswith('workspace_') else value['error']
        if value.get('uncertain'):
            result['workspace_id']=value['workspace_id']
            directory=workspace_path(value['workspace_id']);run=read_run(directory)
            current=summary(directory,store['items'].get(value['workspace_id']));result['status']=current
            # This query never replays commands. A nonce-matched live service or
            # verified graceful-stop receipt can resolve a lost CLI response.
            if run and value.get('run_id')==run.get('run_id'):
                if value.get('command')=='start' and current['running']:
                    result.update(state='completed',result=current|{'configPath':str(directory/'desktop-connection.json')})
                elif run.get('state')=='stopped':
                    proof=directory/'d4-runs'/run['run_id']/'receipt.json'
                    if proof.exists() and read_json(proof).get('owned_children_stopped') is True:
                        if value.get('command')=='stop':result.update(state='completed',result=current)
                        else:result.update(state='failed',error='workspace_start_failed')
        return result


def stop(identity,operation):
    directory=workspace_path(identity)
    def work(store):
        if identity not in store['items']:raise WorkspaceError('adoption_required')
        validate_workspace(directory,databases=False)
        with file_lock(directory/'d4-start.lock'):
            run=read_run(directory)
            if run and process_owned(run,directory):
                canonical_uuid(run['run_id']);safe_path(directory/'d4-runs'/run['run_id']/'stop').touch()
                deadline=time.monotonic()+MANAGER_STOP_TIMEOUT
                while process_owned(run,directory) and time.monotonic()<deadline:time.sleep(.1)
                if process_owned(run,directory):raise WorkspaceError('workspace_stop_timeout')
        return summary(directory,store['items'][identity])
    return mutation(operation,'stop',[identity],work)


def finish_child(process,mode,identity,run_id):
    """Graceful marker first; forced cleanup validates every launcher descendant."""
    try:process.wait(timeout=6);return
    except subprocess.TimeoutExpired:pass
    import psutil
    try:
        parent=psutil.Process(process.pid);born=parent.create_time()
        candidates=[parent,*parent.children(recursive=True)]
        verified=[]
        for candidate in candidates:
            args=candidate.cmdline()
            if candidate.create_time()<born-.01 or '--internal-'+mode not in args or identity not in args or run_id not in args or str(SCRIPT) not in args:raise WorkspaceError('owned_shutdown_incomplete')
            verified.append((candidate,candidate.create_time()))
        # The actual interpreter exits before its Windows venv redirector.
        for candidate,created in reversed(verified):
            try:
                if abs(candidate.create_time()-created)>.01:raise WorkspaceError('owned_shutdown_incomplete')
                candidate.terminate()
            except psutil.NoSuchProcess:pass
        _,alive=psutil.wait_procs([candidate for candidate,_ in verified],timeout=3)
        if alive:raise WorkspaceError('owned_shutdown_incomplete')
        process.wait(timeout=1)
    except (psutil.NoSuchProcess,psutil.AccessDenied,subprocess.TimeoutExpired):raise WorkspaceError('owned_shutdown_incomplete') from None


def finish_children(children,identity,run_id):
    failures=[]
    for mode,process,log in children:
        try:finish_child(process,mode,identity,run_id)
        except WorkspaceError:failures.append(mode)
        finally:log.close()
    return failures


def supervise(identity,run_id):
    import psutil
    directory=workspace_path(identity)
    if is_d22_archive(directory):raise WorkspaceError(RETIRED)
    canonical_uuid(run_id);validate_workspace(directory)
    run_path=safe_path(directory/'d4-runs'/run_id)
    if not run_path.is_dir():raise WorkspaceError('run_missing')
    from d24_environment import registered
    recover_children=registered(directory)
    children=[];run={'pid':os.getpid(),'create_time':psutil.Process().create_time(),'run_id':run_id,'state':'starting','created':now()}
    def spawn(mode,log):
        return subprocess.Popen([sys.executable,'-B',str(SCRIPT),'--internal-'+mode,'--id',identity,'--run',run_id],
            cwd=ROOT,stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))

    def restart(index,mode,process,log):
        # A dead venv redirector can leave an interpreter alive. Never start an
        # overlapping component or terminate an unverified PID.
        expected=['--internal-'+mode,'--id',identity,'--run',run_id]
        for candidate in psutil.process_iter(['cmdline']):
            args=candidate.info['cmdline'] or []
            if len(args)>=6 and args[-5:]==expected and args[-6]==str(SCRIPT):
                raise WorkspaceError('owned_child_still_present')
        attempts=run.setdefault('child_restarts',{})
        if attempts.get(mode,0)>=3:raise WorkspaceError('owned_child_restart_limit')
        attempts[mode]=attempts.get(mode,0)+1
        log.write(json.dumps(dict(component=mode,stage='restart_after_exit',exit_code=process.returncode,at=now()))+'\n');log.flush()
        replacement=spawn(mode,log)
        children[index]=(mode,replacement,log)
        run['children'][mode]=replacement.pid
        run['heartbeat']=now()
        atomic_json(directory/'d4-run.json',run)

    with file_lock(directory/'d4-run.lock'):
        if foreign_running(directory):raise WorkspaceError('shared_running_requires_stop')
        atomic_json(directory/'d4-run.json',run)
        try:
            for mode in ('api','worker'):
                log=(run_path/(mode+'.log')).open('a',encoding='utf-8')
                process=spawn(mode,log)
                children.append((mode,process,log))
            run['children']={mode:process.pid for mode,process,_ in children};atomic_json(directory/'d4-run.json',run)
            deadline=time.monotonic()+CHILD_START_TIMEOUT
            port=read_json(directory/'settings.json')['port']
            while not child_listening(children[0][1],port):
                run['heartbeat']=now();run['child_exits']={mode:process.poll() for mode,process,_ in children};atomic_json(directory/'d4-run.json',run)
                if any(process.poll() is not None for _,process,_ in children) or time.monotonic()>deadline:raise WorkspaceError('workspace_start_failed')
                time.sleep(.1)
            run['state']='running';run['heartbeat']=now();atomic_json(directory/'d4-run.json',run)
            next_heartbeat=time.monotonic()+2
            while not (run_path/'stop').exists():
                for index,(mode,process,log) in enumerate(children):
                    if process.poll() is None:continue
                    if not recover_children:raise WorkspaceError('owned_child_exited')
                    if (run_path/'stop').exists():break
                    restart(index,mode,process,log)
                if time.monotonic()>=next_heartbeat:
                    run['heartbeat']=now();run['child_exits']={mode:process.poll() for mode,process,_ in children}
                    atomic_json(directory/'d4-run.json',run);next_heartbeat=time.monotonic()+2
                time.sleep(.2)
        finally:
            for mode,_,_ in children:(run_path/(mode+'.stop')).touch()
            failures=finish_children(children,identity,run_id)
            if failures:
                run['state']='stop_incomplete';run['cleanup_incomplete']=failures
                atomic_json(directory/'d4-run.json',run)
                raise WorkspaceError('owned_shutdown_incomplete')
            run['state']='stopped';run['stopped']=now();atomic_json(directory/'d4-run.json',run)
            atomic_json(run_path/'receipt.json',{'owned_children_stopped':True,'worker_state':'owned_worker_stopped','external_http_requests':0})


def internal_child(mode,identity,run_id):
    started=time.monotonic()
    def progress(stage):
        # Fixed startup checkpoints only; never include session/configuration.
        print(json.dumps({'component':mode,'stage':stage,'elapsed_seconds':round(time.monotonic()-started,3)}),flush=True)
    progress('child_enter')
    directory=workspace_path(identity)
    if is_d22_archive(directory):raise WorkspaceError(RETIRED)
    canonical_uuid(run_id)
    import faulthandler
    faulthandler.dump_traceback_later(20,file=sys.stderr)
    progress('workspace_validation_begin');validate_workspace(directory);progress('workspace_validation_complete')
    run=read_run(directory)
    import psutil
    # Windows venv redirectors may insert an interpreter launcher between the
    # Popen handle and Python. Require the verified supervisor in the ancestry.
    if not run or run['run_id']!=run_id or not process_owned(run,directory):raise WorkspaceError('run_ownership_invalid')
    from verdantrock_leads.worker.process_ownership import has_ancestor
    if not has_ancestor(psutil.Process(),run['pid'],run['create_time']):raise WorkspaceError('run_ownership_invalid')
    progress('ownership_verified')
    from d1_3_desktop import api_child,worker_child
    progress('application_import_complete')
    path=safe_path(directory/'d4-runs'/run_id/(mode+'.stop'))
    if mode=='api':api_child(directory,stop_file=path,startup_progress=progress)
    else:
        faulthandler.cancel_dump_traceback_later()
        worker_child(directory,initialize=False,idle=True,stop_file=path)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',nargs='?',choices=['list','create','adopt','rename','start','status','stop','receipt'])
    parser.add_argument('--id');parser.add_argument('--name');parser.add_argument('--role',default='researcher',choices=sorted(ROLES));parser.add_argument('--operation-id');parser.add_argument('--run')
    for mode in ('supervise','api','worker'):parser.add_argument('--internal-'+mode,action='store_true')
    args=parser.parse_args()
    try:
        if args.internal_supervise:supervise(args.id,args.run);return
        if args.internal_api or args.internal_worker:internal_child('api' if args.internal_api else 'worker',args.id,args.run);return
        if args.command=='list':result=list_workspaces()
        elif args.command=='create':result=create(args.name,args.operation_id)
        elif args.command=='adopt':result=adopt(args.id,args.name,args.operation_id)
        elif args.command=='rename':result=rename(args.id,args.name,args.operation_id)
        elif args.command=='start':result=start(args.id,args.role,args.operation_id)
        elif args.command=='status':result=status(args.id)
        elif args.command=='stop':result=stop(args.id,args.operation_id)
        elif args.command=='receipt':result=receipt(args.operation_id)
        else:raise WorkspaceError('command_required')
        print(json.dumps({'ok':True,'data':result},ensure_ascii=False))
    except WorkspaceError as exc:
        code=str(exc)
        print(json.dumps({'ok':False,'error':{'code':code if code.startswith('workspace_') else 'workspace_'+code}}));raise SystemExit(2)
    except Exception:
        if args.internal_supervise or args.internal_api or args.internal_worker:
            import traceback
            traceback.print_exc(file=sys.stderr)
        print(json.dumps({'ok':False,'error':{'code':'workspace_operation_failed'}}));raise SystemExit(2)


if __name__=='__main__':main()
