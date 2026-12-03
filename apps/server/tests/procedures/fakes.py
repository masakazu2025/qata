"""手順のテストで使う偽物。qata-agent の代わりと、保存先（メモリの SQLite）。"""

from __future__ import annotations

from typing import Any

import anyio
import anyio.lowlevel

from qata_server.app import Backend
from qata_server.db import open_database
from qata_server.operations.execute import OperationAgent
from qata_server.operations.key_names import key_names
from qata_server.operations.wait import Clock
from qata_server.procedures.model import Procedure
from qata_server.procedures.service import ProcedureService
from qata_server.procedures.store import SqlProcedureStore
from qata_server.translation.service import PositionTableService
from qata_server.translation.store import SqlPositionTableStore

OPS: list[dict[str, Any]] = [
    {"operation": "tap_screen", "arguments": {"x": 200, "y": 300}},
    {"operation": "press_key", "arguments": {"key": "KeyA"}},
    {"operation": "take_screenshot", "arguments": {}},
]
CREATE_ARGS: dict[str, Any] = {
    "name": "メモ帳に a を入れる",
    "description": "メモ帳の本文をタップして、a を入れ、画面を撮る",
    "operations": OPS,
}


class FakeAgent:
    """呼ばれた順を覚える qata-agent の偽物。fail_at 番目（1 から）で失敗する。"""

    def __init__(self, fail_at: int | None = None, error: Exception | None = None):
        self.calls: list[tuple[Any, ...]] = []
        self.fail_at = fail_at
        self.error = error
        self.shots = 0

    def _record(self, call: tuple[Any, ...]) -> None:
        self.calls.append(call)
        if self.fail_at == len(self.calls) and self.error is not None:
            raise self.error

    async def get_screenshot(self) -> bytes:
        self._record(("screenshot",))
        self.shots += 1
        return f"png-{self.shots}".encode()

    async def press_key(self, key: str) -> None:
        self._record(("key", key))

    async def tap(self, x: int, y: int) -> None:
        self._record(("tap", x, y))


class FakeClock:
    """時間を進めるだけの偽の時計。最初の眠りだけ early 秒早く起きる。"""

    def __init__(self, early: float = 0.0, error: Exception | None = None) -> None:
        self.time = 0.0
        self.slept: list[float] = []
        self.early = early
        self.error = error

    def now(self) -> float:
        return self.time

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        if self.error is not None:
            raise self.error
        await anyio.lowlevel.checkpoint()  # ここで取り消される
        self.time += max(seconds - self.early, 0.0)
        self.early = 0.0


class GateClock(FakeClock):
    """眠りに入ったら waiting を立て、release が立つまで起きない時計。"""

    def __init__(self) -> None:
        super().__init__()
        self.waiting = anyio.Event()
        self.release = anyio.Event()

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.waiting.set()
        await self.release.wait()
        self.time += seconds


def make_store() -> SqlProcedureStore:
    return SqlProcedureStore(open_database(None))


def make_service(
    agent: OperationAgent | None = None,
    store: Any = None,
    names: Any = key_names,
    clock: Clock | None = None,
) -> ProcedureService:
    return ProcedureService(
        store or make_store(), agent or FakeAgent(), names, clock=clock
    )


def make_tables() -> PositionTableService:
    """位置の表を持つ部品（メモリの SQLite）。"""
    return PositionTableService(SqlPositionTableStore(open_database(None)), key_names)


def make_backend(
    agent: FakeAgent | None = None, store: Any = None, clock: Clock | None = None
) -> Backend:
    agent = agent or FakeAgent()
    return Backend(agent, make_service(agent, store, clock=clock), make_tables())


def procedure(
    name: str = "p", operations: list[dict[str, Any]] | None = None
) -> Procedure:
    ops = operations if operations is not None else OPS
    return Procedure(name, "説明", tuple(ops))
