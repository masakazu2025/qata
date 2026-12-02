"""手順の契約（procedure.schema.json と mcp.md）とそろっているか。

図や表は docs/design/procedures.md（PROC-LIST・PROC-ARGS）。
"""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Callable
from typing import Any, cast

import pytest
from jsonschema import Draft202012Validator
from jsonschema.protocols import Validator

from qata_server.errors import Code, QataError
from qata_server.mcp.tools.procedures import (
    create_tool,
    update_tool,
)
from qata_server.operations.key_names import key_names
from qata_server.procedures.definition import parse_procedure
from qata_server.procedures.model import is_valid_name
from qata_server.procedures.schema import RENAME_SCHEMA

from .conftest import CONTRACTS
from .procedures.fakes import CREATE_ARGS, OPS

# $defs は、$ref を開いた後は要らない
NOTES = ("$schema", "$id", "title", "description", "$defs")


def load(name: str) -> dict[str, Any]:
    text = (CONTRACTS / "schemas" / name).read_text(encoding="utf-8")
    return cast("dict[str, Any]", json.loads(text))


def opened(schema: Any) -> Any:
    """$ref を開いて一つの形にする（契約の読み方）。説明の欄は除く。"""
    if isinstance(schema, list):
        return [opened(item) for item in schema]  # pyright: ignore[reportUnknownVariableType]
    if not isinstance(schema, dict):
        return schema
    node = cast("dict[str, Any]", schema)
    if "$ref" in node:
        ref: str = node["$ref"]
        # 「ファイル#/道」の形。ファイルがなければ procedure.schema.json の中
        file, _, pointer = ref.partition("#")
        target: Any = load(file or "procedure.schema.json")
        for part in pointer.split("/")[1:]:
            target = target[part]
        return opened(target)
    result: dict[str, Any] = {}
    for key, value in node.items():
        if key in NOTES:
            continue
        if key == "properties":
            # 欄の名前（description など）は、説明の欄ではない
            fields = cast("dict[str, Any]", value)
            result[key] = {name: opened(one) for name, one in fields.items()}
        else:
            result[key] = opened(value)
    return result


def contract_schema() -> dict[str, Any]:
    return opened(load("procedure.schema.json"))


def test_tool_schema_is_the_opened_contract():
    """PROC-LIST-02：create・update の inputSchema は、契約の $ref を開いた形。"""
    expected = contract_schema()
    assert create_tool().input_schema == expected
    assert update_tool().input_schema == expected
    # 契約のキーの名前の enum が入っている
    key = expected["properties"]["operations"]["items"]["oneOf"][1]
    literal = key["properties"]["arguments"]["properties"]["key"]["oneOf"][0]
    assert literal["enum"] == list(key_names())


def test_contract_text_names_the_tools():
    """PROC-LIST-01：契約の mcp.md に、六つのツールの節がある。"""
    text = (CONTRACTS / "qata-server" / "mcp.md").read_text(encoding="utf-8")
    for name in [
        "create_procedure",
        "list_procedures",
        "get_procedure",
        "update_procedure",
        "rename_procedure",
        "delete_procedure",
        "run_procedure",
    ]:
        assert f"#### `{name}`" in text
    for code in (
        "procedure_not_found",
        "procedure_already_exists",
        "procedure_step_failed",
    ):
        assert re.search(rf"^\| `{code}` \|", text, re.M)
        assert code in {str(c) for c in Code}


def accepted(args: dict[str, Any]) -> bool:
    try:
        parse_procedure("create_procedure", args, key_names())
    except QataError:
        return False
    return True


def variants() -> list[tuple[str, dict[str, Any]]]:
    base = copy.deepcopy(CREATE_ARGS)
    out: list[tuple[str, dict[str, Any]]] = [("正しい", base)]

    def change(label: str, edit: Callable[[dict[str, Any]], object]) -> None:
        args = copy.deepcopy(CREATE_ARGS)
        edit(args)
        out.append((label, args))

    change("名前なし", lambda a: a.pop("name"))
    change("操作なし", lambda a: a.pop("operations"))
    change("説明なし", lambda a: a.pop("description"))
    change("説明が数", lambda a: a.update(description=1))
    change("説明が長い", lambda a: a.update(description="あ" * 501))
    change("説明が 500", lambda a: a.update(description="あ" * 500))
    change("操作が空", lambda a: a.update(operations=[]))
    change("操作が 100", lambda a: a.update(operations=[OPS[2]] * 100))
    change("操作が 101", lambda a: a.update(operations=[OPS[2]] * 101))
    change("余計な欄", lambda a: a.update(extra=1))
    change("操作の余計な欄", lambda a: a["operations"][0].update(extra=1))
    change("知らない操作", lambda a: a["operations"][0].update(operation="click"))
    change(
        "キーが一覧にない", lambda a: a["operations"][1]["arguments"].update(key="Nope")
    )
    change("x が負", lambda a: a["operations"][0]["arguments"].update(x=-1))
    change("x が小数", lambda a: a["operations"][0]["arguments"].update(x=1.5))
    change("x が 1.0", lambda a: a["operations"][0]["arguments"].update(x=1.0))
    change("x が真偽", lambda a: a["operations"][0]["arguments"].update(x=True))
    change("撮影に引数", lambda a: a["operations"][2].update(arguments={"a": 1}))
    for name in ["", "a", "a b", " a", "a ", "a/b", "a\nb", "あ" * 64, "あ" * 65]:
        change(f"名前 {name!r}", lambda a, n=name: a.update(name=n))
    return out


@pytest.mark.parametrize(("label", "args"), variants())
def test_same_verdict_as_the_contract_schema(label: str, args: dict[str, Any]):
    """PROC-ARGS-15：契約の JSON Schema と、受け付けるかどうかが同じ。"""
    validator: Validator = Draft202012Validator(contract_schema())
    verdict = not list(validator.iter_errors(args))  # pyright: ignore[reportUnknownMemberType]
    assert accepted(args) is verdict, label


def test_name_rule_agrees_with_schema_pattern():
    """PROC-RANGE-02：名前の決まりは、契約の pattern と同じ（空白の範囲まで）。"""
    pattern = re.compile(contract_schema()["properties"]["name"]["pattern"])
    for code in [0x20, 0x09, 0xA0, 0x2003, 0x3000, 0xFEFF, 0x85, 0x7F, 0x2F]:
        for name in [chr(code) + "a", "a" + chr(code), "a" + chr(code) + "b"]:
            # Python の re は、U+FEFF と U+0085 の扱いが ECMAScript と違うので、
            # 違いが出るのはこの二つだけ
            if code in (0xFEFF, 0x85):
                continue
            assert is_valid_name(name) is (pattern.search(name) is not None), hex(code)


def test_rename_schema_matches_contract():
    """PROC-LIST-06：rename_procedure の inputSchema は、契約の mcp.md のとおり。"""
    text = (CONTRACTS / "qata-server" / "mcp.md").read_text(encoding="utf-8")
    assert "#### `rename_procedure`" in text
    name = contract_schema()["properties"]["name"]
    assert {
        "type": "object",
        "properties": {"name": {"type": "string"}, "new_name": name},
        "required": ["name", "new_name"],
        "additionalProperties": False,
    } == RENAME_SCHEMA
