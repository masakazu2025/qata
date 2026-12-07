"""FILETIME（1601 年からの 100 ナノ秒の数）を、契約の時刻の文字列にする。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

_FILETIME_EPOCH = datetime(1601, 1, 1, tzinfo=UTC)
_TICKS_PER_SECOND = 10_000_000


def format_filetime(ticks: int) -> str:
    """FILETIME を UTC の ISO 8601（末尾 Z、秒の小数は 7 桁）にする。丸めない。"""
    seconds, fraction = divmod(ticks, _TICKS_PER_SECOND)
    moment = _FILETIME_EPOCH + timedelta(seconds=seconds)
    return f"{moment:%Y-%m-%dT%H:%M:%S}.{fraction:07d}Z"
