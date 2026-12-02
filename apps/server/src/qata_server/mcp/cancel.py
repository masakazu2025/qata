"""呼ぶ側が切れた・取り消した（notifications/cancelled）ときに、再生を止める。

MCP の口はセッションを持たない形（docs/adr/0001）なので、SDK は切断も取り消しの
通知もツールに伝えない。そこで、run_procedure を呼ぶ POST だけを ASGI で見て、切れた
・取り消しの通知が来たら、その POST の処理を取り消す。取り消しは、再生の中で
CancelledError になり、再生が次の操作に進まずに止まる
（docs/design/playback.md の PLAY-STOP。docs/adr/0016）。
"""

from __future__ import annotations

import json
import logging
from typing import Any, cast

import anyio
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger(__name__)

RUN_PROCEDURE = "run_procedure"
REQUEST_CANCELLED = -32800  # MCP の SDK が、取り消した呼び出しに返す code と同じ


class StopRunOnCancel:
    """run_procedure を呼ぶ POST の切断と取り消しの通知を、再生の取り消しにする。"""

    def __init__(self, app: ASGIApp, path: str) -> None:
        self.app = app
        self.path = path
        # 返りを待っている run_procedure の呼び出し：JSON-RPC の番号 → 取り消す範囲
        self._running: dict[Any, list[anyio.CancelScope]] = {}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or scope["path"] != self.path
        ):
            await self.app(scope, receive, send)
            return
        body = await _read_body(receive)
        if body is None:  # 本文を読む前に切れた
            return
        message = _parse(body)
        again = _replay(body, receive)
        if message is not None and message.get("method") == "notifications/cancelled":
            self._cancel(message)  # 通知そのものは、今までどおり口に渡す
        if message is None or not _is_run(message):
            await self.app(scope, again, send)
            return
        await self._serve_run(scope, body, receive, send, message["id"])

    def _cancel(self, message: dict[str, Any]) -> None:
        params = _object(message.get("params"))
        request_id = params.get("requestId")
        if isinstance(request_id, int | str):
            for cancel_scope in self._running.get(request_id, []):
                cancel_scope.cancel()

    async def _serve_run(
        self, scope: Scope, body: bytes, receive: Receive, send: Send, request_id: Any
    ) -> None:
        cancel_scope = anyio.CancelScope()
        started = False

        async def watching_send(message: Message) -> None:
            nonlocal started
            started = True
            await send(message)

        async def watch_disconnect() -> None:
            while (await receive())["type"] != "http.disconnect":
                pass
            cancel_scope.cancel()

        self._running.setdefault(request_id, []).append(cancel_scope)
        try:
            async with anyio.create_task_group() as tasks:
                tasks.start_soon(watch_disconnect)
                with cancel_scope:
                    await self.app(scope, _replay(body, None), watching_send)
                tasks.cancel_scope.cancel()
        finally:
            self._running[request_id].remove(cancel_scope)
            if not self._running[request_id]:
                del self._running[request_id]
        if cancel_scope.cancelled_caught and not started:
            await _cancelled_response(request_id)(scope, receive, send)


def _cancelled_response(request_id: Any) -> JSONResponse:
    error = {"code": REQUEST_CANCELLED, "message": "Request cancelled"}
    return JSONResponse({"jsonrpc": "2.0", "id": request_id, "error": error})


async def _read_body(receive: Receive) -> bytes | None:
    chunks: list[bytes] = []
    while True:
        message = await receive()
        if message["type"] != "http.request":
            return None
        chunks.append(message.get("body", b""))
        if not message.get("more_body", False):
            return b"".join(chunks)


def _parse(body: bytes) -> dict[str, Any] | None:
    try:
        message = json.loads(body)
    except ValueError:
        return None
    return cast("dict[str, Any]", message) if isinstance(message, dict) else None


def _object(value: object) -> dict[str, Any]:
    """JSON のオブジェクトならそのまま、そうでなければ空のオブジェクト。"""
    return cast("dict[str, Any]", value) if isinstance(value, dict) else {}


def _is_run(message: dict[str, Any]) -> bool:
    return (
        message.get("method") == "tools/call"
        and isinstance(message.get("id"), int | str)
        and _object(message.get("params")).get("name") == RUN_PROCEDURE
    )


def _replay(body: bytes, receive: Receive | None) -> Receive:
    """読んだ本文をもう一度渡す。そのあとは元の receive に任せる（なければ待つ）。"""
    sent = False

    async def replay() -> Message:
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        if receive is None:
            await anyio.sleep_forever()
        return await receive()  # pyright: ignore[reportOptionalCall]  # None なら上で待ち続け、ここへは来ない

    return replay
