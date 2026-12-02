"""REST の再生の結果とログ。

図や表は docs/design/rest-api.md（REST-RUN・REST-LOG・REST-SEQ-01・03）。
"""

from __future__ import annotations

import base64
from typing import Any

import pytest

from qata_server.db import open_database
from qata_server.errors import Code, QataError

from ..procedures.fakes import FakeAgent
from .helpers import SHOT, break_stored, build, client, op, post, ref, save, service

PRESS = op("press_key", key="KeyA")
TAP = op("tap_screen", x=10, y=20)

# ---- REST-RUN ----


@pytest.mark.anyio
async def test_completed_with_images_in_order():
    """REST-SEQ-01、REST-RUN-02：呼ばれる手順の中で撮ったものも、撮った順に。"""
    app = build()
    await save(app, "inner", SHOT)
    await save(app, "S", SHOT, op("call_procedure", name="inner"), SHOT)
    response = await post(app, "S")
    body = response.json()
    assert body["operation_count"] == 3
    assert body["images"] == [
        {"media_type": "image/png", "data": base64.b64encode(png).decode()}
        for png in (b"png-1", b"png-2", b"png-3")
    ]


@pytest.mark.anyio
async def test_many_large_images_are_returned():
    """REST-CAUSE-09：画像が大きくても、上限を置かずに返す。"""

    class Big(FakeAgent):
        async def get_screenshot(self) -> bytes:
            return b"x" * 3_000_000

    app = build(Big())
    await save(app, "S", SHOT, SHOT)
    images = (await post(app, "S")).json()["images"]
    assert [len(base64.b64decode(one["data"])) for one in images] == [3_000_000] * 2


UNREACHABLE = QataError(Code.AGENT_UNREACHABLE, "qata-agent につながらない")


@pytest.mark.anyio
async def test_stopped_by_an_operation():
    """REST-SEQ-03、REST-RUN-03、REST-RUN-07、REST-CAUSE-06

    撮った後で止まっても、画像は返さない。
    """
    app = build(FakeAgent(fail_at=2, error=UNREACHABLE))
    await save(app, "A", SHOT, TAP, PRESS)
    response = await post(app, "A")
    assert response.status_code == 200
    assert response.json() == {
        "outcome": "stopped",
        "procedure_name": "A",
        "operation_count": 3,
        "stopped_at": [
            {"procedure_name": "A", "operation_number": 2, "operation": "tap_screen"}
        ],
        "code": "agent_unreachable",
        "detail": "qata-agent につながらない",
    }
    assert not service(app).playback.is_running


@pytest.mark.anyio
async def test_stopped_inside_a_called_procedure():
    """REST-RUN-04：道筋は、再生した手順から一段ずつ。"""
    app = build(FakeAgent(fail_at=1, error=UNREACHABLE))
    await save(app, "A", TAP)
    wait = op("wait", milliseconds=1)
    await save(app, "C", wait, op("call_procedure", name="A"))
    body = (await post(app, "C")).json()
    assert body["procedure_name"] == "C"
    assert body["operation_count"] == 2
    assert body["stopped_at"] == [
        {"procedure_name": "C", "operation_number": 2, "operation": "call_procedure"},
        {"procedure_name": "A", "operation_number": 1, "operation": "tap_screen"},
    ]


@pytest.mark.anyio
async def test_stopped_by_the_check_before_playing():
    """REST-RUN-05：始める前の確かめで止まったら、操作は一つも実行しない。"""
    agent = FakeAgent()
    app = build(agent)
    parameters = [{"name": "ms", "type": "integer"}]
    wait = op("wait", milliseconds=ref("ms"))
    await save(app, "W", PRESS, wait, parameters=parameters)
    body = (await post(app, "W", b'{"values": {"ms": 0}}')).json()
    assert body["outcome"] == "stopped"
    assert body["code"] == "invalid_arguments"
    assert body["stopped_at"][0]["operation_number"] == 2
    assert agent.calls == []


@pytest.mark.anyio
async def test_unexpected_error_in_an_operation():
    """REST-RUN-06：操作の中の予期しない例外は internal_error で止まる。detail なし。"""
    app = build(FakeAgent(fail_at=1, error=RuntimeError("中の様子")))
    await save(app, "A", TAP)
    response = await post(app, "A")
    assert response.json()["code"] == "internal_error"
    assert "detail" not in response.json()
    assert "中の様子" not in response.text


@pytest.mark.anyio
async def test_unexpected_error_outside_operations():
    """REST-RUN-08：呼ぶ手順が読めなければ 500。再生中は解く。"""
    engine = open_database(None)
    app = build(engine=engine)
    await save(app, "A", SHOT)
    await save(app, "C", op("call_procedure", name="A"))
    break_stored(engine, "A")
    response = await post(app, "C")
    assert response.status_code == 500
    assert response.json() == {
        "type": "about:blank",
        "title": "Internal Server Error",
        "status": 500,
        "code": "internal_error",
    }
    assert not service(app).playback.is_running


# ---- REST-LOG ----


@pytest.mark.anyio
async def test_logs_of_calls_and_results(log_lines: Any):
    """REST-LOG-01、REST-LOG-02、REST-LOG-03、REST-LOG-04

    呼ばれたことと、返した code と outcome を出す。
    """
    app = build(FakeAgent(fail_at=1, error=UNREACHABLE))
    await save(app, "A", TAP)
    async with client(app) as http:
        await http.get("/api/procedures")
    await post(app, "A")
    await post(app, "A")
    await post(app, "NoSuch")
    text = "\n".join(line for line in log_lines() if "qata_server.rest" in line)
    assert "REST が呼ばれた operation=list_procedures" in text
    assert "REST が結果を返した operation=list_procedures" in text
    assert "REST が呼ばれた operation=run_procedure procedure=A" in text
    assert (
        "REST が再生の結果を返した（outcome=stopped） "
        "operation=run_procedure procedure=A code=agent_unreachable"
    ) in text
    assert "（outcome=completed） operation=run_procedure procedure=A" in text
    assert "REST がエラーを返した" in text
    assert "code=procedure_not_found" in text


@pytest.mark.anyio
async def test_log_of_unexpected_error(log_lines: Any):
    """REST-LOG-05：予期しない例外は error で、スタックを一回だけ。"""
    engine = open_database(None)
    app = build(engine=engine)
    await save(app, "A", SHOT)
    break_stored(engine, "A")
    async with client(app) as http:
        await http.get("/api/procedures/A")
    errors = [line for line in log_lines() if " ERROR " in line]
    assert len(errors) == 1
    assert "REST で予期しないエラー" in errors[0]
    assert "code=internal_error" in errors[0]
    assert "Traceback" in errors[0]


@pytest.mark.anyio
async def test_passed_values_are_never_shown(log_lines: Any):
    """REST-LOG-07：渡した値は、どの応答の説明にも、どのログにも出ない。"""
    parameters = [
        {"name": "text", "type": "string"},
        {"name": "n", "type": "integer"},
    ]
    press = op("press_key", key=ref("text"))
    tap = op("tap_screen", x=ref("n"), y=0)
    seen: list[str] = []
    for fail_at, key in ((None, "KeyQ"), (1, "KeyQ"), (2, "KeyQ"), (None, "SECRET9")):
        agent = FakeAgent(fail_at=fail_at, error=UNREACHABLE)
        app = build(agent)
        await save(app, "W", press, tap, parameters=parameters)
        body = '{"values": {"text": "' + key + '", "n": 987654}}'
        seen.append((await post(app, "W", body.encode())).text)
    app = build(FakeAgent(fail_at=1, error=RuntimeError("KeyQ")))
    await save(app, "W", press, tap, parameters=parameters)
    seen.append(
        (await post(app, "W", b'{"values": {"text": "KeyQ", "n": 987654}}')).text
    )
    everything = "\n".join(seen + log_lines())
    for secret in ("KeyQ", "SECRET9", "987654"):
        assert secret not in everything
