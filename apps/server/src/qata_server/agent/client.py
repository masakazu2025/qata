"""qata-agent の POST /call を呼ぶ。機能の名前と引数は中身を見ずにそのまま渡す。"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from qata_server.agent.model import read_result
from qata_server.errors import (
    AgentBadResponseError,
    AgentTimeoutError,
    AgentUnreachableError,
)

# 応答を待つ時間の上限（秒）。待つのをやめるだけで、qata-agent の実行は止めない
TIMEOUT_SECONDS = 60.0
CONNECT_TIMEOUT_SECONDS = 10.0


class AgentClient:
    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = TIMEOUT_SECONDS,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        # base_url は起動のときに確かめ済み（ユーザー名・パスワード・問い合わせなし）。
        # だから文に載せてよい
        self._base_url = base_url
        self._timeout = timeout
        self._transport = transport

    async def call(self, function: str, arguments: dict[str, Any]) -> object:
        """成功なら result の値。失敗は QataError（code を持つ例外）。"""
        body = {"function": function, "arguments": arguments}
        try:
            async with asyncio.timeout(self._timeout):
                response = await self._post(body)
        except TimeoutError:
            raise AgentTimeoutError(
                f"qata-agent の応答を {self._timeout:g} 秒待っても返らなかった。"
                "待つのをやめただけで、qata-agent の実行は止まっていない"
            ) from None
        except (httpx.NetworkError, httpx.ConnectTimeout):
            raise AgentUnreachableError(
                f"qata-agent（{self._base_url}）につながらない。"
                "qata-agent が動いているか、呼ぶ先の設定（--agent-url）を見る"
            ) from None
        except httpx.ProtocolError:
            raise AgentBadResponseError(
                "qata-agent の応答が HTTP として読めない"
            ) from None
        return read_result(response.status_code, response.content)

    async def _post(self, body: dict[str, Any]) -> httpx.Response:
        timeout = httpx.Timeout(None, connect=CONNECT_TIMEOUT_SECONDS)
        async with httpx.AsyncClient(
            base_url=self._base_url, timeout=timeout, transport=self._transport
        ) as client:
            return await client.post("/call", json=body)
