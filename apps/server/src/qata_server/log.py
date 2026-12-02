"""ログの形と文脈（.claude/skills/worker-flow/coding-rules.md の「ログ」）。

図や表は docs/design/logging.md（LOG）。
一件を一行で出し、文のあとに文脈を key=value で並べる。
文脈は口で add_context() に入れ、中身には引数で渡さない。
"""

from __future__ import annotations

import logging
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import IO

APP = "qata-server"
# 並べる順。ここにない名前は add_context() が断る
KEYS = ("operation", "procedure", "step", "run", "code")
FORMAT = f"%(asctime)s %(levelname)s {APP} %(name)s %(message)s%(context)s"

_context: ContextVar[tuple[tuple[str, str], ...]] = ContextVar(
    "qata_log_context", default=()
)


# 手順の中で渡した値に置き換えた操作を実行している間は、その値を出さない
# （docs/design/procedure-values.md の VAL-HIDE）。ログだけでなく、エラーの説明でも使う
HIDDEN = "（渡した値）"
_hides_values: ContextVar[bool] = ContextVar("qata_hides_values", default=False)


@contextmanager
def hide_values(*, hide: bool = True) -> Generator[None]:
    """with の中では、shown() が値の代わりに HIDDEN を返す。"""
    token = _hides_values.set(hide)
    try:
        yield
    finally:
        _hides_values.reset(token)


def shown(value: object) -> object:
    """ログと説明に出す値。隠す間は HIDDEN。"""
    return HIDDEN if _hides_values.get() else value


@contextmanager
def add_context(**values: object) -> Generator[None]:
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


def format_context() -> str:
    """今の文脈を、決めた順の key=value にする。なければ空。"""
    current = dict(_context.get())
    return " ".join(f"{key}={current[key]}" for key in KEYS if key in current)


class OneLineFormatter(logging.Formatter):
    """文脈を足し、改行（説明の二行目・例外のスタック）を \\n にして一行にする。"""

    def format(self, record: logging.LogRecord) -> str:
        text = format_context()
        record.context = f" {text}" if text else ""
        return super().format(record).replace("\r", "\\r").replace("\n", "\\n")


# 同じ一行の形で出すロガーと、既定で出す段（LOG-FORM-08）。
# uvicorn（起動・待ち受け・アクセス・口の外の例外）と MCP の SDK も同じ形にそろえる。
# MCP の SDK の info は呼び出しごとの決まった文なので、warning から出す
# uvicorn.error と uvicorn.access は、uvicorn が別に口を付けることがあるので、
# 名前ごとに付け直す
LOGGERS = {
    "qata_server": logging.INFO,
    "uvicorn": logging.INFO,
    "uvicorn.error": logging.INFO,
    "uvicorn.access": logging.INFO,
    "mcp": logging.WARNING,
}


def setup(level: int = logging.INFO, stream: IO[str] | None = None) -> logging.Handler:
    """LOGGERS のロガーに、一行の形で出す口を一つずつ付ける。何度呼んでもよい。

    level は qata_server のロガーの段。uvicorn には log_config=None で渡し、
    uvicorn が自分の形で付け直さないようにする（__main__.py）。
    """
    handler = logging.StreamHandler(stream)
    handler.setFormatter(OneLineFormatter(FORMAT))
    for name, default in LOGGERS.items():
        logger = logging.getLogger(name)
        # 前の口（前に呼んだ setup や、uvicorn の既定の形）は外し、同じ行を二度出さない
        logger.handlers.clear()
        logger.addHandler(handler)
        logger.setLevel(level if name == "qata_server" else default)
        # root の口と二重に出さない
        logger.propagate = False
    return handler
