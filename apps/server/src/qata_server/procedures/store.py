"""手順の保存（SQLite）。図や表は docs/design/procedure-store.md の STORE-DATA。

一回の呼び出しを一つのトランザクションにし、失敗したら書きかけを残さない。
同期の関数で、service.py がスレッドで呼ぶ（docs/adr/0014-procedure-storage.md）。
"""

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable
from functools import wraps
from typing import Any, Concatenate, cast

from sqlalchemy import JSON, CursorResult, Engine, delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column

from ..db.base import Base
from .model import Procedure, RenameResult, Summary


class ProcedureRow(Base):
    __tablename__ = "procedures"

    # 手順ごとに変わらない id。ツールには出さない（名前を直しても変わらない）
    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    description: Mapped[str | None]
    operations: Mapped[list[dict[str, Any]]] = mapped_column(JSON)


def _locked[S: SqlProcedureStore, **P, R](
    method: Callable[Concatenate[S, P], R],
) -> Callable[Concatenate[S, P], R]:
    @wraps(method)
    def run(self: S, *args: P.args, **kwargs: P.kwargs) -> R:
        with self.lock:
            return method(self, *args, **kwargs)

    return run


class SqlProcedureStore:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        # メモリの SQLite は接続が一つなので、スレッドをまたいで同時に使わせない
        self.lock = threading.Lock()

    @_locked
    def insert(self, procedure: Procedure) -> bool:
        """保存する。同じ名前があれば False（今ある手順は変えない。STORE-DATA-05）。"""
        try:
            with Session(self._engine) as session, session.begin():
                session.add(
                    ProcedureRow(
                        id=uuid.uuid4().hex,
                        name=procedure.name,
                        description=procedure.description,
                        operations=list(procedure.operations),
                    )
                )
        except IntegrityError:
            return False
        return True

    @_locked
    def get(self, name: str) -> Procedure | None:
        with Session(self._engine) as session:
            row = session.scalars(
                select(ProcedureRow).where(ProcedureRow.name == name)
            ).one_or_none()
            return None if row is None else _to_procedure(row)

    @_locked
    def summaries(self) -> list[Summary]:
        """名前のコードポイントの順（STORE-DATA-07）。"""
        with Session(self._engine) as session:
            rows = session.scalars(select(ProcedureRow)).all()
            found = [_to_procedure(row) for row in rows]
        found.sort(key=lambda procedure: procedure.name)
        return [Summary(p.name, p.description or "", len(p.operations)) for p in found]

    @_locked
    def replace(self, procedure: Procedure) -> bool:
        """説明と操作の並びを置き換える。名前の手順がなければ False。"""
        with Session(self._engine) as session, session.begin():
            result = session.execute(
                update(ProcedureRow)
                .where(ProcedureRow.name == procedure.name)
                .values(
                    description=procedure.description,
                    operations=list(procedure.operations),
                )
            )
            return cast("CursorResult[Any]", result).rowcount > 0

    @_locked
    def rename(self, name: str, new_name: str) -> RenameResult:
        """名前を直す。id と中身は変えない（PROC-STATE-12〜15）。"""
        try:
            with Session(self._engine) as session, session.begin():
                result = session.execute(
                    update(ProcedureRow)
                    .where(ProcedureRow.name == name)
                    .values(name=new_name)
                )
                if cast("CursorResult[Any]", result).rowcount == 0:
                    return "missing"
        except IntegrityError:
            return "exists"
        return "renamed"

    @_locked
    def remove(self, name: str) -> bool:
        """消す。名前の手順がなければ False。"""
        with Session(self._engine) as session, session.begin():
            result = session.execute(
                delete(ProcedureRow).where(ProcedureRow.name == name)
            )
            return cast("CursorResult[Any]", result).rowcount > 0


def _to_procedure(row: ProcedureRow) -> Procedure:
    """読んだ行を手順にする。形が違えば ValueError（PROC-CAUSE-05）。"""
    operations = cast("object", row.operations)
    if not isinstance(operations, list):
        raise ValueError("保存した操作の並びの形が違う")
    items = cast("list[object]", operations)
    if not all(isinstance(item, dict) for item in items):
        raise ValueError("保存した操作の並びの形が違う")
    return Procedure(
        row.name, row.description, tuple(cast("list[dict[str, Any]]", items))
    )
