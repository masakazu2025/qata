"""ブラウザを通した、ほかのサイトからの呼び出しと DNS リバインディングを断る。

/mcp の外で Host を、/api/ の下で Origin と Sec-Fetch-Site を確かめる。
図や表は docs/design/browser-guard.md（GUARD）。/mcp は MCP の SDK が確かめる。
"""

from __future__ import annotations

import logging

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from . import log
from .errors import HTTP_PROBLEMS, Code
from .problem import problem_response

logger = logging.getLogger(__name__)

API_PREFIX = "/api/"
HOST_NAMES = ("127.0.0.1", "localhost", "[::1]")
ALLOWED_FETCH_SITES = frozenset({"same-origin", "none"})
MAX_LOGGED_PATH = 200

DETAILS = {
    Code.HOST_NOT_ALLOWED: (
        "Host は、127.0.0.1・localhost・[::1] のどれかと、qata-server のポートにする"
    ),
    Code.ORIGIN_NOT_ALLOWED: "qata-server が配った画面からの呼び出しだけを受ける",
}


def check_request(path: str, headers: Headers, port: int | None) -> Code | None:
    """断るなら code。確かめる順は Host → Origin と Sec-Fetch-Site（GUARD-ORDER）。

    path はパーセントデコードした後のもの。port は呼び出しを受けた待ち受けのポート。
    """
    names = [] if port is None else [f"{name}:{port}" for name in HOST_NAMES]
    hosts = headers.getlist("host")
    if len(hosts) != 1 or hosts[0] not in names:
        return Code.HOST_NOT_ALLOWED
    if not path.startswith(API_PREFIX):
        return None
    origins = {f"http://{name}" for name in names}
    if any(one not in origins for one in headers.getlist("origin")):
        return Code.ORIGIN_NOT_ALLOWED
    sites = headers.getlist("sec-fetch-site")
    if any(one not in ALLOWED_FETCH_SITES for one in sites):
        return Code.ORIGIN_NOT_ALLOWED
    return None


class BrowserGuard:
    """check_request() に当たった呼び出しを、パスとメソッドを見る前に断る。"""

    def __init__(self, app: ASGIApp, mcp_path: str) -> None:
        self.app = app
        self.mcp_path = mcp_path

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == self.mcp_path:
            await self.app(scope, receive, send)
            return
        server = scope.get("server")
        code = check_request(
            scope["path"], Headers(scope=scope), server[1] if server else None
        )
        if code is None:
            await self.app(scope, receive, send)
            return
        with log.add_context(code=code):
            # 送られた Host・Origin の値は出さない（GUARD-FORM-03）
            logger.info(
                "ブラウザからの呼び出しの確かめで断った（%s）",
                scope["path"][:MAX_LOGGED_PATH],
            )
        status, title = HTTP_PROBLEMS[code]
        response = problem_response(status, code, title, detail=DETAILS[code])
        await response(scope, receive, send)
