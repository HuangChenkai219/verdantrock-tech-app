"""Network-blocked pytest entry compatible with Windows multiprocessing spawn.

Run from the existing project root. This script neither executes a provider nor
changes sandbox/network settings. Mock transports in tests continue to work.
"""
import socket
import sys
import requests


def deny_network(*args, **kwargs):
    raise AssertionError('External network is forbidden during M1 regression')


# Apply in the parent and in spawn children; local named-pipe IPC is unaffected.
requests.Session.send = deny_network
socket.getaddrinfo = deny_network
socket.create_connection = deny_network
socket.socket.connect = deny_network


if __name__ == '__main__':
    import pytest
    raise SystemExit(pytest.main(sys.argv[1:] or ['-q']))
