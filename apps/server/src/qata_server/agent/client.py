"""qata-agent を呼ぶ。口は contracts/qata-agent/openapi.yaml。

図や表は docs/design/agent-client.md（AGT-SEQ・AGT-CAUSE・AGT-RANGE）。
GET /screenshot・POST /key-press・POST /tap で、つなぐ・読むときの扱いは同じ。
"""

from __future__ import annotations

import logging
from typing import Any

import anyio
import httpx

from .. import log
from ..errors import Code, QataError
from .key_press import MAX_KEY_PRESS_BYTES, check_key_press
from .response import (
    MAX_PNG_BYTES,
    Reply,
    TooLargeError,
    extract_screenshot,
    read_reply,
)
from .tap import MAX_TAP_BYTES, check_tap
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
        reply = await self._call(
            "GET", "/screenshot", accept="image/png", max_ok_bytes=self.max_png_bytes
        )
        return extract_screenshot(reply, self.place)

    async def press_key(self, key: str) -> None:
        """キーを一つ押させる。key は一覧の中の名前（ツールが確かめたもの）。"""
        logger.debug("qata-agent にキーを押させる：%s", log.shown(key))
        reply = await self._call(
            "POST",
            "/key-press",
            accept="application/json",
            max_ok_bytes=MAX_KEY_PRESS_BYTES,
            body={"key": key},
        )
        check_key_press(reply, key, self.place)

    async def tap(self, x: int, y: int) -> None:
        """画面の位置を一つタップさせる。x・y はツールが確かめた 0 以上の整数。"""
        logger.debug("qata-agent にタップさせる：(%s, %s)", log.shown(x), log.shown(y))
        reply = await self._call(
            "POST",
            "/tap",
            accept="application/json",
            max_ok_bytes=MAX_TAP_BYTES,
            body={"x": x, "y": y},
        )
        check_tap(reply, x, y, self.place)

    async def _call(
        self,
        method: str,
        path: str,
        *,
        accept: str,
        max_ok_bytes: int,
        body: dict[str, Any] | None = None,
    ) -> Reply:
        try:
            # httpx の timeout は一回の読み書きごとなので、全体の上限を別に置く
            with anyio.fail_after(self.timeout):
                return await self._send(method, path, accept, max_ok_bytes, body)
        except TooLargeError as exc:
            logger.debug("qata-agent の応答が大きすぎる")
            raise self._fail(
                Code.AGENT_ERROR,
                f"の応答が大きすぎる（HTTP 200、上限 {size_text(max_ok_bytes)}）",
            ) from exc
        except (httpx.HTTPError, httpx.InvalidURL, TimeoutError) as exc:
            raise self._transport_failure(exc) from exc

    async def _send(
        self,
        method: str,
        path: str,
        accept: str,
        max_ok_bytes: int,
        body: dict[str, Any] | None,
    ) -> Reply:
        async with (
            httpx.AsyncClient(
                transport=self._transport,
                timeout=httpx.Timeout(
                    self.timeout, connect=min(CONNECT_TIMEOUT, self.timeout)
                ),
                follow_redirects=False,
            ) as client,
            client.stream(
                method,
                f"{self.base_url}{path}",
                json=body,
                # 圧縮を受けない（docs/adr/0007）
                headers={"Accept": accept, "Accept-Encoding": "identity"},
            ) as response,
        ):
            return await read_reply(response, max_ok_bytes)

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


def size_text(size: int) -> str:
    """上限の大きさを、MB か KB の文字にする（64 MB・64 KB）。"""
    mib = 1024 * 1024
    return f"{size // mib} MB" if size >= mib else f"{size // 1024} KB"
