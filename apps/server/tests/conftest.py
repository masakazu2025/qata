from __future__ import annotations

import json
import struct
import zlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from jsonschema import Draft202012Validator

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


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="session")
def problem_validator() -> Draft202012Validator:
    schema: dict[str, Any] = json.loads(
        (CONTRACTS / "schemas" / "problem.schema.json").read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(
        schema, format_checker=Draft202012Validator.FORMAT_CHECKER
    )
