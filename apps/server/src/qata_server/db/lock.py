"""保存先ごとの鍵。

メモリの SQLite は接続が一つなので、機能をまたいで、スレッドから同時に使わせない。
"""

from __future__ import annotations

import threading
from weakref import WeakKeyDictionary

from sqlalchemy import Engine

_locks: WeakKeyDictionary[Engine, threading.Lock] = WeakKeyDictionary()


def engine_lock(engine: Engine) -> threading.Lock:
    """engine の鍵。同じ engine には、いつも同じものを返す。"""
    return _locks.setdefault(engine, threading.Lock())
