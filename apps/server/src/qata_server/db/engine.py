"""保存先を開き、Alembic の移行で最新の形にする。

図や表は docs/design/procedure-store.md（STORE-CAUSE・STORE-DATA）。
失敗の文には、場所の文字を出さない（理由だけ）。
"""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.util.exc import CommandError
from sqlalchemy import Engine, create_engine, inspect, make_url
from sqlalchemy.exc import DatabaseError as SqlDatabaseError
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.pool import StaticPool

MIGRATIONS = Path(__file__).resolve().parent / "migrations"


class DatabaseError(Exception):
    """保存先を開けない。文は理由だけで、場所は入れない。"""


def _config(connection: object) -> Config:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    config.attributes["connection"] = connection
    return config


def open_database(path: Path | None) -> Engine:
    """path の SQLite を開いて、最新の形にする。None はメモリ（テスト用）。

    フォルダがなければ作る。開けなければ DatabaseError。
    """
    try:
        engine = _create_engine(path)
        tables = inspect(engine).get_table_names()
        if tables and "alembic_version" not in tables:
            raise DatabaseError("SQLite のファイルでない、または壊れている")
        with engine.begin() as connection:
            command.upgrade(_config(connection), "head")
    except CommandError as exc:
        raise DatabaseError(
            "新しい版の形で、この版では扱えない（または移行の記録が壊れている）"
        ) from exc
    except OperationalError as exc:
        # 開けない・書けない（場所がフォルダ、権限がない、など）は、この型で知らせる
        raise DatabaseError("フォルダやファイルを作れない、または書けない") from exc
    except SqlDatabaseError as exc:
        # 「SQLite のファイルでない」と「壊れている」は、SQLite がこの型で知らせる
        raise DatabaseError("SQLite のファイルでない、または壊れている") from exc
    except (OSError, SQLAlchemyError) as exc:
        raise DatabaseError("フォルダやファイルを作れない、または書けない") from exc
    return engine


def _create_engine(path: Path | None) -> Engine:
    # hide_parameters：例外の文に SQL へ渡した値（手順の中身）を入れず、ログに出さない
    if path is None:
        return create_engine(
            "sqlite://",
            hide_parameters=True,
            poolclass=StaticPool,
            connect_args={"check_same_thread": False},
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    # 道具は別のスレッドから呼ぶ（procedures/service.py）ので、スレッドを問わない
    return create_engine(
        make_url("sqlite://").set(database=str(path)),
        hide_parameters=True,
        connect_args={"check_same_thread": False},
    )
