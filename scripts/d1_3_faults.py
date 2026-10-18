"""Supplemental loopback fault fixtures. Never substitute these for real M3 success evidence."""
from d1_3_desktop import ROOT,check_directory
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from datetime import datetime,timedelta,timezone
import argparse,json,socket,subprocess,sys,threading,time


def run(directory):
    directory=check_directory(directory);servers=[];children=[];paths={}
    base=json.loads((directory/'desktop-connection.json').read_text())
    def config(name,port):
        target=directory.parent/(directory.name+'_'+name);target.mkdir(exist_ok=False)
        (target/'desktop-connection.json').write_text(json.dumps(base|{'port':port}),encoding='utf-8')
        paths[name]=str(target/'desktop-connection.json');return target
    try:
        for name in ('timeout','mismatch'):
            class Handler(BaseHTTPRequestHandler):
                def do_GET(self):
                    if self.server.fixture_name=='timeout':time.sleep(5)
                    body=json.dumps({'api_version':'old-http.v0' if self.server.fixture_name=='mismatch' else 'lead-http.v1',
                        'data':{},'request_id':'00000000-0000-0000-0000-000000000000'}).encode()
                    try:self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(body)
                    except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
                def log_message(self,*args):pass
            server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.fixture_name=name
            config(name,server.server_port);servers.append(server);threading.Thread(target=server.serve_forever,daemon=True).start()
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        locked=config('locked',port)
        child=subprocess.Popen([sys.executable,'-B',str(ROOT/'scripts/d1_3_desktop.py'),'locked','--directory',str(locked)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);children.append((locked,child))
        (directory/'faults.json').write_text(json.dumps({'configurations':paths,'supplemental_transport_fixtures':['timeout','mismatch'],
            'locked_server':'actual Python create_app production mode, no database'}),encoding='utf-8')
        while not (directory/'faults.stop').exists():time.sleep(.2)
    finally:
        for server in servers:server.shutdown();server.server_close()
        for target,p in children:
            (target/'api.stop').touch()
            try:p.wait(timeout=10)
            except subprocess.TimeoutExpired:p.terminate();p.wait(timeout=5)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--directory',required=True);run(p.parse_args().directory)
