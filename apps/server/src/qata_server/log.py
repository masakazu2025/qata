"""ログの形と文脈。一件を一行で出し、文の後ろに文脈を key=value で並べる。

文脈はインターフェースで context() に入れ、中身の関数には引数で渡さない。
"""

from __future__ import annotations

import logging
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from typing import Any, override

APP = "qata-server"

# 並べる順もこのとおり
KEYS = ("operation", "procedure", "step", "run", "code")

_context: ContextVar[tuple[tuple[str, str], ...]] = ContextVar(
    "qata_server_log_context", default=()
)


def current() -> dict[str, str]:
    values = dict(_context.get())
    return {key: values[key] for key in KEYS if key in values}


@contextmanager
def context(**values: str | int | None) -> Generator[None]:
    """文脈を足す。抜けたら足す前に戻す。None の値は足さない。"""
    unknown = sorted(set(values) - set(KEYS))
    if unknown:
        raise ValueError(f"ログの文脈に使えない key: {', '.join(unknown)}")
    merged = dict(_context.get())
    merged.update({k: str(v) for k, v in values.items() if v is not None})
    token = _context.set(tuple(merged.items()))
    try:
        yield
    finally:
        _context.reset(token)


class Formatter(logging.Formatter):
    """一件を一行にする。例外のスタックは、その一行のあとに続ける。"""

    @override
    def format(self, record: logging.LogRecord) -> str:
        created = datetime.fromtimestamp(record.created).astimezone()
        message = (
            record.getMessage().rstrip("\r\n").replace("\r", "").replace("\n", "\\n")
        )
        parts = [
            created.isoformat(timespec="milliseconds"),
            record.levelname,
            APP,
            record.name,
            message,
            *(f"{key}={value}" for key, value in current().items()),
        ]
        line = " ".join(parts)
        if record.exc_info:
            line += "\n" + self.formatException(record.exc_info)
        return line


def config() -> dict[str, Any]:
    """uvicorn・mcp とアプリのロガーを同じ形にそろえる設定。"""
    stderr = {
        "class": "logging.StreamHandler",
        "formatter": "qata",
        "stream": "ext://sys.stderr",
    }
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {"qata": {"()": Formatter}},
        "handlers": {"stderr": stderr},
        "root": {"handlers": ["stderr"]},
        "loggers": {
            "qata_server": {"level": "INFO"},
            "mcp": {"level": "INFO"},
            "uvicorn": {"handlers": ["stderr"], "level": "INFO", "propagate": False},
            "uvicorn.error": {"level": "INFO"},
        },
    }
