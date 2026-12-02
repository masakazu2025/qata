"""パラメータと渡す値の形が、契約（procedure.schema.json と mcp.md）とそろっているか。

図や表は docs/design/procedure-values.md。
"""

from __future__ import annotations

import json
import re
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from jsonschema.protocols import Validator

from qata_server.errors import Code
from qata_server.procedures.value_schema import RUN_SCHEMA

from .conftest import CONTRACTS
from .procedures.values_fakes import arguments_of, call, param, press, ref, tap, wait
from .test_contract_procedures import accepted, contract_schema, load

P = (param("n"), param("s", "string"))


def mcp_contract() -> str:
    return (CONTRACTS / "qata-server" / "mcp.md").read_text(encoding="utf-8")


def test_run_schema_matches_contract():
    """VAL-LIST-02：run_procedure の inputSchema は、mcp.md の形。"""
    section = mcp_contract().split("#### `run_procedure`", 1)[1]
    found = re.search(r"`inputSchema` は `(\{.*?\})`。?\n", section)
    assert found is not None
    name = load("procedure.schema.json")["$defs"]["parameterName"]
    # mcp.md は、パラメータの名前の形を写さず、置き場所の印を入れている
    text = re.sub(r"<[^<>]*parameterName[^<>]*>", json.dumps(name), found.group(1))
    assert json.loads(text) == RUN_SCHEMA


def test_values_mismatch_code_is_in_the_contract():
    """VAL-CAUSE-03：契約の code の表にあり、返せる。"""
    assert re.search(r"^\| `procedure_values_mismatch` \|", mcp_contract(), re.M)
    assert Code.PROCEDURE_VALUES_MISMATCH == "procedure_values_mismatch"


# 形（スキーマ）で書ける範囲の、受け付ける・受け付けないの例
VARIANTS: list[tuple[str, dict[str, Any]]] = [
    ("参照", arguments_of("p", [wait(ref("n")), press(ref("s"))], *P)),
    ("位置の参照", arguments_of("p", [tap(ref("n"), 1)], *P)),
    ("渡す値", arguments_of("p", [call("w", {"a": ref("n"), "b": "x", "c": 1})], *P)),
    ("値が長い", arguments_of("p", [call("w", {"a": "x" * 501})])),
    ("値のキー", arguments_of("p", [call("w", {"A": 1})])),
    ("値が真偽", arguments_of("p", [call("w", {"a": True})])),
    ("参照に余計な欄", arguments_of("p", [wait({"parameter": "n", "x": 1})], *P)),
    (
        "パラメータが 21 個",
        arguments_of("p", [wait(1)], *[param(f"p{n}") for n in range(21)]),
    ),
    ("パラメータの種類", arguments_of("p", [wait(1)], param("a", "number"))),
    ("パラメータの名前", arguments_of("p", [wait(1)], param("A"))),
    ("パラメータが空", {"name": "p", "parameters": [], "operations": [wait(1)]}),
    (
        "撮影に参照",
        arguments_of(
            "p", [{"operation": "take_screenshot", "arguments": {"a": ref("n")}}], *P
        ),
    ),
    (
        "呼ぶ名前に参照",
        arguments_of(
            "p", [{"operation": "call_procedure", "arguments": {"name": ref("s")}}], *P
        ),
    ),
]


@pytest.mark.parametrize(("label", "args"), VARIANTS)
def test_same_verdict_as_the_contract_schema(label: str, args: dict[str, Any]):
    """VAL-LIST-01：形で書ける範囲は、契約の JSON Schema と受け付けるかが同じ。"""
    validator: Validator = Draft202012Validator(contract_schema())
    verdict = not list(validator.iter_errors(args))  # pyright: ignore[reportUnknownMemberType]
    assert accepted(args) is verdict, label
