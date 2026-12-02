"""手順の保存（SQLite）。図や表は docs/design/procedure-store.md の STORE-DATA。

一回の呼び出しを一つのトランザクションにし、失敗したら書きかけを残さない。
同期の関数で、service.py がスレッドで呼ぶ（docs/adr/0014-procedure-storage.md）。
"""

from __future__ import annotations

import json
import threading
import uuid
from collections.abc import Callable
from functools import wraps
from typing import Any, Concatenate, cast

from sqlalchemy import (
    JSON,
    CursorResult,
    Engine,
    String,
    delete,
    select,
    type_coerce,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column

from ..db.base import Base
from .model import Procedure, RenameResult, Summary
from .stored_calls import Snapshot, build_procedure, to_stored


class ProcedureRow(Base):
    __tablename__ = "procedures"

    # 手順ごとに変わらない id。ツールには出さない（名前を直しても変わらない）
    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    description: Mapped[str | None]
    operations: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    # パラメータのない手順は NULL（JSON の null にしない）
    parameters: Mapped[list[dict[str, str]] | None] = mapped_column(
        JSON(none_as_null=True)
    )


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
                        operations=to_stored(procedure.operations, _ids(session)),
                        parameters=_stored_parameters(procedure),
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
            return None if row is None else _to_procedure(row, _names(session))

    @_locked
    def snapshot(self) -> Snapshot:
        """すべての手順を、名前をキーにして一度に読む（呼び出しは名前にして返す）。

        読めない手順は、名前だけを unreadable に入れる（CALL-CAUSE-08）。
        """
        found: dict[str, Procedure] = {}
        unreadable: set[str] = set()
        with Session(self._engine) as session:
            names = _names(session)
            # 操作の並びとパラメータは文字のまま読み、行ごとに JSON として読む
            rows = session.execute(
                select(
                    ProcedureRow.name,
                    ProcedureRow.description,
                    type_coerce(ProcedureRow.operations, String),
                    type_coerce(ProcedureRow.parameters, String),
                )
            )
            for name, description, body, column in rows:
                declared = cast("str | None", column)  # パラメータがなければ NULL
                try:
                    found[name] = build_procedure(
                        name,
                        description,
                        json.loads(body),
                        None if declared is None else json.loads(declared),
                        names,
                    )
                except ValueError:  # JSON として読めない・形が違う・呼び出しの先がない
                    unreadable.add(name)
        return Snapshot(found, frozenset(unreadable))

    @_locked
    def summaries(self) -> list[Summary]:
        """名前のコードポイントの順（STORE-DATA-07）。"""
        with Session(self._engine) as session:
            names = _names(session)
            rows = session.scalars(select(ProcedureRow)).all()
            found = [_to_procedure(row, names) for row in rows]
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
                    operations=to_stored(procedure.operations, _ids(session)),
                    parameters=_stored_parameters(procedure),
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


def _names(session: Session) -> dict[str, str]:
    """手順の id から、今の名前（呼び出しを名前に戻すため）。"""
    pairs = session.execute(select(ProcedureRow.id, ProcedureRow.name))
    return {stored_id: name for stored_id, name in pairs}


def _ids(session: Session) -> dict[str, str]:
    """手順の名前から id（呼び出しを id で保存するため）。"""
    return {name: stored_id for stored_id, name in _names(session).items()}


def _to_procedure(row: ProcedureRow, names: dict[str, str]) -> Procedure:
    """読んだ行を手順にする。形が違えば ValueError（PROC-CAUSE-05）。"""
    return build_procedure(
        row.name, row.description, row.operations, row.parameters, names
    )


def _stored_parameters(procedure: Procedure) -> list[dict[str, str]] | None:
    return [one.as_dict() for one in procedure.parameters] or None
