"""Offline regression with only loopback sockets (needed by Windows asyncio).

No provider requests are allowed; no environment/network-policy flag is changed.
"""
import ipaddress
import socket
import sys
import requests

_connect = socket.socket.connect
_resolve = socket.getaddrinfo


def local(host):
    if host=='localhost':
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def connect(sock,address):
    if not isinstance(address,tuple) or not local(address[0]):
        raise AssertionError('External network is forbidden during M3 regression')
    return _connect(sock,address)


def resolve(host,*args,**kwargs):
    if not local(host):
        raise AssertionError('External DNS is forbidden during M3 regression')
    return _resolve(host,*args,**kwargs)


def deny(*args,**kwargs):
    raise AssertionError('Provider HTTP is forbidden during M3 regression')


socket.socket.connect=connect
socket.getaddrinfo=resolve
requests.Session.send=deny

if __name__=='__main__':
    import pytest
    raise SystemExit(pytest.main(sys.argv[1:] or ['-q']))
