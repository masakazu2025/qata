"""qata-agent を呼ぶ。口は contracts/qata-agent/openapi.yaml。"""

from __future__ import annotations

import json
import logging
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

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def normalize_agent_url(url: str) -> str:
    """qata-agent の場所を確かめ、末尾の / を除いて返す。"""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError(
            f"qata-agent の場所は http:// か https:// で始まる URL にする：{url}"
        )
    if parts.query or parts.fragment:
        raise ValueError(f"qata-agent の場所に ? や # は付けない：{url}")
    return url.rstrip("/")


class AgentClient:
    """qata-agent の HTTP の口を呼ぶ。失敗は ToolFailure にして投げる。"""

    def __init__(
        self,
        base_url: str = DEFAULT_AGENT_URL,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = normalize_agent_url(base_url)
        self.timeout = timeout
        self._transport = transport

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
                    response = await client.get(url, headers={"Accept": "image/png"})
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            logger.warning("qata-agent につながらない：%r", exc)
            raise ToolFailure(
                Code.AGENT_UNREACHABLE,
                f"qata-agent（{self.base_url}）につながらない",
            ) from exc
        except (TimeoutError, httpx.TimeoutException) as exc:
            logger.warning("qata-agent が応答しない：%r", exc)
            raise ToolFailure(
                Code.AGENT_TIMEOUT,
                f"qata-agent（{self.base_url}）が"
                f" {self.timeout:g} 秒のうちに応答しない",
            ) from exc
        except httpx.NetworkError as exc:
            logger.warning("qata-agent とのつながりが切れた：%r", exc)
            raise ToolFailure(
                Code.AGENT_UNREACHABLE,
                f"qata-agent（{self.base_url}）とのつながりが途中で切れた",
            ) from exc
        except httpx.HTTPError as exc:
            logger.warning("qata-agent の応答を読めない：%r", exc)
            raise ToolFailure(
                Code.AGENT_ERROR,
                f"qata-agent（{self.base_url}）の応答を読めない",
            ) from exc

        if response.status_code == 200:
            return self._png(response)
        raise self._failure(response)

    def _png(self, response: httpx.Response) -> bytes:
        media_type = response.headers.get("content-type", "").split(";")[0].strip()
        body = response.content
        if media_type != "image/png" or not body.startswith(PNG_SIGNATURE):
            logger.warning("qata-agent の応答が PNG でない：%s", media_type)
            raise ToolFailure(
                Code.AGENT_ERROR,
                f"qata-agent（{self.base_url}）の応答が PNG でない",
            )
        return body

    def _failure(self, response: httpx.Response) -> ToolFailure:
        problem = _problem(response)
        code = problem.get("code")
        detail = problem.get("detail") or problem.get("title")
        if code == Code.SCREENSHOT_FAILED:
            return ToolFailure(
                Code.SCREENSHOT_FAILED,
                str(detail) if detail else "qata-agent が画面を撮れなかった",
            )
        logger.warning(
            "qata-agent がエラーを返した：HTTP %s、code %r", response.status_code, code
        )
        where = f"HTTP {response.status_code}"
        if isinstance(code, str):
            where += f"、code {code}"
        message = f"qata-agent（{self.base_url}）がエラーを返した（{where}）"
        if detail:
            message += f"\n{detail}"
        return ToolFailure(Code.AGENT_ERROR, message)


def _problem(response: httpx.Response) -> dict[str, Any]:
    """エラーの応答を Problem として読む。読めなければ空にする。"""
    try:
        data = json.loads(response.content)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}
