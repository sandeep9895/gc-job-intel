"""Test setup shared by every test in the repo.

Network guard: tests must never reach the internet or Google Cloud. Any socket connection to a
non-local address raises, so a test that forgot to mock Gemini fails loudly instead of making a
real (billable) call. Local addresses stay allowed because Apache Beam's test runner talks to a
local helper process.
"""
import socket

import pytest

_LOCAL = {"127.0.0.1", "::1", "localhost", "0.0.0.0", "::"}
_real_connect = socket.socket.connect
_real_connect_ex = socket.socket.connect_ex


def _is_local(address):
    if isinstance(address, str):          # unix socket path
        return True
    return address[0] in _LOCAL


def _guarded_connect(self, address):
    if not _is_local(address):
        raise RuntimeError(f"network blocked in tests: tried to connect to {address!r}")
    return _real_connect(self, address)


def _guarded_connect_ex(self, address):
    if not _is_local(address):
        raise RuntimeError(f"network blocked in tests: tried to connect to {address!r}")
    return _real_connect_ex(self, address)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    monkeypatch.setattr(socket.socket, "connect", _guarded_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", _guarded_connect_ex)
