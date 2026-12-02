"""手順のパラメータと渡す値のテストで使う、手順の組み立て。"""

from __future__ import annotations

from typing import Any

from qata_server.operations.key_names import key_names
from qata_server.procedures.definition import parse_procedure
from qata_server.procedures.model import Procedure


def ref(name: str) -> dict[str, str]:
    return {"parameter": name}


def param(name: str, kind: str = "integer") -> dict[str, str]:
    return {"name": name, "type": kind}


def wait(milliseconds: Any) -> dict[str, Any]:
    return {"operation": "wait", "arguments": {"milliseconds": milliseconds}}


def press(key: Any) -> dict[str, Any]:
    return {"operation": "press_key", "arguments": {"key": key}}


def tap(x: Any, y: Any) -> dict[str, Any]:
    return {"operation": "tap_screen", "arguments": {"x": x, "y": y}}


def call(name: str, values: Any = None) -> dict[str, Any]:
    arguments: dict[str, Any] = {"name": name}
    if values is not None:
        arguments["values"] = values
    return {"operation": "call_procedure", "arguments": arguments}


def arguments_of(
    name: str, operations: list[dict[str, Any]], *parameters: dict[str, str]
) -> dict[str, Any]:
    """create_procedure の引数。parameters がなければ、欄を省く。"""
    body: dict[str, Any] = {"name": name, "operations": operations}
    if parameters:
        body["parameters"] = list(parameters)
    return body


def declared(
    name: str, operations: list[dict[str, Any]], *parameters: dict[str, str]
) -> Procedure:
    """ツールと同じ確かめを通した手順。"""
    body = arguments_of(name, operations, *parameters)
    return parse_procedure("create_procedure", body, key_names())
