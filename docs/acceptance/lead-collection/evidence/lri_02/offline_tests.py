"""Offline-only, isolated LRI-02 contract tests. No application launch or host load."""
import faulthandler, ipaddress, socket, sys
from pathlib import Path
import pytest, requests

ROOT=Path(__file__).resolve().parents[5]
sys.path.insert(0,str(ROOT/'tests'));sys.path.insert(0,str(ROOT/'src'))

def denied(*args,**kwargs): raise AssertionError('LRI-02 forbids external network')
def local(host):
    if host=='localhost':return True
    try:return ipaddress.ip_address(host).is_loopback
    except ValueError:return False

connect=socket.socket.connect; connect_ex=socket.socket.connect_ex; lookup=socket.getaddrinfo
def checked_connect(sock,address):
    return connect(sock,address) if isinstance(address,tuple) and local(address[0]) else denied()
def checked_connect_ex(sock,address):
    return connect_ex(sock,address) if isinstance(address,tuple) and local(address[0]) else denied()
def checked_lookup(host,*args,**kwargs):return lookup(host,*args,**kwargs) if local(host) else denied()
socket.socket.connect=checked_connect;socket.socket.connect_ex=checked_connect_ex;socket.getaddrinfo=checked_lookup
requests.sessions.Session.send=denied

class Progress:
    def pytest_runtest_logstart(self,nodeid,location):print('LRI02_CASE '+nodeid,flush=True)

if __name__=='__main__':
    faulthandler.enable();faulthandler.dump_traceback_later(60,repeat=True)
    raise SystemExit(pytest.main(sys.argv[1:],plugins=[Progress()]))
