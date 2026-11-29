"""qata-agent を呼ぶところのテストで、共に使うもの。"""

from __future__ import annotations

import httpx
import pytest

from qata_server.agent import AgentClient
from qata_server.errors import ToolFailure

from ..conftest import fake_agent

PLACE = "qata-agent（http://127.0.0.1:8000）"


async def failure(client: AgentClient) -> ToolFailure:
    with pytest.raises(ToolFailure) as info:
        await client.get_screenshot()
    return info.value


def answering(response: httpx.Response) -> AgentClient:
    return AgentClient(transport=fake_agent(lambda request: response))
