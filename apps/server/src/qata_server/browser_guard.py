"""ブラウザを通した、ほかのサイトからの呼び出しを断る（ASGI のミドルウェア）。

Origin のヘッダーがあり、ループバック（127.0.0.1・localhost・[::1]）でなければ
403 で断る。
Origin のない要求は断らない。
"""

from __future__ import annotations

import re

from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

_LOOPBACK_ORIGIN = re.compile(
    r"^https?://(127\.0\.0\.1|localhost|\[::1\])(:[0-9]{1,5})?$", re.IGNORECASE
)


def is_loopback_origin(origin: str) -> bool:
    return _LOOPBACK_ORIGIN.match(origin) is not None


class BrowserGuard:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            origins = [
                value.decode("latin-1")
                for name, value in scope["headers"]
                if name == b"origin"
            ]
            if not all(is_loopback_origin(origin) for origin in origins):
                response = PlainTextResponse("origin_not_allowed", status_code=403)
                await response(scope, receive, send)
                return
        await self._app(scope, receive, send)
