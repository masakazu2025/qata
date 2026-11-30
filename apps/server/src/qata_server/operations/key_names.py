"""受け付けるキーの名前の一覧を、契約のファイルから読む。

一覧は contracts/schemas/key-name.schema.json の enum だけを正とし、写さない
（docs/adr/0012-key-names-from-contract.md）。
図や表は docs/design/press-key.md の KEY-CAUSE-05。
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any, cast

# エラーの文に出す名前。ローカルの絶対パスは出さない
KEY_NAME_SCHEMA_NAME = "contracts/schemas/key-name.schema.json"
# key_names.py -> operations -> qata_server -> src -> server -> apps -> ルート
KEY_NAME_SCHEMA = Path(__file__).resolve().parents[5] / KEY_NAME_SCHEMA_NAME


class KeyNamesError(Exception):
    """キーの名前の一覧を読めない。文は理由だけで、ファイルの中身は入れない。"""


def load_key_names(path: Path) -> tuple[str, ...]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise KeyNamesError("ファイルがない、または読めない") from exc
    try:
        schema: object = json.loads(text)
    except ValueError as exc:
        raise KeyNamesError("JSON として読めない") from exc
    names: object = (
        cast("dict[str, Any]", schema).get("enum") if isinstance(schema, dict) else None
    )
    if not isinstance(names, list) or not names:
        raise KeyNamesError("enum が、空でない並びでない")
    items = cast("list[object]", names)
    if not all(isinstance(name, str) for name in items):
        raise KeyNamesError("enum に、文字でないものがある")
    return tuple(cast("list[str]", items))


@cache
def key_names() -> tuple[str, ...]:
    """契約の一覧。一度読んだら、プロセスの間は持ち続ける。"""
    return load_key_names(KEY_NAME_SCHEMA)
