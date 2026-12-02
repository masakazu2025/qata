"""パラメータ・参照・渡す値の inputSchema。

図や表は docs/design/procedure-values.md の VAL-LIST。
形は契約の procedure.schema.json の $defs・parameters と、mcp.md の run_procedure で、
テスト（tests/test_contract_values.py）で突き合わせる。
"""

from __future__ import annotations

from typing import Any

from .parameters import (
    MAX_PARAMETER_DESCRIPTION_CHARS,
    MAX_PARAMETERS,
    PARAMETER_NAME_PATTERN,
    PARAMETER_TYPES,
)
from .references import PARAMETER, VALUES
from .values import MAX_VALUE_CHARS

# パラメータの名前・参照・渡す値の形（契約の $defs）
PARAMETER_NAME_SCHEMA: dict[str, Any] = {
    "type": "string",
    "pattern": PARAMETER_NAME_PATTERN,
}
REFERENCE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {PARAMETER: PARAMETER_NAME_SCHEMA},
    "required": [PARAMETER],
    "additionalProperties": False,
}
# run_procedure の values の値。call_procedure の values は、参照も書ける
LITERAL_SCHEMAS: list[dict[str, Any]] = [
    {"type": "string", "maxLength": MAX_VALUE_CHARS},
    {"type": "integer"},
]


def values_schema(*values: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "propertyNames": PARAMETER_NAME_SCHEMA,
        "additionalProperties": {"oneOf": list(values)},
    }


# run_procedure の inputSchema（契約の mcp.md）
RUN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        VALUES: values_schema(*LITERAL_SCHEMAS),
    },
    "required": ["name"],
    "additionalProperties": False,
}

PARAMETERS_SCHEMA: dict[str, Any] = {
    "type": "array",
    "minItems": 1,
    "maxItems": MAX_PARAMETERS,
    "items": {
        "type": "object",
        "properties": {
            "name": PARAMETER_NAME_SCHEMA,
            "type": {"enum": list(PARAMETER_TYPES)},
            "description": {
                "type": "string",
                "maxLength": MAX_PARAMETER_DESCRIPTION_CHARS,
            },
        },
        "required": ["name", "type"],
        "additionalProperties": False,
    },
}


def or_reference(schema: dict[str, Any]) -> dict[str, Any]:
    return {"oneOf": [schema, REFERENCE_SCHEMA]}
