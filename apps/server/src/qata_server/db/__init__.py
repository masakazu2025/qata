"""保存先（SQLite）を開き、表の形を最新にする（docs/design/procedure-store.md）。"""

from .base import Base
from .engine import DatabaseError, open_database

__all__ = ["Base", "DatabaseError", "open_database"]
