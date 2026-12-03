"""
End-to-end tests for the server entry point.

Unit tests call the tool functions directly, so they cannot catch a server that starts but
exposes no tools. These tests launch the real process and list tools over each transport.
"""
from __future__ import annotations

import socket
import subprocess
import sys
import time
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

EXPECTED_TOOLS = {"estimate_transfer_credits", "find_programs", "check_nondegree_options", "start_application"}
EXPECTED_PROMPTS = {"get_ready_to_apply"}
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_for_port(port: int, timeout: float = 15.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.1)
    raise TimeoutError(f"server did not open port {port} within {timeout}s")


async def test_stdio_entry_point_exposes_all_tools():
    transport = StdioTransport(command=sys.executable, args=["-m", "asu_connect.server"], cwd=str(PROJECT_ROOT))
    async with Client(transport) as client:
        tools = await client.list_tools()
        prompts = await client.list_prompts()
        prompt = await client.get_prompt("get_ready_to_apply")
    assert {t.name for t in tools} == EXPECTED_TOOLS
    assert {p.name for p in prompts} == EXPECTED_PROMPTS
    assert "start_application" in prompt.messages[0].content.text


async def test_http_transport_exposes_all_tools():
    port = _free_port()
    proc = subprocess.Popen(
        [sys.executable, "-m", "asu_connect.server", "--transport", "http", "--port", str(port)],
        cwd=PROJECT_ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        _wait_for_port(port)
        async with Client(f"http://127.0.0.1:{port}/mcp") as client:
            tools = await client.list_tools()
            result = await client.call_tool("find_programs", {"goal": "construction management"})
        assert {t.name for t in tools} == EXPECTED_TOOLS
        assert not result.is_error
    finally:
        proc.terminate()
        proc.wait(timeout=10)
