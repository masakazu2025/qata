"""位置の表のツールの引数。図や表は docs/design/position-tables.md の PTBL-ARGS。"""

from __future__ import annotations

from typing import Any

import pytest

from qata_server.errors import Code, QataError
from qata_server.translation.arguments import (
    parse_import_arguments,
    parse_look_up_arguments,
)
from qata_server.translation.model import Query

BASE: dict[str, Any] = {
    "configuration": "sample-config-a",
    "screen_state": "menu",
    "element": "ok",
}


def refused(call: Any, arguments: dict[str, Any] | None) -> str:
    with pytest.raises(QataError) as info:
        call("tool", arguments)
    assert info.value.code == Code.INVALID_ARGUMENTS
    return info.value.message


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        pytest.param(
            {"path": "C:\\a.json", "extra": 1}, "取らない引数", id="PTBL-ARGS-01"
        ),
        pytest.param(None, "引数 path が要る", id="PTBL-ARGS-02-none"),
        pytest.param({}, "引数 path が要る", id="PTBL-ARGS-02-empty"),
        pytest.param({"path": ""}, "空でない文字", id="PTBL-ARGS-03-empty"),
        pytest.param({"path": 1}, "空でない文字", id="PTBL-ARGS-03-number"),
    ],
)
def test_bad_import_arguments(arguments: dict[str, Any] | None, expected: str):
    assert expected in refused(parse_import_arguments, arguments)


@pytest.mark.parametrize(
    "path",
    [
        "local\\a.json",
        "a.json",
        "\\a.json",
        "/a.json",
        "\\\\server\\share\\a.json",
        "//server/share/a.json",
        "C:a.json",
        "C:",
        "1:\\a.json",
        " C:\\a.json",
        "\uff23:\\a.json",
        "\\\\?\\C:\\a.json",
    ],
)
def test_path_that_is_not_absolute(path: str):
    """PTBL-ARGS-04：絶対の場所でない。渡した場所は説明に載せない。"""
    message = refused(parse_import_arguments, {"path": path})
    assert "絶対の場所" in message
    assert "a.json" not in message
    assert "server" not in message


@pytest.mark.parametrize("path", ["C:\\a.json", "C:/dir/a.json", "z:\\dir/sub\\a.json"])
def test_absolute_path(path: str):
    """PTBL-ARGS-05：ドライブ文字と区切りで始まる場所は受ける。"""
    assert parse_import_arguments("tool", {"path": path}) == path


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        pytest.param(BASE | {"path": 1}, "取らない引数", id="PTBL-ARGS-07"),
        pytest.param(None, "configuration, screen_state, element", id="PTBL-ARGS-08"),
        pytest.param(
            {"configuration": "a", "screen_state": "b"},
            "引数 element が要る",
            id="PTBL-ARGS-08-element",
        ),
        *(
            pytest.param(
                BASE | {key: value}, f"{key} は、1〜64 文字", id=f"PTBL-ARGS-09-{label}"
            )
            for label, key, value in [
                ("empty", "element", ""),
                ("slash", "screen_state", "a/b"),
                ("number", "configuration", 1),
                ("long", "element", "a" * 65),
                ("surrogate", "element", "\ud800"),
            ]
        ),
        *(
            pytest.param(
                BASE | {"version": value}, "1 以上の整数", id=f"PTBL-ARGS-10-{label}"
            )
            for label, value in [
                ("string", "1"),
                ("bool", True),
                ("null", None),
                ("fraction", 1.5),
            ]
        ),
        pytest.param(BASE | {"version": 0}, "1 以上の整数", id="PTBL-ARGS-11-zero"),
        pytest.param(BASE | {"version": -1}, "1 以上の整数", id="PTBL-ARGS-11-minus"),
    ],
)
def test_bad_look_up_arguments(arguments: dict[str, Any] | None, expected: str):
    assert expected in refused(parse_look_up_arguments, arguments)


@pytest.mark.parametrize(("given", "version"), [({}, None), ({"version": 1.0}, 1)])
def test_look_up_arguments(given: dict[str, Any], version: int | None):
    """PTBL-ARGS-12：version は省ける。1.0 は整数。"""
    query = parse_look_up_arguments("tool", BASE | given)
    assert query == Query("sample-config-a", "menu", "ok", version)
