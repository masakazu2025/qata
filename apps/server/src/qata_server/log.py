"""ログの形と文脈（.claude/skills/worker-flow/coding-rules.md の「ログ」）。

図や表は docs/design/logging.md（LOG）。
一件を一行で出し、文のあとに文脈を key=value で並べる。
文脈は口で context() に入れ、中身には引数で渡さない。
"""

from __future__ import annotations

import logging
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import IO

APP = "qata-server"
# 並べる順。ここにない名前は context() が断る
KEYS = ("operation", "procedure", "step", "run", "code")
FORMAT = f"%(asctime)s %(levelname)s {APP} %(name)s %(message)s%(context)s"

_context: ContextVar[tuple[tuple[str, str], ...]] = ContextVar(
    "qata_log_context", default=()
)


@contextmanager
def context(**values: object) -> Generator[None]:
    """with の中のログに、文脈を足す。抜けたら元に戻す。"""
    unknown = set(values) - set(KEYS)
    if unknown:
        raise ValueError(f"ログの文脈にない名前：{', '.join(sorted(unknown))}")
    merged = dict(_context.get()) | {key: str(value) for key, value in values.items()}
    token = _context.set(tuple(merged.items()))
    try:
        yield
    finally:
        _context.reset(token)


def context_text() -> str:
    """今の文脈を、決めた順の key=value にする。なければ空。"""
    current = dict(_context.get())
    return " ".join(f"{key}={current[key]}" for key in KEYS if key in current)


class OneLineFormatter(logging.Formatter):
    """文脈を足し、改行（説明の二行目・例外のスタック）を \\n にして一行にする。"""

    def format(self, record: logging.LogRecord) -> str:
        text = context_text()
        record.context = f" {text}" if text else ""
        return super().format(record).replace("\r", "\\r").replace("\n", "\\n")


def setup(level: int = logging.INFO, stream: IO[str] | None = None) -> logging.Handler:
    """qata_server のロガーに、一行の形で出す口を一つだけ付ける。何度呼んでもよい。"""
    logger = logging.getLogger("qata_server")
    for old in [
        h for h in logger.handlers if isinstance(h.formatter, OneLineFormatter)
    ]:
        logger.removeHandler(old)
    handler = logging.StreamHandler(stream)
    handler.setFormatter(OneLineFormatter(FORMAT))
    logger.addHandler(handler)
    logger.setLevel(level)
    # uvicorn などの口と二重に出さない
    logger.propagate = False
    return handler
