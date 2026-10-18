"""Real loopback TLS + inert WeCom. Never redirects to or requests external hosts.

The ephemeral self-signed fixture is trusted only by this test client. It is not
a company certificate, public callback, browser SSO or production deployment.
"""
from http.cookies import SimpleCookie
import http.client
import json
from pathlib import Path
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
from threading import Thread
import time
from urllib.parse import parse_qs,urlencode,urlsplit
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))


def rehearsal():
    from pydantic import SecretStr
    import uvicorn
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.management.contracts import EmployeeWrite
    from verdantrock_leads.management.wecom import WecomSettings
    from verdantrock_leads.management.wecom_gateway import ServerWecomGateway,OfflineWecomTransport
    from verdantrock_leads.management.wecom_trial import IdentityTrial,create_rehearsal_app
    from verdantrock_leads.lead_collection.trial_preparation import database_snapshot
    binary=shutil.which('openssl')
    if not binary:raise RuntimeError('local_tls_fixture_tool_missing')
    run_id=str(uuid4());directory=ROOT/'data/test_tmp'/('m3_3_1_https_'+run_id)
    directory.mkdir(parents=True,exist_ok=False)
    cert,key=directory/'loopback-test-cert.pem',directory/'loopback-test-key.pem'
    # Test-only key; no global trust-store, firewall, proxy or network-policy edit.
    command=[binary,'req','-x509','-newkey','rsa:2048','-nodes','-keyout',str(key),'-out',str(cert),
        '-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost,IP:127.0.0.1']
    subprocess.run(command,check=True,timeout=30,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    databases={n:database_snapshot(ROOT/'data'/n) for n in ('leads.sqlite3','osm_leads.sqlite3','acra_tasks.sqlite3')}
    management=ManagementService.create(directory/'identity.sqlite3',isolated_root=directory)
    config=WecomSettings(corp_id='ww_isolated_company',agent_id='1000002',
        redirect_uri='https://localhost/v1/auth/wecom/callback')
    employee=management.bootstrap_employee(EmployeeWrite(issuer=config.issuer,subject='researcher_001',
        display_name='ISOLATED REHEARSAL',role='researcher',countries=['SG']))
    gate=IdentityTrial.prepare_rehearsal(management,config,employee['id'])
    wire=OfflineWecomTransport()
    gateway=ServerWecomGateway(config,lambda:SecretStr('ISOLATED-TEST-SECRET'),wire,attempt_guard=gate)
    app=create_rehearsal_app(management,config,gateway,gate)
    captured={};original=app.state.flow.start
    def capture():
        value=original();captured.update(parse_qs(urlsplit(value[0]['authorization_url']).query));return value
    app.state.flow.start=capture
    code=secrets.token_urlsafe(32)
    wire.register_login(code,dict(errcode=0,userid='researcher_001'),dict(errcode=0,userid='researcher_001',status=1))
    listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(16)
    port=listener.getsockname()[1]
    runtime=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,
        ssl_certfile=str(cert),ssl_keyfile=str(key),ssl_version=ssl.PROTOCOL_TLS_SERVER,
        access_log=False,proxy_headers=False,server_header=False,log_level='critical'))
    thread=Thread(target=runtime.run,kwargs={'sockets':[listener]},daemon=True)
    context=ssl.create_default_context(cafile=str(cert))
    context.minimum_version=ssl.TLSVersion.TLSv1_2
    cookies={};statuses=[];tls_versions=set();started=time.monotonic()
    def request(method,path,*,origin=False):
        headers={'Host':'localhost'}
        if origin:headers['Origin']='https://localhost'
        selected=[f'{name}={v.value}' for name,v in cookies.items() if path.startswith(v['path'] or '/')]
        if selected:headers['Cookie']='; '.join(selected)
        conn=http.client.HTTPSConnection('127.0.0.1',port,context=context,timeout=5)
        try:
            conn.request(method,path,headers=headers);response=conn.getresponse()
            if conn.sock:tls_versions.add(conn.sock.version())
            body=response.read(8192)
            for name,value in response.getheaders():
                if name.lower()=='set-cookie':
                    parsed=SimpleCookie();parsed.load(value)
                    for k,v in parsed.items():
                        assert v['secure'] and v['httponly']
                        if v['max-age']=='0':cookies.pop(k,None)
                        else:cookies[k]=v
            assert response.getheader('Cache-Control')=='no-store'
            statuses.append(response.status)
            return response.status,body
        finally:conn.close()
    try:
        thread.start()
        for _ in range(100):
            if runtime.started:break
            if not thread.is_alive():raise RuntimeError('local_tls_start_failed')
            time.sleep(.05)
        if not runtime.started:raise RuntimeError('local_tls_start_timeout')
        request('GET','/health')
        request('GET','/v1/auth/wecom/start')
        request('GET','/v1/auth/wecom/callback?'+urlencode(dict(state=captured['state'][0],code=code)))
        _,body=request('GET','/v1/me')
        assert json.loads(body)['id']==employee['id']
        request('GET','/v1/identity/admin-probe')
        request('POST','/v1/auth/logout',origin=True)
        request('GET','/v1/me')
        assert statuses==[200,200,200,200,403,200,401] and len(wire.calls)==5
        with management.connect() as con:
            audit=[dict(x) for x in con.execute('SELECT * FROM audit')]
        assert code not in json.dumps(audit) and code.encode() not in management.path.read_bytes()
    finally:
        runtime.should_exit=True;thread.join(timeout=10);listener.close();gateway.invalidate()
        if thread.is_alive():raise RuntimeError('local_tls_stop_failed')
        # Only the fixture key just created here is removed; never touch a real cert.
        key.unlink(missing_ok=True)
    after={n:database_snapshot(ROOT/'data'/n) for n in databases}
    assert after==databases
    result=dict(execution_id=run_id,trial=gate.summary(),synthetic=True,real_wecom_api_attempts=0,
        localhost_https_requests=len(statuses),http_statuses=statuses,tls_versions=sorted(tls_versions),
        certificate_validation=True,certificate_scope='ephemeral_local_fixture_only',
        company_https_verified=False,external_browser_authorization_started=False,
        original_employee_uuid_preserved=True,rbac_admin_denied=True,revoked_session_denied=True,
        sensitive_audit_check_passed=True,formal_databases_unchanged=True,worker_started=False,
        production_access=False,elapsed_seconds=round(time.monotonic()-started,3))
    destination=ROOT/'data/diagnostics'/('m3_3_1_https_'+run_id+'.json')
    with destination.open('x',encoding='utf-8') as output:json.dump(result,output,indent=2)
    return result


if __name__=='__main__':
    try:print(json.dumps(rehearsal(),indent=2))
    except Exception:
        print(json.dumps(dict(error_code='isolated_https_rehearsal_failed',real_wecom_api_attempts=0)))
        raise SystemExit(2)
