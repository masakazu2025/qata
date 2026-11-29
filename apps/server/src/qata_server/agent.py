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


# 方式として認めるのは、先頭のこの形だけ（RFC 3986 の scheme の文字）
_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://")


def redact_url(url: str) -> str:
    """文に入れる URL から秘密を除く（docs/design/startup.md の「URL の伏せ方」）。

    秘密の中に ?・#・://・/・@ が入っていても漏らさないよう、URL として読まずに、
    文字の位置だけで伏せる。どの入力でも例外を投げない。
    """
    scheme = _SCHEME.match(url)
    head = scheme.group(0) if scheme else ""
    rest = url[len(head) :]
    # ? や # を外す前に、最後の @ までを伏せる（? や # が秘密の中にあってもよいように）
    at = rest.rfind("@")
    if at >= 0:
        rest = "***" + rest[at:]
    for mark in "?#":
        rest = rest.split(mark, 1)[0]
    return head + rest


def normalize_agent_url(url: str) -> str:
    """qata-agent の場所を確かめ、末尾の / を除いて返す。使えなければ ValueError。

    エラーの文の URL は、確かめの順番によらず redact_url で伏せる。
    """
    url = url.strip()
    shown = redact_url(url)
    # 説明の文に出さないよう、ユーザー名やパスワードの付いた URL は受け付けない。
    # 秘密に # や ? が入ると URL として読んだときに区切りを取りちがえるので、
    # 読む前に、@ があるだけで断る（道の @ も断る。startup.md の BOOT-RANGE-07）
    if "@" in url:
        raise ValueError(
            f"qata-agent の場所に、ユーザー名やパスワード（…@）は付けない：{shown}"
        )
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        # 元の例外の文には URL が入りうるので、つながない
        raise ValueError(f"qata-agent の場所を URL として読めない：{shown}") from None
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError(
            f"qata-agent の場所は http:// か https:// で始まる URL にする：{shown}"
        )
    if port is not None and not 1 <= port <= 65535:
        raise ValueError(f"qata-agent の場所のポートは 1〜65535 にする：{shown}")
    if parts.query or parts.fragment:
        raise ValueError(f"qata-agent の場所に ? や # は付けない：{shown}")
    if any(c.isspace() for c in url):
        raise ValueError(f"qata-agent の場所に空白は入れない：{shown}")
    try:
        httpx.URL(url)
    except httpx.InvalidURL:
        raise ValueError(f"qata-agent の場所を URL として読めない：{shown}") from None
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
        return ToolFailure(code, f"qata-agent（{redact_url(self.base_url)}）{what}")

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
