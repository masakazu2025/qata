"""ログの形と、口で入れる文脈。docs/design/logging.md（LOG-FORM・LOG-CTX・LOG-OUT）。

一件を一行で出す：時刻・レベル・アプリ・ロガーの名前・文のあとに、
文脈を key=value で並べる。
文脈は口で context() に入れ、中身の関数には引数で渡さない。
"""

from __future__ import annotations

import logging
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from typing import Any, override

APP = "qata-agent"

# 並べる順もこのとおり（LOG-FORM-03）。増やすときは coding-rules.md の「ログ」を先に直す
KEYS = ("operation", "procedure", "step", "run", "code")

# 値は (key, value) の並び。書き換えられない形にして、別の文脈と取り違えないようにする
_context: ContextVar[tuple[tuple[str, str], ...]] = ContextVar(
    "qata_agent_log_context", default=()
)


def current() -> dict[str, str]:
    """いまの文脈。KEYS の順に並べ、入っていない key は含めない。"""
    values = dict(_context.get())
    return {key: values[key] for key in KEYS if key in values}


@contextmanager
def context(**values: str | int | None) -> Generator[None]:
    """文脈を足す。抜けたら、足す前に戻す（LOG-CTX-04）。None の値は足さない。"""
    unknown = sorted(set(values) - set(KEYS))
    if unknown:  # LOG-CTX-05
        raise ValueError(f"ログの文脈に使えない key: {', '.join(unknown)}")
    merged = dict(_context.get())
    merged.update(
        {key: str(value) for key, value in values.items() if value is not None}
    )
    token = _context.set(tuple(merged.items()))
    try:
        yield
    finally:
        _context.reset(token)


class Formatter(logging.Formatter):
    """LOG-FORM の形にする。"""

    @override
    def format(self, record: logging.LogRecord) -> str:
        created = datetime.fromtimestamp(record.created).astimezone()
        # 終わりの改行は落とし（uvicorn の例外の文など）、中の改行は \n の二文字にする
        message = record.getMessage().rstrip("\r\n")
        message = message.replace("\r", "").replace("\n", "\\n")
        parts = [
            created.isoformat(timespec="milliseconds"),
            record.levelname,
            APP,
            record.name,
            message,
            *(f"{key}={value}" for key, value in current().items()),
        ]
        line = " ".join(parts)
        if record.exc_info:  # LOG-FORM-04：スタックは一行目のあと
            line += "\n" + self.formatException(record.exc_info)
        return line


def config() -> dict[str, Any]:
    """uvicorn に渡すログの設定（LOG-OUT-01）。

    uvicorn の既定と同じ受け手の分け方で、形だけ変える。
    """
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
        # qata_agent.* は root に伝えて出す（テストの caplog も root で受ける）。
        # root の段は変えず、ほかのライブラリ（httpx など）の info は出さない
        "root": {"handlers": ["stderr"]},
        "loggers": {
            "qata_agent": {"level": "INFO"},
            "uvicorn": {"handlers": ["stderr"], "level": "INFO", "propagate": False},
            "uvicorn.error": {"level": "INFO"},
            "uvicorn.access": {
                "handlers": ["stderr"],
                "level": "INFO",
                "propagate": False,
            },
        },
    }
