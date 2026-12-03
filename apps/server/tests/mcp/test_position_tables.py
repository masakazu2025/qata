"""位置の表のツールを、MCP のクライアントから呼ぶ。

図や表は docs/design/position-tables.md（PTBL）。
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from mcp import Client
from mcp.types import CallToolResult, TextContent
from sqlalchemy import text

from qata_server.db import open_database
from qata_server.mcp import create_mcp_server

from ..translation.fakes import Files, example, make_tables_backend

pytestmark = pytest.mark.anyio

IMPORT = "import_position_table"
LIST = "list_position_tables"
LOOK_UP = "look_up_position_table"
BASE: dict[str, Any] = {
    "configuration": "sample-config-a",
    "screen_state": "menu",
    "element": "ok",
}


class Session:
    def __init__(self, folder: Path) -> None:
        self.files = Files(folder)
        self.engine = open_database(None)
        self.backend, self.agent = make_tables_backend(self.files, self.engine)

    async def call(
        self, tool: str, arguments: dict[str, Any] | None = None
    ) -> CallToolResult:
        async with Client(create_mcp_server(self.backend)) as client:
            return await client.call_tool(tool, arguments)

    async def put_and_import(self, name: str, document: object) -> CallToolResult:
        return await self.call(IMPORT, {"path": self.files.put(name, document)})

    async def listed(self) -> Any:
        return json.loads(body(await self.call(LIST)))

    async def look_up(self, **changes: Any) -> CallToolResult:
        return await self.call(LOOK_UP, BASE | changes)


def body(result: CallToolResult) -> str:
    assert len(result.content) == 1
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text


def code(result: CallToolResult) -> str:
    assert result.is_error is True
    return body(result).split("\n")[0]


@pytest.fixture
def session(tmp_path: Path) -> Session:
    return Session(tmp_path)


async def test_nothing_imported(session: Session):
    """PTBL-FORM-03、PTBL-FIND-01：読み込む前は空の一覧で、引けない。"""
    assert await session.listed() == {"position_tables": []}
    result = await session.look_up()
    assert body(result) == (
        "position_table_not_found\n構成 sample-config-a の位置の表がない"
    )
    versioned = await session.look_up(version=1)
    assert "構成 sample-config-a の版 1 の位置の表がない" in body(versioned)


async def test_import_message_and_list(session: Session):
    """PTBL-FORM-01、PTBL-FORM-02：読み込んだ文と、構成ごとの版の一覧。"""
    first = await session.put_and_import("a.json", example())
    assert first.is_error is False
    assert body(first) == (
        "位置の表 sample-config-a の版 1 を読み込んだ（画面の状態 2 個、UI 要素 3 個）"
    )
    other = example()
    other.pop("description")
    other["configuration"] = "Z"  # コードポイントの順では、小文字より前
    other["screen_states"] = [
        {"name": "menu", "elements": [{"name": "ok", "key": "F1"}]}
    ]
    await session.put_and_import("b.json", other)
    await session.put_and_import("a.json", example())
    description = example()["description"]
    a = {"description": description, "screen_state_count": 2, "element_count": 3}
    assert await session.listed() == {
        "position_tables": [
            {
                "configuration": "Z",
                "versions": [
                    {
                        "version": 1,
                        "description": "",
                        "screen_state_count": 1,
                        "element_count": 1,
                    }
                ],
            },
            {
                "configuration": "sample-config-a",
                "versions": [{"version": 1} | a, {"version": 2} | a],
            },
        ]
    }


@pytest.mark.parametrize(
    ("changes", "found"),
    [
        pytest.param(
            {},
            {"position": {"x": 100, "y": 200}, "key": "Enter"},
            id="PTBL-FIND-05",
        ),
        pytest.param(
            {"screen_state": "input"},
            {"position": {"x": 300, "y": 400}},
            id="PTBL-FIND-06",
        ),
        pytest.param({"element": "cancel"}, {"key": "Escape"}, id="PTBL-FIND-07"),
    ],
)
async def test_found(session: Session, changes: dict[str, Any], found: dict[str, Any]):
    """PTBL-FORM-04：書いた欄だけを、決まった順で返す。"""
    await session.put_and_import("a.json", example())
    result = await session.look_up(**changes)
    assert result.is_error is False
    asked = BASE | changes
    expected = {
        "configuration": asked["configuration"],
        "version": 1,
        "screen_state": asked["screen_state"],
        "element": asked["element"],
    } | found
    assert list(json.loads(body(result)).items()) == list(expected.items())


async def test_latest_and_chosen_version(session: Session):
    """PTBL-FIND-08、PTBL-FIND-09：省けば一番新しい版、指せばその版。"""
    await session.put_and_import("a.json", example())
    newer = example()
    newer["screen_states"][0]["elements"][0]["position"] = {"x": 110, "y": 210}
    await session.put_and_import("a2.json", newer)
    latest = json.loads(body(await session.look_up()))
    assert (latest["version"], latest["position"]["x"]) == (2, 110)
    old = json.loads(body(await session.look_up(version=1)))
    assert (old["version"], old["position"]["x"]) == (1, 100)


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        pytest.param(
            {"configuration": "no-such-config"},
            "position_table_not_found\n構成 no-such-config の位置の表がない",
            id="PTBL-FIND-01",
        ),
        pytest.param(
            {"version": 3, "screen_state": "no-such-screen"},
            "position_table_not_found\n構成 sample-config-a の版 3 の位置の表がない",
            id="PTBL-FIND-02",
        ),
        pytest.param(
            {"version": 10**30},
            f"position_table_not_found\n構成 sample-config-a の版 {10**30} "
            "の位置の表がない",
            id="PTBL-RANGE-06",
        ),
        pytest.param(
            {"screen_state": "no-such-screen", "element": "no-such-element"},
            "screen_state_not_found\n構成 sample-config-a の版 1 に、"
            "画面の状態 no-such-screen がない",
            id="PTBL-FIND-03",
        ),
        pytest.param(
            {"screen_state": "input", "element": "cancel"},
            "element_not_found\n構成 sample-config-a の版 1 の画面の状態 input に、"
            "UI 要素 cancel がない",
            id="PTBL-FIND-04",
        ),
        pytest.param(
            {"element": "OK"},
            "element_not_found\n構成 sample-config-a の版 1 の画面の状態 menu に、"
            "UI 要素 OK がない",
            id="PTBL-FIND-10-case",
        ),
        pytest.param(
            {"configuration": "SAMPLE-CONFIG-A"},
            "position_table_not_found\n構成 SAMPLE-CONFIG-A の位置の表がない",
            id="PTBL-FIND-10-configuration",
        ),
    ],
)
async def test_not_found(session: Session, changes: dict[str, Any], expected: str):
    """PTBL-CAUSE-10、PTBL-FORM-05：当たったところまでを書く。"""
    await session.put_and_import("a.json", example())
    result = await session.look_up(**changes)
    assert result.is_error is True
    assert body(result) == expected


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        pytest.param({"path": ""}, "invalid_arguments", id="PTBL-ORDER-01-empty"),
        pytest.param(
            {"path": "local\\a.json"}, "invalid_arguments", id="PTBL-ORDER-01-relative"
        ),
        pytest.param(
            {"path": "C:\\a.json", "x": 1}, "invalid_arguments", id="PTBL-CAUSE-01"
        ),
    ],
)
async def test_bad_arguments_do_not_read(
    session: Session, arguments: dict[str, Any], expected: str
):
    """引数で断ったら、ファイルを読まない。"""
    assert code(await session.call(IMPORT, arguments)) == expected
    assert session.files.read == []


async def test_list_takes_no_arguments(session: Session):
    """PTBL-ARGS-06：一覧は引数を取らない。"""
    result = await session.call(LIST, {"configuration": "a"})
    assert code(result) == "invalid_arguments"


async def test_file_then_form(session: Session):
    """PTBL-ORDER-02：読めないファイルは、形の誤りより先に断る。"""
    broken = "{ これは JSON でない".encode("shift_jis")
    result = await session.put_and_import("a.json", broken)
    assert code(result) == "position_table_file_unreadable"
    result = await session.put_and_import("a.json", b"{ not json")
    assert code(result) == "invalid_position_table"
    assert await session.listed() == {"position_tables": []}


def break_table(session: Session, name: str) -> None:
    with session.engine.begin() as connection:
        connection.execute(text(f"drop table {name}"))


async def test_save_failure_is_internal_error(
    session: Session, log_lines: Callable[[], list[str]]
):
    """PTBL-ORDER-04、PTBL-CAUSE-09、PTBL-LOG-03：説明なし。ログに中身を出さない。"""
    break_table(session, "position_table_elements")
    result = await session.put_and_import("a.json", example())
    assert body(result) == "internal_error"
    assert await session.listed() == {"position_tables": []}  # 版の行も残らない
    logged = "\n".join(log_lines())
    assert "position_table_elements" in logged  # 原因は追える
    for content in ("sample-config-a", "見本の構成", "cancel", "Escape", "a.json"):
        assert content not in logged


async def test_unexpected_error(session: Session, monkeypatch: pytest.MonkeyPatch):
    """PTBL-CAUSE-11：ほかの例外は、説明なしの internal_error。"""

    async def fail() -> None:
        raise RuntimeError("inside")

    monkeypatch.setattr(session.backend.position_tables, "list", fail)
    assert body(await session.call(LIST)) == "internal_error"


async def test_logs(session: Session, log_lines: Callable[[], list[str]]):
    """PTBL-LOG-01、PTBL-LOG-02、PTBL-LOG-03：読み込んだことと、断った code。"""
    await session.put_and_import("a.json", example())
    loaded = [line for line in log_lines() if "位置の表を読み込んだ" in line]
    assert len(loaded) == 1
    assert (
        "（構成 sample-config-a の版 1） operation=import_position_table" in loaded[0]
    )
    before = len(log_lines())
    broken = example()
    broken["configuration"] = "secret-config"
    broken["screen_states"][0]["elements"][0]["key"] = "SecretKey"
    refused = await session.put_and_import("secret.json", broken)
    missing = await session.call(IMPORT, {"path": "C:\\sample\\secret-none.json"})
    not_found = await session.look_up(element="secret-element")
    for result in (refused, missing):
        assert "secret" not in body(result).lower()
    assert code(not_found) == "element_not_found"
    later = "\n".join(log_lines()[before:])
    for logged in (
        "operation=import_position_table code=invalid_position_table",
        "operation=import_position_table code=position_table_file_unreadable",
        "operation=look_up_position_table code=element_not_found",
    ):
        assert logged in later
    for content in ("secret", "SecretKey", "C:\\", ".json", "構成"):
        assert content not in later
    everything = "\n".join(log_lines())
    for content in ("C:\\", "a.json", "見本の構成", "cancel", "Escape"):
        assert content not in everything


async def test_not_refused_during_playback(session: Session):
    """PTBL-BUSY-01：再生中でも、三つのツールは断らない。qata-agent も呼ばない。"""
    path = session.files.put("a.json", example())
    with session.backend.procedures.playback.begin("L"):
        results = [
            await session.call(IMPORT, {"path": path}),
            await session.call(LIST),
            await session.look_up(),
        ]
        assert code(await session.call("take_screenshot")) == "procedure_running"
    assert [result.is_error for result in results] == [False, False, False]
    assert session.agent.calls == []
