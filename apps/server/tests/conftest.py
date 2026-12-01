from __future__ import annotations

import io
import json
import logging
import socket
import struct
import threading
import time
import zlib
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
import uvicorn
from fastapi import FastAPI
from jsonschema import Draft202012Validator
from jsonschema.protocols import Validator

from qata_server import log
from qata_server.agent import AgentClient
from qata_server.app import create_app

# 契約は写さず、リポジトリのルートの contracts/ を直接読む
# tests/ -> apps/server/ -> apps/ -> ルート
CONTRACTS = Path(__file__).resolve().parents[3] / "contracts"


def png_bytes() -> bytes:
    """1×1 の赤い PNG。"""

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    pixels = zlib.compress(b"\x00\xff\x00\x00")
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", pixels)
        + chunk(b"IEND", b"")
    )


def problem(code: str, status: int, detail: str | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": code.replace("_", " ").capitalize(),
        "status": status,
        "code": code,
    }
    if detail is not None:
        body["detail"] = detail
    return body


def problem_response(
    code: str, status: int, detail: str | None = None
) -> httpx.Response:
    return httpx.Response(
        status,
        content=json.dumps(problem(code, status, detail)).encode(),
        headers={"content-type": "application/problem+json"},
    )


def png_response() -> httpx.Response:
    return httpx.Response(
        200, content=png_bytes(), headers={"content-type": "image/png"}
    )


Handler = Callable[[httpx.Request], httpx.Response]


def fake_agent(handler: Handler) -> httpx.MockTransport:
    """qata-agent の偽物。本物は立てずに、httpx の口で置き換える。"""
    return httpx.MockTransport(handler)


@pytest.fixture(autouse=True)
def isolated_db_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """main() が、利用者のホームの保存先を開かないようにする。"""
    monkeypatch.setenv("QATA_DB_FILE", str(tmp_path / "default-test.db"))


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def keep_logger() -> Iterator[None]:
    """main() が log.setup() を呼んでも、ほかのテストに残さない。"""
    loggers = [logging.getLogger(name) for name in log.LOGGERS]
    saved = [(lg.handlers[:], lg.level, lg.propagate) for lg in loggers]
    yield
    for logger, (handlers, level, propagate) in zip(loggers, saved, strict=True):
        logger.handlers[:] = handlers
        logger.setLevel(level)
        logger.propagate = propagate


@pytest.fixture
def log_lines() -> Callable[[], list[str]]:
    """qata_server のログを、debug から log.py の形で集め、行の一覧で返す。"""
    stream = io.StringIO()
    log.setup(logging.DEBUG, stream)
    return lambda: stream.getvalue().splitlines()


@pytest.fixture(scope="session")
def problem_validator() -> Validator:
    schema: dict[str, Any] = json.loads(
        (CONTRACTS / "schemas" / "problem.schema.json").read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(
        schema, format_checker=Draft202012Validator.FORMAT_CHECKER
    )


# ---- 本物の uvicorn で立てた qata-server（test_app.py・test_loopback.py） ----

ACCEPT = {"Accept": "application/json, text/event-stream"}
LIST = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def serve(app: FastAPI) -> Iterator[str]:
    port = free_port()
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        if time.monotonic() > deadline or not thread.is_alive():
            raise RuntimeError("qata-server が起動しない")
        time.sleep(0.02)
    try:
        yield f"http://127.0.0.1:{port}/mcp"
    finally:
        server.should_exit = True
        thread.join(timeout=10)


def key_press_response(key: str) -> httpx.Response:
    return httpx.Response(200, json={"key": key})


def tap_response(x: int, y: int) -> httpx.Response:
    return httpx.Response(200, json={"x": x, "y": y})


# 偽の qata-agent が、画面の外として断る位置（画面の幅と高さのつもり）
FAKE_SCREEN = (1920, 1080)


def agent_handler(request: httpx.Request) -> httpx.Response:
    # 偽の qata-agent。場所に locked を付けたら、ロック中のエラーを返す
    locked = "locked" in str(request.url)
    if request.url.path.endswith("/tap"):
        return fake_tap(json.loads(request.content), locked=locked)
    if request.url.path.endswith("/key-press"):
        if locked:
            return problem_response("input_failed", 503, "画面がロックされている")
        return key_press_response(json.loads(request.content)["key"])
    if locked:
        return problem_response("screenshot_failed", 503, "画面がロックされている")
    return png_response()


def fake_tap(position: dict[str, int], *, locked: bool) -> httpx.Response:
    """契約の POST /tap のとおりに答える偽物。本物の画面には何もしない。"""
    if locked:
        return problem_response("input_failed", 503, "画面がロックされている")
    width, height = FAKE_SCREEN
    if position["x"] >= width or position["y"] >= height:
        detail = f"受け付ける範囲は 0 ≤ x < {width}、0 ≤ y < {height}"
        return problem_response("position_out_of_screen", 400, detail)
    return tap_response(position["x"], position["y"])


@pytest.fixture
def mcp_url() -> Iterator[str]:
    yield from serve(
        create_app(
            AgentClient("http://127.0.0.1:8000", transport=fake_agent(agent_handler))
        )
    )
