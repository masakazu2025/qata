"""キーの名前の一覧を、契約のファイルから読む。

図や表は docs/design/press-key.md の KEY-CAUSE-05（docs/adr/0012）。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from qata_server.operations.key_names import (
    KEY_NAME_SCHEMA,
    KeyNamesError,
    key_names,
    load_key_names,
)

from ..conftest import CONTRACTS


def contract_enum() -> list[str]:
    path = CONTRACTS / "schemas" / "key-name.schema.json"
    return json.loads(path.read_text(encoding="utf-8"))["enum"]


def test_reads_the_contract_file_as_is():
    """KEY-LIST-02：一覧は、契約の enum と同じ名前を同じ順で。"""
    assert KEY_NAME_SCHEMA == CONTRACTS / "schemas" / "key-name.schema.json"
    assert key_names() == tuple(contract_enum())


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        pytest.param(None, "ファイルがない、または読めない", id="KEY-CAUSE-05-missing"),
        pytest.param("{not json", "JSON として読めない", id="KEY-CAUSE-05-not-json"),
        pytest.param("[]", "enum が、空でない並びでない", id="KEY-CAUSE-05-not-object"),
        pytest.param("{}", "enum が、空でない並びでない", id="KEY-CAUSE-05-no-enum"),
        pytest.param(
            '{"enum": []}', "enum が、空でない並びでない", id="KEY-CAUSE-05-empty"
        ),
        pytest.param(
            '{"enum": "KeyA"}', "enum が、空でない並びでない", id="KEY-CAUSE-05-text"
        ),
        pytest.param(
            '{"enum": ["KeyA", 1]}',
            "enum に、文字でないものがある",
            id="KEY-CAUSE-05-not-text",
        ),
    ],
)
def test_unreadable_list_is_refused(tmp_path: Path, content: str | None, reason: str):
    """KEY-CAUSE-05：読めない理由だけを返し、ファイルの中身は載せない。"""
    path = tmp_path / "key-name.schema.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    with pytest.raises(KeyNamesError) as info:
        load_key_names(path)
    assert str(info.value) == reason
