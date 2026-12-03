"""位置の表のツールの inputSchema（契約の mcp.md）。

図や表は docs/design/position-tables.md の PTBL-LIST-01。
"""

from __future__ import annotations

from typing import Any

from ..names import NAME_SCHEMA
from .arguments import PATH
from .model import CONFIGURATION, ELEMENT, SCREEN_STATE, VERSION

IMPORT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {PATH: {"type": "string", "minLength": 1}},
    "required": [PATH],
    "additionalProperties": False,
}

LOOK_UP_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        CONFIGURATION: dict(NAME_SCHEMA),
        SCREEN_STATE: dict(NAME_SCHEMA),
        ELEMENT: dict(NAME_SCHEMA),
        VERSION: {"type": "integer", "minimum": 1},
    },
    "required": [CONFIGURATION, SCREEN_STATE, ELEMENT],
    "additionalProperties": False,
}
