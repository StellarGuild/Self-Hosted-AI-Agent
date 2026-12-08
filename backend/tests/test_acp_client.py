"""Timeouts in the in-process ACP harness explain which operation is stuck."""

import asyncio
import contextlib

import pytest

from tests.acp_client import Acp


async def test_request_timeout_reports_nested_await_and_events():
    class SilentSocket:
        async def send_text(self, text):
            pass

        async def receive_text(self):
            await asyncio.Event().wait()

    async def stalled_mcp_handshake():
        await asyncio.Event().wait()

    async def run():
        await stalled_mcp_handshake()

    acp = Acp(SilentSocket())
    acp.notifications.append({"method": "_acf/notice", "params": {"text": "connecting"}})
    task = asyncio.create_task(run(), name="stalled agent")
    try:
        with pytest.raises(TimeoutError) as error:
            await acp.request("session/prompt", timeout=0.01)
        message = str(error.value)
        assert "ACP session/prompt timed out" in message
        assert "connecting" in message
        assert "stalled agent" in message
        assert "stalled_mcp_handshake" in message
        assert not acp.pending
    finally:
        acp.close()
        task.cancel()
        for pending in (acp._reader, task):
            with contextlib.suppress(asyncio.CancelledError):
                await pending
