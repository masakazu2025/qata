"""qata-agent を呼ぶ。口は contracts/qata-agent/openapi.yaml。

図や表は docs/design/agent-client.md（AGT-SEQ・AGT-CAUSE・AGT-RANGE）。
"""

from __future__ import annotations

import logging

import anyio
import httpx

from ..errors import Code, QataError
from .response import (
    MAX_PNG_BYTES,
    Reply,
    TooLargeError,
    extract_screenshot,
    read_reply,
)
from .url import DEFAULT_AGENT_URL, normalize_agent_url

logger = logging.getLogger(__name__)

# 待つ時間の上限（秒）。理由は docs/adr/0003-agent-timeout.md
DEFAULT_TIMEOUT = 15.0
CONNECT_TIMEOUT = 5.0


class AgentClient:
    """qata-agent の HTTP の口を呼ぶ。失敗は QataError にして投げる。"""

    def __init__(
        self,
        base_url: str = DEFAULT_AGENT_URL,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        max_png_bytes: int = MAX_PNG_BYTES,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = normalize_agent_url(base_url)
        self.timeout = timeout
        self.max_png_bytes = max_png_bytes
        self._transport = transport

    @property
    def place(self) -> str:
        """説明の文の頭に置く、qata-agent の場所。"""
        return f"qata-agent（{self.base_url}）"

    def _fail(self, code: Code, what: str) -> QataError:
        return QataError(code, f"{self.place}{what}")

    async def get_screenshot(self) -> bytes:
        try:
            # httpx の timeout は一回の読み書きごとなので、全体の上限を別に置く
            with anyio.fail_after(self.timeout):
                reply = await self._get(f"{self.base_url}/screenshot")
        except TooLargeError as exc:
            logger.debug("qata-agent の応答が大きすぎる")
            raise self._fail(
                Code.AGENT_ERROR,
                "の応答が大きすぎる"
                f"（HTTP 200、上限 {self.max_png_bytes // (1024 * 1024)} MB）",
            ) from exc
        except (httpx.HTTPError, httpx.InvalidURL, TimeoutError) as exc:
            raise self._transport_failure(exc) from exc
        return extract_screenshot(reply, self.place)

    async def _get(self, url: str) -> Reply:
        async with (
            httpx.AsyncClient(
                transport=self._transport,
                timeout=httpx.Timeout(
                    self.timeout, connect=min(CONNECT_TIMEOUT, self.timeout)
                ),
                follow_redirects=False,
            ) as client,
            client.stream(
                "GET",
                url,
                # 圧縮を受けない（docs/adr/0007）
                headers={"Accept": "image/png", "Accept-Encoding": "identity"},
            ) as response,
        ):
            return await read_reply(response, self.max_png_bytes)

    def _transport_failure(self, exc: Exception) -> QataError:
        """つなぐ・読むときの例外を QataError にする（AGT-CAUSE）。順に見る。"""
        if isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
            logger.debug("qata-agent につながらない：%r", exc)
            return self._fail(Code.AGENT_UNREACHABLE, "につながらない")
        if isinstance(exc, (TimeoutError, httpx.TimeoutException)):
            logger.debug("qata-agent が応答しない：%r", exc)
            return self._fail(
                Code.AGENT_TIMEOUT, f"が {self.timeout:g} 秒のうちに応答しない"
            )
        if isinstance(exc, httpx.NetworkError):
            logger.debug("qata-agent とのつながりが切れた：%r", exc)
            return self._fail(Code.AGENT_UNREACHABLE, "とのつながりが途中で切れた")
        kind = type(exc).__name__
        if isinstance(exc, httpx.InvalidURL):
            # 起動のときに確かめているので、ふつうは起きない
            logger.debug("qata-agent の場所を URL として使えない：%r", exc)
            return self._fail(
                Code.AGENT_ERROR, f"の場所を URL として使えない（{kind}）"
            )
        logger.debug("qata-agent の応答を読めない：%r", exc)
        return self._fail(Code.AGENT_ERROR, f"の応答を読めない（{kind}）")
