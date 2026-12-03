"""位置の表の保存（SQLite）。図や表は docs/design/position-tables.md の PTBL-VER。

版と UI 要素は一つのトランザクションで入れ、版の番号は入れる文の中で決める。
同期の関数で、service.py がスレッドで呼ぶ（docs/adr/0023-position-table-storage.md）。
"""

from __future__ import annotations

from sqlalchemy import (
    Engine,
    ForeignKey,
    UniqueConstraint,
    func,
    insert,
    select,
)
from sqlalchemy.orm import Mapped, Session, mapped_column

from ..db.base import Base
from ..db.lock import engine_lock
from .model import Element, Looked, PositionTable, Query, VersionSummary

# SQLite の整数の上限。これより大きい番号の版はない（PTBL-RANGE-06）
MAX_STORED_INTEGER = 2**63 - 1


class VersionRow(Base):
    __tablename__ = "position_table_versions"
    __table_args__ = (UniqueConstraint("configuration", "version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    configuration: Mapped[str]
    version: Mapped[int]
    description: Mapped[str]
    screen_state_count: Mapped[int]
    element_count: Mapped[int]


class ElementRow(Base):
    __tablename__ = "position_table_elements"

    # 主キーの順で、画面の状態があるかと、UI 要素一つを速く引ける
    version_id: Mapped[int] = mapped_column(
        ForeignKey("position_table_versions.id"), primary_key=True
    )
    screen_state: Mapped[str] = mapped_column(primary_key=True)
    element: Mapped[str] = mapped_column(primary_key=True)
    # 画面の位置は整数の大きさに上限がないので、十進の文字で持つ
    x: Mapped[str | None]
    y: Mapped[str | None]
    key: Mapped[str | None]


class SqlPositionTableStore:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        # 手順の保存と同じ接続を使うことがあるので、鍵は保存先ごとに一つ
        self._lock = engine_lock(engine)

    def add(self, table: PositionTable) -> int:
        """その構成の次の版として保存して、番号を返す（PTBL-VER-01〜06）。"""
        next_version = (
            select(func.coalesce(func.max(VersionRow.version), 0) + 1)
            .where(VersionRow.configuration == table.configuration)
            .scalar_subquery()
        )
        with self._lock, Session(self._engine) as session, session.begin():
            version_id, version = session.execute(
                insert(VersionRow)
                .values(
                    configuration=table.configuration,
                    version=next_version,
                    description=table.description,
                    screen_state_count=len(table.screen_states),
                    element_count=table.element_count,
                )
                .returning(VersionRow.id, VersionRow.version)
            ).one()
            # render_nulls：NULL の欄の違いで文を分けず、一度にまとめて入れる
            session.execute(
                insert(ElementRow).execution_options(render_nulls=True),
                _element_values(version_id, table),
            )
        return version

    def summaries(self) -> list[VersionSummary]:
        with self._lock, Session(self._engine) as session:
            rows = session.scalars(select(VersionRow)).all()
            return [
                VersionSummary(
                    row.configuration,
                    row.version,
                    row.description,
                    row.screen_state_count,
                    row.element_count,
                )
                for row in rows
            ]

    def look_up(self, query: Query) -> Looked:
        with self._lock, Session(self._engine) as session:
            found = _find_version(session, query)
            if found is None:
                return Looked(None)
            version_id, version = found
            in_state = (
                ElementRow.version_id == version_id,
                ElementRow.screen_state == query.screen_state,
            )
            if (
                session.scalars(select(ElementRow).where(*in_state).limit(1)).first()
                is None
            ):
                return Looked(version)
            row = session.get(
                ElementRow, (version_id, query.screen_state, query.element)
            )
            return Looked(version, True, None if row is None else _element(row))


def _find_version(session: Session, query: Query) -> tuple[int, int] | None:
    """指した版（省けば一番新しい版）の id と番号。なければ None。"""
    statement = select(VersionRow.id, VersionRow.version).where(
        VersionRow.configuration == query.configuration
    )
    if query.version is None:
        statement = statement.order_by(VersionRow.version.desc()).limit(1)
    elif query.version > MAX_STORED_INTEGER:
        return None
    else:
        statement = statement.where(VersionRow.version == query.version)
    row = session.execute(statement).first()
    return None if row is None else (row[0], row[1])


def _element_values(version_id: int, table: PositionTable) -> list[dict[str, object]]:
    return [
        {
            "version_id": version_id,
            "screen_state": state.name,
            "element": one.name,
            "x": None if one.position is None else str(one.position[0]),
            "y": None if one.position is None else str(one.position[1]),
            "key": one.key,
        }
        for state in table.screen_states
        for one in state.elements
    ]


def _element(row: ElementRow) -> Element:
    position = None
    if row.x is not None and row.y is not None:
        position = (int(row.x), int(row.y))
    return Element(row.element, position, row.key)
