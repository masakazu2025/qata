"""REST の作る・直す・名前を直す・消すを、保存の確かめで断るとき。

図や表は docs/design/rest-write.md（REST-NEW・REST-PUT・REST-PATCH・
REST-DEL・REST-RESP・REST-WCAUSE）。本文の形は test_write_body.py。
どこで断っても、今ある手順を変えない。
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from qata_server.db import open_database
from qata_server.errors import QataError

from .helpers import SHOT, break_stored, build, op, save
from .write_helpers import (
    BASE_PATH,
    PARAMETERS,
    doc,
    path,
    refused,
    saved,
    send,
    state,
    stored_rows,
    tool,
)

OVER = 11  # H（操作 100 個）を 11 回呼ぶと、1000 個を超える
CALL_NONE = op("call_procedure", name="NoSuch")
TOO_LARGE = [op("call_procedure", name="H")] * OVER
CYCLE = op("call_procedure", name="C")
NO_VALUES = op("call_procedure", name="W")
TEXT = {"content-type": "text/plain"}
REWRITE = "本文の name は、パスの名前と同じにする（名前は PATCH で直す）"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("body", "headers", "status", "code", "words"),
    [
        pytest.param(
            [], TEXT, 415, "unsupported_media_type", [], id="REST-NEW-01"
        ),
        pytest.param(
            doc("W", op("jump")), None, 400, "invalid_arguments",
            ["1 番目の操作"], id="REST-NEW-02",
        ),
        pytest.param(
            doc("W", CALL_NONE), None, 409, "procedure_already_exists",
            ["手順 W がもうある"], id="REST-NEW-03",
        ),
        pytest.param(
            doc("N", CALL_NONE), None, 422, "procedure_not_found",
            ["1 番目の操作", "NoSuch"], id="REST-NEW-04",
        ),
        pytest.param(
            doc("N", op("call_procedure", name="N")), None, 422,
            "procedure_call_cycle", ["N → N"], id="REST-NEW-05",
        ),
        pytest.param(
            doc("N", *TOO_LARGE), None, 422, "procedure_too_large",
            ["1100 個"], id="REST-NEW-06",
        ),
        pytest.param(
            doc("N", NO_VALUES), None, 422, "procedure_values_mismatch",
            ["ms"], id="REST-NEW-07",
        ),
    ],
)  # fmt: skip
async def test_create_refusals(
    body: object,
    headers: dict[str, str] | None,
    status: int,
    code: str,
    words: list[str],
):
    """REST-WSEQ-03、REST-WCAUSE-01・04・06〜09：上の行から順（番号は id）。

    REST-WCAUSE-01、REST-WCAUSE-04、REST-WCAUSE-06、REST-WCAUSE-07、
    REST-WCAUSE-08、REST-WCAUSE-09
    """
    got = await refused(
        "POST", BASE_PATH, content=json.dumps(body).encode(), headers=headers
    )
    assert got[:2] == (status, code)
    for word in words:
        assert word in got[2]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("name", "body", "status", "code", "words"),
    [
        pytest.param(
            "NoSuch", doc("Other", op("jump")), 400, "invalid_arguments",
            ["1 番目の操作"], id="REST-PUT-02",
        ),
        pytest.param(
            "NoSuch", doc("Other", CALL_NONE), 400, "invalid_arguments",
            [REWRITE], id="REST-PUT-03",
        ),
        pytest.param(
            " x", doc("x"), 400, "invalid_arguments", [REWRITE], id="REST-PUT-04"
        ),
        pytest.param(
            "NoSuch", doc("NoSuch", CALL_NONE), 404, "procedure_not_found",
            ["手順 NoSuch がない"], id="REST-PUT-05",
        ),
        pytest.param(
            "H", doc("H", CALL_NONE), 422, "procedure_not_found",
            ["1 番目の操作", "NoSuch"], id="REST-PUT-06",
        ),
        pytest.param(
            "W", doc("W", CYCLE, parameters=PARAMETERS), 422,
            "procedure_call_cycle", ["W → C → W"], id="REST-PUT-06-cycle",
        ),
        pytest.param(
            "H", doc("H", *TOO_LARGE), 422, "procedure_call_cycle",
            ["H → H"], id="REST-PUT-06-self",
        ),
    ],
)  # fmt: skip
async def test_update_refusals(
    name: str, body: dict[str, Any], status: int, code: str, words: list[str]
):
    """REST-WCAUSE-03：上の行から順。どれで断っても変えない（番号は id）。"""
    got = await refused("PUT", path(name), body)
    assert got[:2] == (status, code)
    for word in words:
        assert word in got[2]


@pytest.mark.anyio
async def test_update_content_type_first():
    """REST-PUT-01：Content-Type は、本文とパスより先。"""
    got = await refused("PUT", path("NoSuch"), content=b"[", headers=TEXT)
    assert got[:2] == (415, "unsupported_media_type")


@pytest.mark.anyio
async def test_update_makes_a_caller_too_large():
    """REST-PUT-07：直す手順を呼んでいる手順が、大きすぎなくなる直しは断る。"""
    app = build()
    await save(app, "leaf", SHOT)
    await save(app, "many", *[op("call_procedure", name="leaf")] * 100)
    await save(app, "top", *[op("call_procedure", name="many")] * 10)
    before = await state(app)
    response = await send(app, "PUT", path("leaf"), doc("leaf", SHOT, SHOT))
    assert response.status_code == 422
    assert response.json()["code"] == "procedure_too_large"
    assert "top" in response.json()["detail"]
    assert await state(app) == before


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("name", "body", "headers", "status", "code", "detail"),
    [
        pytest.param(
            "NoSuch", {}, TEXT, 415, "unsupported_media_type",
            "Content-Type は application/json にする", id="REST-PATCH-01",
        ),
        pytest.param(
            "NoSuch", {}, None, 400, "invalid_arguments",
            "本文には欄 name が要る", id="REST-PATCH-02",
        ),
        pytest.param(
            "NoSuch", {"name": "W"}, None, 404, "procedure_not_found",
            "手順 NoSuch がない", id="REST-PATCH-03",
        ),
        pytest.param(
            " SECRET9", {"name": "N"}, None, 404, "procedure_not_found",
            "その名前の手順はない（名前の決まりに合わない）", id="REST-PATCH-04",
        ),
        pytest.param(
            "W", {"name": "C"}, None, 409, "procedure_already_exists",
            "手順 C がもうある", id="REST-PATCH-05",
        ),
    ],
)  # fmt: skip
async def test_rename_refusals(  # noqa: PLR0913, PLR0917  表の一行をそのまま受ける
    name: str,
    body: dict[str, Any],
    headers: dict[str, str] | None,
    status: int,
    code: str,
    detail: str,
):
    """上の行から順（番号は id）。"""
    content = json.dumps(body).encode()
    got = await refused("PATCH", path(name), content=content, headers=headers)
    assert got == (status, code, detail)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("name", "status", "code", "detail"),
    [
        pytest.param(
            "NoSuch",
            404,
            "procedure_not_found",
            "手順 NoSuch がない",
            id="REST-DEL-01",
        ),
        pytest.param(
            " SECRET9",
            404,
            "procedure_not_found",
            "その名前の手順はない（名前の決まりに合わない）",
            id="REST-DEL-02",
        ),
        pytest.param(
            "W",
            409,
            "procedure_in_use",
            "手順 W は、ほかの手順から呼ばれている（呼んでいる手順：「C」）",
            id="REST-DEL-03",
        ),
    ],
)
async def test_delete_refusals(name: str, status: int, code: str, detail: str):
    """REST-WCAUSE-05：消さない（番号は id）。"""
    assert await refused("DELETE", path(name)) == (status, code, detail)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("method", "url", "body", "name", "arguments"),
    [
        pytest.param(
            "POST", BASE_PATH, doc("N", CALL_NONE),
            "create_procedure", doc("N", CALL_NONE), id="callee",
        ),
        pytest.param(
            "PUT", path("W"), doc("W", CYCLE, parameters=PARAMETERS),
            "update_procedure", doc("W", CYCLE, parameters=PARAMETERS), id="cycle",
        ),
        pytest.param(
            "PATCH", path("W"), {"name": "C"},
            "rename_procedure", {"name": "W", "new_name": "C"}, id="exists",
        ),
        pytest.param(
            "DELETE", path("W"), None,
            "delete_procedure", {"name": "W"}, id="in-use",
        ),
        pytest.param(
            "DELETE", path("NoSuch"), None,
            "delete_procedure", {"name": "NoSuch"}, id="missing",
        ),
    ],
)  # fmt: skip
async def test_code_and_detail_are_the_same_as_the_tool(
    method: str,
    url: str,
    body: object,
    name: str,
    arguments: dict[str, Any],
):
    """REST-RESP-05：code と detail は、MCP の同じツールと同じ。"""
    with pytest.raises(QataError) as info:
        await tool(await saved(), name, arguments)
    got = await refused(method, url, body)
    assert got[1:] == (info.value.code, info.value.message)


@pytest.mark.anyio
async def test_unreadable_target_is_not_renamed():
    """REST-PATCH-08：読めない手順の PATCH は 500 で、名前を直さない。"""
    engine = open_database(None)
    app = await saved(engine)
    break_stored(engine, "H")
    before = stored_rows(engine)
    response = await send(app, "PATCH", path("H"), {"name": "H2"})
    assert (response.status_code, response.json()["code"]) == (500, "internal_error")
    assert "detail" not in response.json()
    assert stored_rows(engine) == before
    # MCP の rename_procedure は、読めない手順も直せるまま
    await tool(app, "rename_procedure", {"name": "H", "new_name": "H2"})
    assert "H2" in [row[1] for row in stored_rows(engine)]


@pytest.mark.anyio
async def test_unreadable_callee():
    """REST-WCAUSE-11：呼ぶ手順が保存先で読めなければ 500。"""
    engine = open_database(None)
    app = await saved(engine)
    break_stored(engine, "H")
    before = stored_rows(engine)
    body = doc("N", op("call_procedure", name="H"))
    response = await send(app, "POST", BASE_PATH, body)
    assert (response.status_code, response.json()["code"]) == (500, "internal_error")
    assert stored_rows(engine) == before


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("method", "url"),
    [
        pytest.param("POST", BASE_PATH, id="post"),
        pytest.param("PUT", path("W"), id="put"),
        pytest.param("PATCH", path("W"), id="patch"),
        pytest.param("DELETE", path("H"), id="delete"),
    ],
)
async def test_other_sites_are_refused_first(method: str, url: str):
    """GUARD-ORDER-05：ほかのサイトからは、本文やパスを見る前に断る。"""
    headers = {"origin": "http://evil.example", "content-type": "application/json"}
    got = await refused(method, url, content=b"{", headers=headers)
    assert got[:2] == (403, "origin_not_allowed")
