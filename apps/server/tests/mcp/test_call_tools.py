"""手順の中の呼び出しを、MCP のツールから使う。

図や表は docs/design/procedure-call.md。
"""

from __future__ import annotations

from typing import Any

import pytest

from qata_server.errors import Code, QataError

from ..procedures.fakes import OPS, FakeAgent
from ..procedures.test_calls import call
from .test_procedures import Session, text_of

pytestmark = pytest.mark.anyio

WAIT: dict[str, Any] = {"operation": "wait", "arguments": {"milliseconds": 1}}


async def save(session: Session, name: str, *operations: dict[str, Any]) -> None:
    result = await session.call(
        "create_procedure", {"name": name, "operations": list(operations)}
    )
    assert result.is_error is False


async def test_save_get_rename_run_through_the_tools():
    """CALL-SAVE-02、CALL-RUN-07、CALL-CHECK-07：名前を直しても、呼び出しは切れない。"""
    session = Session()
    await save(session, "B", WAIT)
    created = await session.call(
        "create_procedure", {"name": "A", "operations": [call("B"), WAIT]}
    )
    assert text_of(created) == "手順 A を保存した（操作 2 個）"
    await session.call("rename_procedure", {"name": "B", "new_name": "B2"})
    got = await session.call("get_procedure", {"name": "A"})
    assert '"name": "B2"' in text_of(got)
    run = await session.call("run_procedure", {"name": "A"})
    assert text_of(run) == "手順 A を再生した（操作 2 個）"


async def test_errors_through_the_tools():
    """CALL-CAUSE-01、CALL-CAUSE-02、CALL-CAUSE-03、CALL-CAUSE-04：コードと一行目の形。"""
    session = Session()
    await save(session, "B", WAIT)
    missing = await session.call(
        "create_procedure", {"name": "A", "operations": [call("none")]}
    )
    assert text_of(missing).startswith("procedure_not_found\n")
    cycle = await session.call(
        "create_procedure", {"name": "A", "operations": [call("A")]}
    )
    assert text_of(cycle).startswith("procedure_call_cycle\n")
    made = await session.call(
        "create_procedure", {"name": "A", "operations": [call("B")] * 100}
    )
    assert made.is_error is False
    big = await session.call(
        "create_procedure", {"name": "C", "operations": [call("A")] * 11}
    )
    assert text_of(big).startswith("procedure_too_large\n")
    used = await session.call("delete_procedure", {"name": "B"})
    assert used.is_error is True
    assert text_of(used).startswith("procedure_in_use\n")
    assert "「A」" in text_of(used)


async def test_call_path_through_run_tool():
    """CALL-PATH-01：qata-agent につながらないとき、二行目に道筋が出る。"""
    agent = FakeAgent(fail_at=1, error=QataError(Code.AGENT_UNREACHABLE, "x"))
    session = Session(agent)
    await save(session, "C", OPS[1])
    await save(session, "D", WAIT, call("C"))
    result = await session.call("run_procedure", {"name": "D"})
    assert text_of(result).splitlines()[1] == (
        "手順 D の 2 番目の操作（call_procedure） → "
        "手順 C の 1 番目の操作（press_key）で止まった：agent_unreachable"
    )
