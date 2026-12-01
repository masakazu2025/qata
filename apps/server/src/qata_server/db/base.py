"""表の定義の土台。各機能の store.py が、これを継いで表を定義する。"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
