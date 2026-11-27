"""Process-local test firewall; no production settings, services or stores."""
import sys,socket,faulthandler,ipaddress
from pathlib import Path
import requests,pytest
ROOT=Path(__file__).resolve().parents[5]
sys.path.insert(0,str(ROOT/'tests'));sys.path.insert(0,str(ROOT/'src'))
def deny(*a,**k):raise AssertionError('LRI-01 offline test runner blocked external network')
def local(host):
 if host=='localhost':return True
 try:return ipaddress.ip_address(host).is_loopback
 except ValueError:return False
connect=socket.socket.connect;connect_ex=socket.socket.connect_ex;getaddrinfo=socket.getaddrinfo
def checked_connect(sock,address):
 if isinstance(address,tuple) and local(address[0]):return connect(sock,address)
 return deny()
def checked_connect_ex(sock,address):
 if isinstance(address,tuple) and local(address[0]):return connect_ex(sock,address)
 return deny()
def checked_getaddrinfo(host,*args,**kwargs):
 if local(host):return getaddrinfo(host,*args,**kwargs)
 return deny()
socket.socket.connect=checked_connect;socket.socket.connect_ex=checked_connect_ex;socket.getaddrinfo=checked_getaddrinfo
requests.sessions.Session.send=deny
class Progress:
 def pytest_runtest_logstart(self,nodeid,location):print('LRI_CASE_START '+nodeid,flush=True)
 def pytest_runtest_logreport(self,report):
  if report.when=='call':print('LRI_CASE_RESULT '+report.nodeid+' '+report.outcome,flush=True)
if __name__=='__main__':
 faulthandler.enable();faulthandler.dump_traceback_later(60,repeat=True)
 raise SystemExit(pytest.main(sys.argv[1:],plugins=[Progress()]))
