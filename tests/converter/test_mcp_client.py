import sys
from pathlib import Path

import pytest

from fusion2solidcraft.mcp_client import McpClient, McpError, McpServerExited, McpTimeout

FAKE = str(Path(__file__).resolve().parent.parent / "fakes" / "mcp_server.py")


@pytest.fixture
def make_client():
    clients = []

    def make(mode="normal"):
        client = McpClient([sys.executable, FAKE, mode])
        client.start()
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.close()


def test_initialize_handshake(make_client):
    client = make_client()
    state = client.call("state", {})
    assert state == {"initialized": True, "client": "fusion2solidcraft"}


def test_call_returns_structured_result(make_client):
    client = make_client()
    assert client.call("echo", {"a": 1, "b": [2]}) == {"a": 1, "b": [2]}


def test_error_result_raises_with_payload(make_client):
    client = make_client()
    with pytest.raises(McpError) as caught:
        client.call("fail", {})
    assert "plain failure" in str(caught.value)


def test_timeout_raises(make_client):
    client = make_client("silent")
    with pytest.raises(McpTimeout):
        client.call("echo", {}, timeout_s=0.5)


def test_server_exit_raises(make_client):
    client = make_client("exit-after-first")
    client.call("echo", {})
    with pytest.raises(McpServerExited):
        client.call("echo", {}, timeout_s=5)
