"""手順のツールの inputSchema。図や表は docs/design/procedures.md の PROC-LIST。

契約の procedure.schema.json の $ref（キーの名前・画面の位置・$defs）を
開いた、一つの形。
形はコードに持ち、テスト（tests/test_contract.py）で、契約のファイルを開いた形と突き合わせる。
キーの名前の一覧だけは、契約を起動のときに読んだもの（docs/adr/0012）を受ける。
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

from ..operations.model import (
    KEY,
    MAX_WAIT_MILLISECONDS,
    MILLISECONDS,
    MIN_WAIT_MILLISECONDS,
    PRESS_KEY,
    TAKE_SCREENSHOT,
    TAP_SCREEN,
    WAIT,
    X,
    Y,
)
from .model import CALL_PROCEDURE
from .references import VALUES
from .value_schema import (
    LITERAL_SCHEMAS,
    PARAMETERS_SCHEMA,
    REFERENCE_SCHEMA,
    or_reference,
    values_schema,
)

NAME_PATTERN = (
    r"^[^\u0000-\u001f\u007f/\s]([^\u0000-\u001f\u007f/]*[^\u0000-\u001f\u007f/\s])?$"
)


# 引数なし。take_screenshot・list_procedures と、手順の中の take_screenshot の arguments
NO_ARGUMENTS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {},
    "additionalProperties": False,
}


# 手順の名前の形（契約の procedure.schema.json の name と同じ）
NAME_SCHEMA: dict[str, Any] = {
    "type": "string",
    "minLength": 1,
    "maxLength": 64,
    "pattern": NAME_PATTERN,
}

# rename_procedure の inputSchema（契約の mcp.md）
RENAME_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"name": {"type": "string"}, "new_name": dict(NAME_SCHEMA)},
    "required": ["name", "new_name"],
    "additionalProperties": False,
}


def operation_schemas(key_names: Collection[str]) -> list[dict[str, Any]]:
    """手順に書ける操作の形。操作を足すときは、契約の oneOf と一緒にここへ足す。"""
    key_arguments: dict[str, Any] = {
        "type": "object",
        "properties": {KEY: or_reference({"type": "string", "enum": list(key_names)})},
        "required": [KEY],
        "additionalProperties": False,
    }
    position_arguments: dict[str, Any] = {
        "type": "object",
        "properties": {
            X: or_reference({"type": "integer", "minimum": 0}),
            Y: or_reference({"type": "integer", "minimum": 0}),
        },
        "required": [X, Y],
        "additionalProperties": False,
    }
    wait_arguments: dict[str, Any] = {
        "type": "object",
        "properties": {
            MILLISECONDS: or_reference(
                {
                    "type": "integer",
                    "minimum": MIN_WAIT_MILLISECONDS,
                    "maximum": MAX_WAIT_MILLISECONDS,
                }
            )
        },
        "required": [MILLISECONDS],
        "additionalProperties": False,
    }
    call_arguments: dict[str, Any] = {
        "type": "object",
        "properties": {
            "name": dict(NAME_SCHEMA),
            VALUES: values_schema(*LITERAL_SCHEMAS, REFERENCE_SCHEMA),
        },
        "required": ["name"],
        "additionalProperties": False,
    }
    return [
        _operation(TAKE_SCREENSHOT, NO_ARGUMENTS_SCHEMA),
        _operation(PRESS_KEY, key_arguments),
        _operation(TAP_SCREEN, position_arguments),
        _operation(WAIT, wait_arguments),
        _operation(CALL_PROCEDURE, call_arguments),
    ]


def _operation(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {"operation": {"const": name}, "arguments": arguments},
        "required": ["operation", "arguments"],
        "additionalProperties": False,
    }


def procedure_input_schema(key_names: Collection[str]) -> dict[str, Any]:
    """create_procedure・update_procedure の inputSchema。"""
    return {
        "type": "object",
        "properties": {
            "name": dict(NAME_SCHEMA),
            "description": {"type": "string", "maxLength": 500},
            "parameters": PARAMETERS_SCHEMA,
            "operations": {
                "type": "array",
                "minItems": 1,
                "maxItems": 100,
                "items": {"oneOf": operation_schemas(key_names)},
            },
        },
        "required": ["name", "operations"],
        "additionalProperties": False,
    }


NAME_ONLY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"name": {"type": "string"}},
    "required": ["name"],
    "additionalProperties": False,
}
