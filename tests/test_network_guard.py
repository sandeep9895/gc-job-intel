import socket

import pytest


def test_non_local_connection_is_blocked():
    s = socket.socket()
    try:
        with pytest.raises(RuntimeError, match="network blocked"):
            s.connect(("8.8.8.8", 443))
    finally:
        s.close()


def test_non_local_connect_ex_is_blocked():
    s = socket.socket()
    try:
        with pytest.raises(RuntimeError, match="network blocked"):
            s.connect_ex(("1.1.1.1", 443))
    finally:
        s.close()
