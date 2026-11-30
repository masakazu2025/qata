from __future__ import annotations

import io
import json
import logging
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import httpx
import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from PIL import Image

from qata_agent import log

# 契約は写さず、リポジトリのルートの contracts/ を直接読む（docs/adr/0004）
# tests/ -> apps/agent/ -> apps/ -> ルート
CONTRACTS = Path(__file__).resolve().parents[3] / "contracts"

LOCAL = ("127.0.0.1", 50000)


def make_client(app: FastAPI, client: tuple[str, int] = LOCAL) -> httpx.Client:
    """アプリを呼ぶ口。TestClient は httpx.Client の子で、同じ呼び方をする。

    starlette は型を httpx2 から読むので、
    入れていない httpx2 の代わりに httpx の型で見る。
    """
    return cast(
        httpx.Client, TestClient(app, client=client, raise_server_exceptions=False)
    )


def no_logging_config(self: uvicorn.Config) -> None:
    """uvicorn にログの設定を入れさせない（テストのほかのログの受け手を変えない）。

    uvicorn.Config.configure_logging と差し替える。
    """


def png_bytes(width: int = 4, height: int = 3) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), "red").save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture(scope="session")
def problem_validator() -> Draft202012Validator:
    schema: dict[str, Any] = json.loads(
        (CONTRACTS / "schemas" / "problem.schema.json").read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(
        schema, format_checker=Draft202012Validator.FORMAT_CHECKER
    )


HEAD = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}[+-]\d{2}:\d{2} "
    r"(?P<level>[A-Z]+) qata-agent (?P<name>\S+) (?P<rest>.*)$"
)


class Lines(logging.Handler):
    """qata_agent のログを、log.Formatter の形にして集める。"""

    def __init__(self) -> None:
        super().__init__()
        self.setFormatter(log.Formatter())
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(self.format(record))


@pytest.fixture
def lines() -> Iterator[Lines]:
    handler = Lines()
    logger = logging.getLogger("qata_agent")
    old_level = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    yield handler
    logger.removeHandler(handler)
    logger.setLevel(old_level)
