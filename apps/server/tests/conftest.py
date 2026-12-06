"""テストの共通の部品。qata-agent は httpx のモックの転送で差し替える。"""

from __future__ import annotations

from collections.abc import Callable

import httpx
import pytest

PNG = {"type": "image", "mime_type": "image/png", "data": "iVBORw0KGgo="}

Handler = Callable[[httpx.Request], httpx.Response]


def problem(status: int, code: str, detail: str = "説明") -> httpx.Response:
    return httpx.Response(
        status,
        json={
            "type": "about:blank",
            "title": "t",
            "status": status,
            "code": code,
            "detail": detail,
        },
        headers={"content-type": "application/problem+json"},
    )


def ok(result: object) -> httpx.Response:
    return httpx.Response(200, json={"result": result})


class Recorder:
    """qata-agent の代わり。受けた要求を残し、handler の応答を返す。"""

    def __init__(self, handler: Handler | None = None) -> None:
        self.requests: list[httpx.Request] = []
        self.handler: Handler = handler or (lambda _r: ok(PNG))

    def transport(self) -> httpx.MockTransport:
        def run(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            return self.handler(request)

        return httpx.MockTransport(run)


@pytest.fixture
def anyio_backend() -> str:
    """非同期のテスト（pytest.mark.anyio を付けたもの）は asyncio で回す。"""
    return "asyncio"
