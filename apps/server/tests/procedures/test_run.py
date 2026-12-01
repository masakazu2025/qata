"""手順の再生。図や表は docs/design/procedure-run.md。"""

from __future__ import annotations

from typing import Any

import pytest

from qata_server.errors import Code, QataError

from .fakes import OPS, FakeAgent, make_service, procedure

pytestmark = pytest.mark.anyio


async def failure(service: Any, name: str = "p") -> QataError:
    with pytest.raises(QataError) as info:
        await service.run(name)
    return info.value


async def test_runs_all_operations_in_order():
    """RUN-SEQ-01、RUN-STEP-01、RUN-STEP-02、RUN-STEP-03、RUN-RULE-05：順に実行し、画像を撮った順に返す。"""
    agent = FakeAgent()
    service = make_service(agent)
    steps = [OPS[2], OPS[1], OPS[2], OPS[0]]
    await service.create(procedure("p", steps))
    result = await service.run("p")
    assert agent.calls == [
        ("screenshot",),
        ("key", "KeyA"),
        ("screenshot",),
        ("tap", 200, 300),
    ]
    assert result.images == (b"png-1", b"png-2")
    assert (result.name, result.operation_count) == ("p", 4)
    assert (await service.get("p")).operations == tuple(steps)


async def test_run_without_screenshot_has_no_images():
    """RUN-FORM-02 の元：take_screenshot がなければ、画像はない。"""
    service = make_service()
    await service.create(procedure("p", OPS[:2]))
    assert (await service.run("p")).images == ()


async def test_stops_at_first_failure():
    """RUN-SEQ-02、RUN-RULE-02、RUN-CAUSE-03：2 番目で失敗したら、3 番目は呼ばない。"""
    error = QataError(Code.INPUT_FAILED, "画面がロックされている")
    agent = FakeAgent(fail_at=2, error=error)
    service = make_service(agent)
    await service.create(procedure("p"))
    got = await failure(service)
    assert got.code == Code.PROCEDURE_STEP_FAILED
    assert got.message == (
        "手順 p の 2 番目の操作（press_key）で止まった：input_failed"
        "\n画面がロックされている"
    )
    assert len(agent.calls) == 2  # 呼び直さない・次を呼ばない


@pytest.mark.parametrize(
    ("index", "code", "message"),
    [
        pytest.param(
            1,
            Code.AGENT_UNREACHABLE,
            "qata-agent につながらない",
            id="RUN-CAUSE-01-unreachable",
        ),
        pytest.param(1, Code.AGENT_TIMEOUT, "応答しない", id="RUN-CAUSE-01-timeout"),
        pytest.param(1, Code.AGENT_ERROR, "応答がおかしい", id="RUN-CAUSE-01-error"),
        pytest.param(3, Code.SCREENSHOT_FAILED, "ロック中", id="RUN-CAUSE-02"),
        pytest.param(2, Code.INPUT_FAILED, "ロック中", id="RUN-CAUSE-03"),
        pytest.param(
            1, Code.POSITION_OUT_OF_SCREEN, "範囲は 0 ≤ x < 1920", id="RUN-CAUSE-04"
        ),
    ],
)
async def test_original_code_is_kept(index: int, code: Code, message: str):
    """RUN-CAUSE-01〜04：止まった操作の元の code と説明を、そのまま書く。"""
    agent = FakeAgent(fail_at=index, error=QataError(code, message))
    service = make_service(agent)
    await service.create(procedure("p"))
    got = await failure(service)
    name = ["tap_screen", "press_key", "take_screenshot"][index - 1]
    first = got.message.splitlines()
    assert first[0] == f"手順 p の {index} 番目の操作（{name}）で止まった：{code}"
    assert first[1:] == [message]


async def test_check_before_start_stops_without_calling_agent():
    """RUN-SEQ-03、RUN-CHECK-02、RUN-CAUSE-05：今は受け付けない操作があれば、一つも実行しない。"""
    agent = FakeAgent()
    service = make_service(agent, names=lambda: ["KeyB"])
    await service.create(procedure("p"))
    got = await failure(service)
    assert got.code == Code.PROCEDURE_STEP_FAILED
    lines = got.message.splitlines()
    assert (
        lines[0] == "手順 p の 2 番目の操作（press_key）で止まった：invalid_arguments"
    )
    assert "キーの名前でない" in lines[1]
    assert agent.calls == []


async def test_check_reports_unknown_operation_name():
    """RUN-CHECK-02：保存した操作の名前が今は知らないものでも、止まった操作として返す。"""
    from qata_server.procedures.model import Procedure

    agent = FakeAgent()
    service = make_service(agent)
    bad = Procedure("p", None, ({"operation": "click", "arguments": {}}, OPS[2]))
    assert service._store.insert(bad)  # pyright: ignore[reportPrivateUsage]
    got = await failure(service)
    assert got.message.startswith(
        "手順 p の 1 番目の操作（click）で止まった：invalid_arguments"
    )
    assert agent.calls == []


async def test_all_valid_operations_run():
    """RUN-CHECK-01：今の決まりに合えば、先頭から実行する。"""
    agent = FakeAgent()
    service = make_service(agent)
    await service.create(procedure("p"))
    await service.run("p")
    assert len(agent.calls) == 3


async def test_missing_procedure():
    """RUN-SEQ-04、RUN-CAUSE-07：ない名前は procedure_not_found。操作は始まらない。"""
    agent = FakeAgent()
    got = await failure(make_service(agent), "none")
    assert got.code == Code.PROCEDURE_NOT_FOUND
    assert agent.calls == []


async def test_unexpected_exception_becomes_internal_error_step():
    """RUN-CAUSE-06：操作の中の予期しない例外は、internal_error（説明なし）で止まる。"""
    agent = FakeAgent(fail_at=2, error=RuntimeError("secret detail"))
    service = make_service(agent)
    await service.create(procedure("p"))
    got = await failure(service)
    assert got.code == Code.PROCEDURE_STEP_FAILED
    assert (
        got.message == "手順 p の 2 番目の操作（press_key）で止まった：internal_error"
    )
    assert "secret" not in got.message


async def test_store_failure_is_not_a_step_failure():
    """RUN-CAUSE-08：読めなければ、操作は始まらず、例外のまま。"""
    from .test_service import BrokenStore

    agent = FakeAgent()
    service = make_service(agent, store=BrokenStore())
    with pytest.raises(ValueError, match="形が違う"):
        await service.run("p")
    assert agent.calls == []


class EditingAgent(FakeAgent):
    """最初の操作の途中で、手順を直して消す偽物。"""

    def __init__(self) -> None:
        super().__init__()
        self.service: Any = None

    async def tap(self, x: int, y: int) -> None:
        await super().tap(x, y)
        await self.service.update(procedure("p", OPS[2:]))
        await self.service.delete("p")
        # 再生中も、ほかの呼び出しは断られない
        await self.service.list()


async def test_reads_once_and_ignores_later_edits():
    """RUN-RULE-01、RUN-RULE-04：途中で直されても消されても、始めに読んだ中身で最後まで流す。"""
    agent = EditingAgent()
    service = make_service(agent)
    agent.service = service
    await service.create(procedure("p"))
    result = await service.run("p")
    assert [call[0] for call in agent.calls] == ["tap", "key", "screenshot"]
    assert result.operation_count == 3


async def test_no_limit_on_whole_run():
    """RUN-RULE-03：再生の全体の上限は置かない（100 個の操作を最後まで流す）。"""
    agent = FakeAgent()
    service = make_service(agent)
    await service.create(procedure("p", [OPS[1]] * 100))
    assert (await service.run("p")).operation_count == 100
    assert len(agent.calls) == 100
