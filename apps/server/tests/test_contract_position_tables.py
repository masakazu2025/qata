"""位置の表の契約（position-table.schema.json と mcp.md）とそろっているか。

図や表は docs/design/position-tables.md（PTBL-LIST・PTBL-CHECK）。
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any, cast

import pytest
from jsonschema import Draft202012Validator
from jsonschema.protocols import Validator
from referencing import Registry, Resource

from qata_server.errors import Code, QataError
from qata_server.mcp.tools import load_tools
from qata_server.operations.key_names import key_names
from qata_server.translation.check import parse_table

from .conftest import CONTRACTS
from .translation.fakes import as_text, example

TOOLS = ("import_position_table", "list_position_tables", "look_up_position_table")
CODES = (
    "position_table_file_unreadable",
    "invalid_position_table",
    "position_table_not_found",
    "screen_state_not_found",
    "element_not_found",
)


def load(name: str) -> dict[str, Any]:
    text = (CONTRACTS / "schemas" / name).read_text(encoding="utf-8")
    return cast("dict[str, Any]", json.loads(text))


def mcp_contract() -> str:
    return (CONTRACTS / "qata-server" / "mcp.md").read_text(encoding="utf-8")


def schema_in_section(tool: str) -> str:
    section = mcp_contract().split(f"#### `{tool}`", 1)[1]
    return re.split(r"\n#{2,4} ", section, maxsplit=1)[0]


def test_input_schemas_match_the_contract():
    """PTBL-LIST-01：三つの inputSchema は、契約の mcp.md のとおり。"""
    tools = {name: entry.describe() for name, entry in load_tools().items()}
    name = load("position-table.schema.json")["$defs"]["name"]
    written = re.findall(r"`(\{\"type\": \"object\".*?\})`", mcp_contract())
    assert written
    import_text = re.findall(r"`(\{.*\})`", schema_in_section(TOOLS[0]))
    assert json.loads(import_text[0]) == tools[TOOLS[0]].input_schema
    assert tools[TOOLS[1]].input_schema == tools["take_screenshot"].input_schema
    look_up = re.findall(r"`(\{\"type\".*\})`", schema_in_section(TOOLS[2]))[0]
    opened = look_up.replace("<名前の形>", json.dumps(name))
    assert json.loads(opened) == tools[TOOLS[2]].input_schema


def test_existing_tools_are_unchanged():
    """PTBL-LIST-02：今あるツールは残り、増えるのは三つだけ。"""
    before = {
        "take_screenshot",
        "press_key",
        "tap_screen",
        "create_procedure",
        "list_procedures",
        "get_procedure",
        "update_procedure",
        "rename_procedure",
        "delete_procedure",
        "run_procedure",
    }
    assert set(load_tools()) == before | set(TOOLS)


def test_codes_are_in_the_contract():
    """PTBL-FORM-05：足した五つの code は、契約の表にある。"""
    for code in CODES:
        assert re.search(rf"^\| `{code}` \|", mcp_contract(), re.M)
        assert code in {str(c) for c in Code}


def validator() -> Validator:
    names = (
        "position-table.schema.json",
        "screen-position.schema.json",
        "key-name.schema.json",
    )
    schemas = [load(name) for name in names]
    resources: list[tuple[str, Resource[Any]]] = [
        (s["$id"], Resource[Any].from_contents(s)) for s in schemas
    ]
    registry = Registry[Any]().with_resources(resources)
    return Draft202012Validator(schemas[0], registry=registry)


def element(d: dict[str, Any]) -> dict[str, Any]:
    return d["screen_states"][0]["elements"][0]


def rename_element(name: str) -> Callable[[dict[str, Any]], object]:
    return lambda d: element(d).update(name=name)


CHANGES: list[Callable[[dict[str, Any]], object]] = [
    lambda d: None,
    lambda d: d.pop("configuration"),
    lambda d: d.pop("description"),
    lambda d: d.pop("screen_states"),
    lambda d: d.update(extra=1),
    lambda d: d.update(description=1),
    lambda d: d.update(description="a" * 500),
    lambda d: d.update(description="a" * 501),
    lambda d: d.update(screen_states=[]),
    lambda d: d["screen_states"][0].update(elements=[]),
    lambda d: d["screen_states"][0].update(extra=1),
    lambda d: d["screen_states"][0].pop("name"),
    lambda d: element(d).update(extra=1),
    lambda d: element(d).pop("name"),
    lambda d: element(d).pop("key"),
    lambda d: element(d).pop("position"),
    lambda d: element(d).update(key="Nope"),
    lambda d: element(d).update(position={"x": 1}),
    lambda d: element(d).update(position={"x": 1, "y": 1, "z": 1}),
    lambda d: element(d).update(position={"x": 1.0, "y": 0}),
    lambda d: element(d).update(position={"x": 1.5, "y": 0}),
    lambda d: element(d).update(position={"x": -1, "y": 0}),
    lambda d: element(d).update(position={"x": True, "y": 0}),
    *(
        rename_element(name)
        for name in ["", "a b", " a", "a ", "a/b", "a\nb", "あ" * 64, "あ" * 65]
    ),
    lambda d: d.update(configuration="a/b"),
]


@pytest.mark.parametrize("change", CHANGES)
def test_same_verdict_as_the_contract_schema(
    change: Callable[[dict[str, Any]], object],
):
    """PTBL-CHECK-19：契約の JSON Schema と、受け付けるかどうかが同じ。"""
    document = example()
    change(document)
    expected = not list(validator().iter_errors(document))  # pyright: ignore[reportUnknownMemberType]  jsonschema の型が中身を持たない
    try:
        parse_table(as_text(document), key_names())
    except QataError:
        accepted = False
    else:
        accepted = True
    assert accepted is expected
