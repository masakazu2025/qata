"""保存先の開き方と移行。図や表は docs/design/procedure-store.md。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine

from qata_server.db import Base, DatabaseError, open_database
from qata_server.db.engine import MIGRATIONS
from qata_server.procedures.store import ProcedureRow, SqlProcedureStore
from qata_server.translation.store import (
    ElementRow,
    SqlPositionTableStore,
    VersionRow,
)


def test_migrations_match_models():
    """STORE-DATA-01：空から最新まで上げると、モデルと差がない。"""
    for row in (ProcedureRow, VersionRow, ElementRow):
        assert row.__tablename__ in Base.metadata.tables
    engine = open_database(None)
    with engine.connect() as connection:
        diff = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    assert diff == []


def test_creates_missing_folder(tmp_path: Path):
    """STORE-PATH-01：場所のフォルダがなければ作る。"""
    path = tmp_path / "a" / "b" / "x.db"
    open_database(path).dispose()
    assert path.is_file()


def test_open_twice_is_fine(tmp_path: Path):
    """STORE-DATA-04：開き直しても、移行は一度だけ。"""
    path = tmp_path / "x.db"
    open_database(path).dispose()
    open_database(path).dispose()


def failure(path: Path) -> str:
    with pytest.raises(DatabaseError) as info:
        open_database(path)
    return str(info.value)


def test_directory_is_not_openable(tmp_path: Path):
    """STORE-CAUSE-01：場所がフォルダなら開けない。"""
    assert failure(tmp_path) == "フォルダやファイルを作れない、または書けない"


def test_file_under_a_file_is_not_creatable(tmp_path: Path):
    """STORE-CAUSE-01：フォルダを作れなければ開けない。"""
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    assert "作れない" in failure(blocker / "x.db")


def test_not_a_sqlite_file(tmp_path: Path):
    """STORE-CAUSE-02：SQLite のファイルでなければ開けない。"""
    path = tmp_path / "x.db"
    path.write_text("これは SQLite ではない" * 100, encoding="utf-8")
    assert failure(path) == "SQLite のファイルでない、または壊れている"


def test_foreign_tables(tmp_path: Path):
    """STORE-CAUSE-02：qata-server のものでない表があれば開けない（上書きしない）。"""
    path = tmp_path / "x.db"
    with sqlite3.connect(path) as connection:
        connection.execute("create table procedures (a text)")
    connection.close()
    assert failure(path) == "SQLite のファイルでない、または壊れている"


def test_newer_database(tmp_path: Path):
    """STORE-CAUSE-03：知らない移行の番号があれば開けない。"""
    path = tmp_path / "x.db"
    with sqlite3.connect(path) as connection:
        connection.execute("create table alembic_version (version_num text)")
        connection.execute("insert into alembic_version values ('9999')")
    connection.close()
    assert "新しい版" in failure(path)


def test_upgrade_keeps_procedures_without_parameters(tmp_path: Path):
    """STORE-DATA-09：前の形の保存先は欄を足し、今ある手順はパラメータなしで使える。"""
    path = tmp_path / "old.db"
    old = create_engine(f"sqlite:///{path.as_posix()}")
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    with old.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "0001")
        connection.exec_driver_sql(
            "insert into procedures values ('id1', 'a', null,"
            ' \'[{"operation": "take_screenshot", "arguments": {}}]\')'
        )
    old.dispose()
    engine = open_database(path)
    found = SqlProcedureStore(engine).get("a")
    engine.dispose()
    assert found is not None
    assert found.parameters == ()
    assert len(found.operations) == 1


def test_upgrade_adds_position_tables(tmp_path: Path):
    """PTBL-VER-10：位置の表のない形の保存先は表を足し、今ある手順はそのまま。"""
    path = tmp_path / "old.db"
    old = create_engine(f"sqlite:///{path.as_posix()}")
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    with old.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "0002")
        connection.exec_driver_sql(
            "insert into procedures values ('id1', 'a', null,"
            ' \'[{"operation": "take_screenshot", "arguments": {}}]\', null)'
        )
    old.dispose()
    engine = open_database(path)
    found = SqlProcedureStore(engine).get("a")
    tables = SqlPositionTableStore(engine).summaries()
    engine.dispose()
    assert found is not None
    assert tables == []
