"""qata-agent を呼ぶ。口は contracts/qata-agent/openapi.yaml。"""

from __future__ import annotations

import logging

import anyio
import httpx

from ..errors import Code, ToolFailure
from .response import (
    MAX_ENCODING_CHARS,
    MAX_PNG_BYTES,
    MAX_PROBLEM_BYTES,
    PNG_SIGNATURE,
    TooLarge,
    read_limited,
    read_problem,
)
from .url import DEFAULT_AGENT_URL, normalize_agent_url

logger = logging.getLogger(__name__)

# 待つ時間の上限（秒）。理由は docs/adr/0003-agent-timeout.md
DEFAULT_TIMEOUT = 15.0
CONNECT_TIMEOUT = 5.0


class AgentClient:
    """qata-agent の HTTP の口を呼ぶ。失敗は ToolFailure にして投げる。"""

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

    def _fail(self, code: Code, what: str) -> ToolFailure:
        return ToolFailure(code, f"qata-agent（{self.base_url}）{what}")

    async def get_screenshot(self) -> bytes:
        url = f"{self.base_url}/screenshot"
        try:
            # httpx の timeout は一回の読み書きごとなので、全体の上限を別に置く
            with anyio.fail_after(self.timeout):
                async with httpx.AsyncClient(
                    transport=self._transport,
                    timeout=httpx.Timeout(
                        self.timeout, connect=min(CONNECT_TIMEOUT, self.timeout)
                    ),
                    follow_redirects=False,
                ) as client:
                    async with client.stream(
                        "GET",
                        url,
                        # 圧縮を受けない（docs/adr/0007）
                        headers={"Accept": "image/png", "Accept-Encoding": "identity"},
                    ) as response:
                        status = response.status_code
                        headers = response.headers
                        encoding = headers.get("content-encoding", "").strip()
                        if encoding.lower() not in ("", "identity"):
                            # 圧縮した本文は読まず、展開もしない
                            body = b""
                        elif 200 < status < 300:
                            # 200 のほかの 2xx は、本文を見ない
                            body = b""
                        elif status == 200:
                            body = await read_limited(response, self.max_png_bytes)
                        else:
                            try:
                                body = await read_limited(response, MAX_PROBLEM_BYTES)
                            except TooLarge:
                                # 大きすぎるエラーの本文は読まず、ステータスだけで返す
                                body = b""
        except TooLarge as exc:
            logger.warning("qata-agent の応答が大きすぎる")
            raise self._fail(
                Code.AGENT_ERROR,
                "の応答が大きすぎる"
                f"（HTTP 200、上限 {self.max_png_bytes // (1024 * 1024)} MB）",
            ) from exc
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            logger.warning("qata-agent につながらない：%r", exc)
            raise self._fail(Code.AGENT_UNREACHABLE, "につながらない") from exc
        except (TimeoutError, httpx.TimeoutException) as exc:
            logger.warning("qata-agent が応答しない：%r", exc)
            raise self._fail(
                Code.AGENT_TIMEOUT, f"が {self.timeout:g} 秒のうちに応答しない"
            ) from exc
        except httpx.NetworkError as exc:
            logger.warning("qata-agent とのつながりが切れた：%r", exc)
            raise self._fail(
                Code.AGENT_UNREACHABLE, "とのつながりが途中で切れた"
            ) from exc
        except httpx.InvalidURL as exc:
            # 起動のときに確かめているので、ふつうは起きない
            logger.warning("qata-agent の場所を URL として使えない：%r", exc)
            raise self._fail(
                Code.AGENT_ERROR, f"の場所を URL として使えない（{type(exc).__name__}）"
            ) from exc
        except httpx.HTTPError as exc:
            logger.warning("qata-agent の応答を読めない：%r", exc)
            raise self._fail(
                Code.AGENT_ERROR, f"の応答を読めない（{type(exc).__name__}）"
            ) from exc

        if encoding.lower() not in ("", "identity"):
            # 相手の値なので、長さを決めて書く
            shown_encoding = encoding[:MAX_ENCODING_CHARS]
            if len(encoding) > MAX_ENCODING_CHARS:
                shown_encoding += "…"
            logger.warning("qata-agent の応答が圧縮されている：%s", shown_encoding)
            raise self._fail(
                Code.AGENT_ERROR,
                f"の応答が圧縮されている（Content-Encoding {shown_encoding}）",
            )
        if status == 200:
            return self._png(headers, body)
        if 200 < status < 300:
            logger.warning("qata-agent が思っていない応答を返した：HTTP %s", status)
            raise self._fail(
                Code.AGENT_ERROR, f"が思っていない応答を返した（HTTP {status}）"
            )
        raise self._failure(status, body)

    def _png(self, headers: httpx.Headers, body: bytes) -> bytes:
        media_type = headers.get("content-type", "").split(";")[0].strip()
        # 型の名前は、大文字・小文字を区別しない
        if media_type.lower() != "image/png" or not body.startswith(PNG_SIGNATURE):
            logger.warning("qata-agent の応答が PNG でない：%s", media_type)
            raise self._fail(
                Code.AGENT_ERROR,
                f"の応答が PNG でない（HTTP 200、content-type {media_type or 'なし'}）",
            )
        return body

    def _failure(self, status: int, body: bytes) -> ToolFailure:
        problem = read_problem(body)
        code = problem.get("code")
        detail = problem.get("detail") or problem.get("title")
        if code == Code.SCREENSHOT_FAILED:
            return ToolFailure(
                Code.SCREENSHOT_FAILED,
                str(detail) if detail else "qata-agent が画面を撮れなかった",
            )
        logger.warning("qata-agent がエラーを返した：HTTP %s、code %r", status, code)
        where = f"HTTP {status}"
        if isinstance(code, str):
            where += f"、code {code}"
        failure = self._fail(Code.AGENT_ERROR, f"がエラーを返した（{where}）")
        if detail:
            failure.message += f"\n{detail}"
        return failure
