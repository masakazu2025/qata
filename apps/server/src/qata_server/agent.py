"""qata-agent を呼ぶ。口は contracts/qata-agent/openapi.yaml。"""

from __future__ import annotations

import json
import logging
import re
from typing import Any
from urllib.parse import urlsplit

import anyio
import httpx

from .errors import Code, ToolFailure

logger = logging.getLogger(__name__)

DEFAULT_AGENT_URL = "http://127.0.0.1:8000"
# 待つ時間の上限（秒）。理由は docs/adr/0003-agent-timeout.md
DEFAULT_TIMEOUT = 15.0
CONNECT_TIMEOUT = 5.0
# 読む応答の大きさの上限（バイト）。理由は docs/adr/0005-agent-response-limit.md
MAX_PNG_BYTES = 64 * 1024 * 1024
MAX_PROBLEM_BYTES = 64 * 1024

# 文に書く Content-Encoding の値の長さの上限（文字）
MAX_ENCODING_CHARS = 40

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def normalize_agent_url(url: str) -> str:
    """qata-agent の場所を確かめ、末尾の / を除いて返す。使えなければ ValueError。

    エラーの文には、入れた URL を一部も出さない。秘密がどこに入っていても漏らさないため
    （docs/design/startup.md の「場所の誤りの文」）。
    """
    url = url.strip()
    # 秘密の区切りは、URL として読む前に、文字にあるかどうかだけで見る。
    # 秘密に # や ? が入ると、読んだときに区切りを取りちがえるため
    has_at = "@" in url
    has_query = "?" in url or "#" in url
    if has_at and has_query:
        raise ValueError(
            "qata-agent の場所に、ユーザー名やパスワード（…@）や、? や # は付けない"
        )
    if has_at:
        raise ValueError("qata-agent の場所に、ユーザー名やパスワード（…@）は付けない")
    if has_query:
        raise ValueError("qata-agent の場所に ? や # は付けない")
    unreadable = (
        "qata-agent の場所を URL として読めない（ポートは数字、IPv6 は [ ] で囲む）"
    )
    port_out_of_range = "qata-agent の場所のポートは 1〜65535 にする"
    try:
        parts = urlsplit(url)
    except ValueError:
        # 元の例外の文には URL が入りうるので、つながない
        raise ValueError(unreadable) from None
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        raise ValueError(
            "qata-agent の場所は、http:// か https:// で始まり、"
            "名前（ホスト）のある URL にする"
        )
    try:
        port = parts.port
    except ValueError:
        # urlsplit は 65535 を超える数字も読めないとするので、数字なら範囲の外と書く
        if re.search(r":[0-9]+$", parts.netloc):
            raise ValueError(port_out_of_range) from None
        raise ValueError(unreadable) from None
    if port is not None and not 1 <= port <= 65535:
        raise ValueError(port_out_of_range)
    if any(c.isspace() for c in url):
        raise ValueError("qata-agent の場所に空白は入れない")
    try:
        httpx.URL(url)
    except httpx.InvalidURL:
        raise ValueError(unreadable) from None
    return url.rstrip("/")


class _TooLarge(Exception):
    pass


async def _read_limited(response: httpx.Response, limit: int) -> bytes:
    """応答の本文を、上限を超えない分だけ読む。超えたら _TooLarge。"""
    length = response.headers.get("content-length", "")
    if length.isdigit() and int(length) > limit:
        raise _TooLarge
    body = bytearray()
    async for chunk in response.aiter_bytes():
        body += chunk
        if len(body) > limit:
            raise _TooLarge
    return bytes(body)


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
                            body = await _read_limited(response, self.max_png_bytes)
                        else:
                            try:
                                body = await _read_limited(response, MAX_PROBLEM_BYTES)
                            except _TooLarge:
                                # 大きすぎるエラーの本文は読まず、ステータスだけで返す
                                body = b""
        except _TooLarge as exc:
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
        problem = _problem(body)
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


def _problem(body: bytes) -> dict[str, Any]:
    """エラーの応答を Problem として読む。読めなければ空にする。"""
    try:
        data = json.loads(body)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}
