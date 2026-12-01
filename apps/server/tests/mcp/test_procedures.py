"""手順のツール。MCP のクライアントから、同じプロセスの中で呼ぶ。

図や表は docs/design/procedures.md（PROC）・procedure-run.md（RUN）・
logging.md（LOG-EVENT）。
"""

from __future__ import annotations

import base64
import json
from collections.abc import Callable
from typing import Any

import pytest
from mcp import Client
from mcp.types import CallToolResult, ImageContent, TextContent

from qata_server.errors import Code, QataError
from qata_server.mcp import create_mcp_server
from qata_server.operations.key_names import key_names
from qata_server.procedures.schema import procedure_input_schema

from ..procedures.fakes import CREATE_ARGS, OPS, FakeAgent, make_backend

pytestmark = pytest.mark.anyio

TOOLS = {
    "create_procedure",
    "rename_procedure",
    "list_procedures",
    "get_procedure",
    "update_procedure",
    "delete_procedure",
    "run_procedure",
}


class Session:
    def __init__(self, agent: FakeAgent | None = None) -> None:
        self.agent = agent or FakeAgent()
        self.backend = make_backend(self.agent)

    async def call(self, tool: str, arguments: dict[str, Any] | None = None):
        async with Client(create_mcp_server(self.backend)) as client:
            return await client.call_tool(tool, arguments)


def text_of(result: CallToolResult) -> str:
    assert len(result.content) == 1
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text


async def created(session: Session) -> Session:
    result = await session.call("create_procedure", CREATE_ARGS)
    assert result.is_error is False
    return session


async def test_tools_are_listed():
    """PROC-LIST-01、PROC-LIST-02、PROC-LIST-03、PROC-LIST-04：六つが、三つと並び、形は契約のとおり。"""
    async with Client(create_mcp_server(make_backend())) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert TOOLS | {"take_screenshot", "press_key", "tap_screen"} <= set(tools)
    expected = procedure_input_schema(key_names())
    assert tools["create_procedure"].input_schema == expected
    assert tools["update_procedure"].input_schema == expected
    no_args = tools["take_screenshot"].input_schema
    assert tools["list_procedures"].input_schema == no_args
    by_name = {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
        "additionalProperties": False,
    }
    for name in ("get_procedure", "delete_procedure", "run_procedure"):
        assert tools[name].input_schema == by_name


async def test_descriptions_say_what_the_contract_says():
    """PROC-LIST-05：description に、契約が決めた意味のことを書く。"""
    async with Client(create_mcp_server(make_backend())) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}

    def words(tool: str) -> str:
        return tools[tool].description or ""

    for expected in [
        "名前だけ",
        "rename_procedure",
        "take_screenshot",
        "press_key",
        "tap_screen",
    ]:
        assert expected in words("create_procedure")
    for expected in ["名前は変えない", "置き換える", "説明のない手順"]:
        assert expected in words("update_procedure")
    for expected in ["先頭から順に", "失敗したらそこで止める", "元に戻さない"]:
        assert expected in words("run_procedure")


async def test_create_list_get():
    """PROC-STATE-01、PROC-STATE-04、PROC-STATE-10、PROC-FORM-01、PROC-FORM-02、PROC-FORM-03、PROC-SEQ-01"""
    session = Session()
    result = await session.call("create_procedure", CREATE_ARGS)
    assert result.is_error is False
    assert text_of(result) == "手順 メモ帳に a を入れる を保存した（操作 3 個）"
    listed = await session.call("list_procedures")
    assert json.loads(text_of(listed)) == {
        "procedures": [
            {
                "name": CREATE_ARGS["name"],
                "description": CREATE_ARGS["description"],
                "operation_count": 3,
            }
        ]
    }
    assert "メモ帳" in text_of(listed)  # \u に直さない
    assert text_of(listed).startswith('{\n  "procedures"')
    got = await session.call("get_procedure", {"name": CREATE_ARGS["name"]})
    assert json.loads(text_of(got)) == CREATE_ARGS
    assert list(json.loads(text_of(got))) == ["name", "description", "operations"]


async def test_get_without_description_omits_it():
    """PROC-FORM-04：説明なしで保存したものは、description を出さない。"""
    session = Session()
    await session.call("create_procedure", {"name": "a", "operations": OPS})
    await session.call(
        "create_procedure", {"name": "b", "description": "", "operations": OPS}
    )
    assert "description" not in json.loads(
        text_of(await session.call("get_procedure", {"name": "a"}))
    )
    assert (
        json.loads(text_of(await session.call("get_procedure", {"name": "b"})))[
            "description"
        ]
        == ""
    )
    listed = json.loads(text_of(await session.call("list_procedures")))
    assert [one["description"] for one in listed["procedures"]] == ["", ""]


async def test_empty_list():
    """PROC-STATE-09：一つもなければ空の並び。"""
    result = await Session().call("list_procedures")
    assert json.loads(text_of(result)) == {"procedures": []}


async def test_duplicate_create_keeps_first():
    """PROC-STATE-02、PROC-CAUSE-03、PROC-SEQ-02、PROC-FORM-05"""
    session = await created(Session())
    result = await session.call(
        "create_procedure", {**CREATE_ARGS, "description": "別"}
    )
    assert result.is_error is True
    assert (
        text_of(result)
        == "procedure_already_exists\n手順 メモ帳に a を入れる がもうある"
    )
    got = await session.call("get_procedure", {"name": CREATE_ARGS["name"]})
    assert json.loads(text_of(got))["description"] == CREATE_ARGS["description"]


async def test_invalid_create_is_not_stored():
    """PROC-SEQ-03、PROC-CAUSE-01：引数が誤っていれば保存しない。"""
    session = Session()
    result = await session.call("create_procedure", {"name": "a/b", "operations": OPS})
    assert result.is_error is True
    assert text_of(result).splitlines()[0] == "invalid_arguments"
    assert json.loads(text_of(await session.call("list_procedures"))) == {
        "procedures": []
    }


async def test_update_and_delete():
    """PROC-STATE-06、PROC-STATE-08、PROC-FORM-01"""
    session = await created(Session())
    name = CREATE_ARGS["name"]
    result = await session.call(
        "update_procedure", {"name": name, "operations": OPS[:1]}
    )
    assert text_of(result) == f"手順 {name} を直した（操作 1 個）"
    got = json.loads(text_of(await session.call("get_procedure", {"name": name})))
    assert got == {"name": name, "operations": OPS[:1]}
    result = await session.call("delete_procedure", {"name": name})
    assert text_of(result) == f"手順 {name} を消した"
    assert (await session.call("get_procedure", {"name": name})).is_error is True


@pytest.mark.parametrize(
    "tool", ["get_procedure", "update_procedure", "delete_procedure", "run_procedure"]
)
async def test_missing_name_is_not_found(tool: str):
    """PROC-STATE-03、PROC-STATE-05、PROC-STATE-07、PROC-CAUSE-02、RUN-SEQ-04、RUN-FORM-04"""
    arguments: dict[str, Any] = {"name": "none"}
    if tool == "update_procedure":
        arguments["operations"] = OPS
    result = await Session().call(tool, arguments)
    assert result.is_error is True
    assert text_of(result) == "procedure_not_found\n手順 none がない"


async def test_invalid_name_is_not_found_without_echo():
    """PROC-ARGS-19、PROC-RANGE-07：決まりに合わない名前は、名前を載せない。"""
    result = await Session().call("get_procedure", {"name": "bad\nname"})
    assert text_of(result).splitlines() == [
        "procedure_not_found",
        "その名前の手順はない（名前の決まりに合わない）",
    ]


async def test_name_tools_reject_bad_arguments():
    """PROC-ARGS-16、PROC-ARGS-17、PROC-ARGS-18、PROC-ARGS-20"""
    session = Session()
    for tool, arguments in [
        ("get_procedure", {"name": "a", "x": 1}),
        ("delete_procedure", None),
        ("run_procedure", {"name": 1}),
        ("list_procedures", {"x": 1}),
    ]:
        result = await session.call(tool, arguments)
        assert result.is_error is True
        assert text_of(result).startswith("invalid_arguments\n")


async def test_run_returns_text_then_images():
    """RUN-FORM-01、RUN-FORM-02"""
    session = Session()
    steps = [OPS[2], OPS[1], OPS[2]]
    await session.call("create_procedure", {"name": "p", "operations": steps})
    result = await session.call("run_procedure", {"name": "p"})
    assert result.is_error is False
    first, *images = result.content
    assert isinstance(first, TextContent)
    assert first.text == "手順 p を再生した（操作 3 個）"
    assert all(
        isinstance(image, ImageContent) and image.mime_type == "image/png"
        for image in images
    )
    assert [
        base64.b64decode(i.data) for i in images if isinstance(i, ImageContent)
    ] == [b"png-1", b"png-2"]
    await session.call("create_procedure", {"name": "q", "operations": OPS[:2]})
    only_text = await session.call("run_procedure", {"name": "q"})
    assert text_of(only_text) == "手順 q を再生した（操作 2 個）"


async def test_run_stop_has_one_text_and_no_images():
    """RUN-SEQ-02、RUN-FORM-03：止まったら、画像は入れず、文字一つ。"""
    agent = FakeAgent(fail_at=3, error=QataError(Code.SCREENSHOT_FAILED, "ロック中"))
    session = Session(agent)
    await session.call(
        "create_procedure", {"name": "p", "operations": [OPS[2], OPS[2], OPS[2]]}
    )
    result = await session.call("run_procedure", {"name": "p"})
    assert result.is_error is True
    assert text_of(result) == (
        "procedure_step_failed\n"
        "手順 p の 3 番目の操作（take_screenshot）で止まった：screenshot_failed"
        "\nロック中"
    )


async def test_run_unexpected_error_has_no_detail():
    """RUN-CAUSE-06：説明なし。三行目は付けない。"""
    agent = FakeAgent(fail_at=1, error=RuntimeError("boom"))
    session = Session(agent)
    await session.call("create_procedure", {"name": "p", "operations": OPS})
    result = await session.call("run_procedure", {"name": "p"})
    assert text_of(result).splitlines() == [
        "procedure_step_failed",
        "手順 p の 1 番目の操作（tap_screen）で止まった：internal_error",
    ]


async def test_store_failure_is_internal_error():
    """PROC-CAUSE-04、PROC-CAUSE-05、PROC-CAUSE-06、PROC-SEQ-04、RUN-CAUSE-08"""
    from ..procedures.test_service import BrokenStore

    agent = FakeAgent()
    backend = make_backend(agent, BrokenStore())
    async with Client(create_mcp_server(backend)) as client:
        for tool, arguments in [
            ("create_procedure", CREATE_ARGS),
            ("get_procedure", {"name": "a"}),
            ("list_procedures", None),
            ("run_procedure", {"name": "a"}),
        ]:
            result = await client.call_tool(tool, arguments)
            assert result.is_error is True
            assert text_of(result) == "internal_error"


async def test_logs(log_lines: Callable[[], list[str]]):
    """LOG-EVENT-09、LOG-EVENT-10、LOG-EVENT-11、LOG-EVENT-12、LOG-EVENT-13、LOG-EVENT-14、LOG-EVENT-16"""
    session = Session()
    await session.call("create_procedure", {"name": "p", "operations": OPS})
    await session.call("update_procedure", {"name": "p", "operations": OPS})
    await session.call("run_procedure", {"name": "p"})
    await session.call("delete_procedure", {"name": "p"})
    lines = "\n".join(log_lines())
    assert "手順を保存した operation=create_procedure procedure=p" in lines
    assert "手順を直した operation=update_procedure procedure=p" in lines
    assert "手順を消した operation=delete_procedure procedure=p" in lines
    assert (
        "手順の再生を始める（操作 3 個） operation=run_procedure procedure=p" in lines
    )
    assert "操作を実行する operation=tap_screen procedure=p step=1" in lines
    assert "操作を実行した operation=press_key procedure=p step=2" in lines
    assert "手順の再生が終わった operation=run_procedure procedure=p" in lines


async def test_stop_logs(log_lines: Callable[[], list[str]]):
    """LOG-EVENT-15、LOG-EVENT-17：止まったことと、予期しない例外のスタック。"""
    stopped = Session(FakeAgent(fail_at=1, error=QataError(Code.INPUT_FAILED, "x")))
    await stopped.call("create_procedure", {"name": "p", "operations": OPS})
    await stopped.call("run_procedure", {"name": "p"})
    odd = Session(FakeAgent(fail_at=2, error=RuntimeError("boom")))
    await odd.call("create_procedure", {"name": "p", "operations": OPS})
    await odd.call("run_procedure", {"name": "p"})
    lines = log_lines()
    stop = [line for line in lines if "手順の再生が途中で止まった" in line]
    assert len(stop) == 1
    assert "ERROR" in stop[0]
    assert "step=1" in stop[0]
    assert "code=input_failed" in stop[0]
    unexpected = [line for line in lines if "操作で予期しないエラー" in line]
    assert len(unexpected) == 1
    assert "code=internal_error" in unexpected[0]
    assert "RuntimeError" in unexpected[0]


async def test_rename_tool():
    """PROC-STATE-12〜15、PROC-FORM-01、PROC-CAUSE-02、PROC-CAUSE-03：名前を直すツール。"""
    session = Session()
    await session.call("create_procedure", {"name": "a", "operations": OPS})
    await session.call("create_procedure", {"name": "b", "operations": OPS})
    result = await session.call("rename_procedure", {"name": "a", "new_name": "c"})
    assert result.is_error is False
    assert text_of(result) == "手順 a の名前を c に直した"
    same = await session.call("rename_procedure", {"name": "c", "new_name": "c"})
    assert text_of(same) == "手順 c の名前を c に直した"
    missing = await session.call("rename_procedure", {"name": "a", "new_name": "d"})
    assert text_of(missing) == "procedure_not_found\n手順 a がない"
    taken = await session.call("rename_procedure", {"name": "c", "new_name": "b"})
    assert text_of(taken) == "procedure_already_exists\n手順 b がもうある"
    listed = json.loads(text_of(await session.call("list_procedures")))
    assert [one["name"] for one in listed["procedures"]] == ["b", "c"]


RENAME_CASES = [
    pytest.param(
        {"name": "a", "new_name": "b", "x": 1}, "取らない引数：x", id="PROC-ARGS-21"
    ),
    pytest.param({"name": "a"}, "には引数 new_name が要る", id="PROC-ARGS-22"),
    pytest.param(
        {"name": "a", "new_name": 1}, "new_name は、文字で渡す", id="PROC-ARGS-23"
    ),
    pytest.param(
        {"name": "a", "new_name": "b/c"}, "new_name は、1〜64 文字", id="PROC-ARGS-24"
    ),
]


@pytest.mark.parametrize(("arguments", "message"), RENAME_CASES)
async def test_rename_bad_arguments(arguments: dict[str, Any], message: str):
    """PROC-ARGS-21〜24：名前を直す引数の誤りは、何も変えずに invalid_arguments。"""
    session = await created(Session())
    result = await session.call("rename_procedure", arguments)
    assert result.is_error is True
    assert text_of(result).splitlines()[0] == "invalid_arguments"
    assert message in text_of(result)


async def test_rename_log(log_lines: Callable[[], list[str]]):
    """LOG-EVENT-18：名前を直したことをログに出す。"""
    session = Session()
    await session.call("create_procedure", {"name": "a", "operations": OPS})
    await session.call("rename_procedure", {"name": "a", "new_name": "b"})
    lines = "\n".join(log_lines())
    assert "手順の名前を直した operation=rename_procedure procedure=b" in lines
