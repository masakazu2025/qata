"""位置の表の形の確かめ。図や表は docs/design/position-tables.md。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from qata_server.errors import Code, QataError
from qata_server.operations.key_names import key_names
from qata_server.translation.check import parse_table
from qata_server.translation.model import PositionTable

from .fakes import EXAMPLE, as_text, example


def parsed(document: object) -> PositionTable:
    return parse_table(as_text(document), key_names())


def refusal(text: str) -> str:
    with pytest.raises(QataError) as info:
        parse_table(text, key_names())
    assert info.value.code == Code.INVALID_POSITION_TABLE
    return info.value.message


def test_example_is_read():
    """PTBL-CHECK-19：要件の例は読める。別の画面の状態の同じ名前の UI 要素もよい。"""
    table = parsed(EXAMPLE)
    assert table.configuration == "sample-config-a"
    assert len(table.screen_states) == 2
    assert table.element_count == 3
    menu, entry = table.screen_states
    assert menu.elements[0].position == (100, 200)
    assert menu.elements[1].position is None
    assert entry.elements[0].key is None


Edit = Callable[[dict[str, Any]], object]


def menu(d: dict[str, Any]) -> dict[str, Any]:
    return d["screen_states"][0]


def ok(d: dict[str, Any]) -> dict[str, Any]:
    return menu(d)["elements"][0]


def cancel(d: dict[str, Any]) -> dict[str, Any]:
    return menu(d)["elements"][1]


def set_x(value: object) -> Edit:
    return lambda d: ok(d)["position"].update(x=value)


STATE = "1 番目の画面の状態"
OK = f"{STATE}の 1 番目の UI 要素"
CANCEL = f"{STATE}の 2 番目の UI 要素"


def case(label: str, edit: Edit, where: str) -> Any:
    return pytest.param(edit, where, id=label)


REFUSED = [
    case("PTBL-CHECK-05-top", lambda d: d.update(hints=[]), "一番外：置ける欄は"),
    case("PTBL-CHECK-06-missing", lambda d: d.pop("configuration"), "欄 configuration"),
    case(
        "PTBL-CHECK-06-slash",
        lambda d: d.update(configuration="a/b"),
        "欄 configuration",
    ),
    case("PTBL-CHECK-07-null", lambda d: d.update(description=None), "欄 description"),
    case("PTBL-CHECK-08-missing", lambda d: d.pop("screen_states"), "欄 screen_states"),
    case(
        "PTBL-CHECK-08-empty",
        lambda d: d.update(screen_states=[]),
        "欄 screen_states：1 個以上",
    ),
    case(
        "PTBL-CHECK-08-object",
        lambda d: d.update(screen_states={}),
        "欄 screen_states",
    ),
    case(
        "PTBL-CHECK-09-string",
        lambda d: d["screen_states"].insert(1, "menu"),
        "2 番目の画面の状態：オブジェクト",
    ),
    case(
        "PTBL-CHECK-09-extra",
        lambda d: menu(d).update(hint="x"),
        f"{STATE}：置ける欄は",
    ),
    case("PTBL-CHECK-09-no-name", lambda d: menu(d).pop("name"), f"{STATE}：欄 name"),
    case(
        "PTBL-CHECK-09-no-elements",
        lambda d: menu(d).pop("elements"),
        f"{STATE}：欄 elements",
    ),
    case(
        "PTBL-CHECK-10-space",
        lambda d: menu(d).update(name=" menu"),
        f"{STATE}の欄 name",
    ),
    case(
        "PTBL-CHECK-11-same-state",
        lambda d: d["screen_states"][1].update(name="menu"),
        "2 番目の画面の状態の欄 name：同じ名前",
    ),
    case(
        "PTBL-CHECK-12-empty",
        lambda d: menu(d).update(elements=[]),
        f"{STATE}の欄 elements",
    ),
    case(
        "PTBL-CHECK-13-number",
        lambda d: menu(d)["elements"].insert(0, 1),
        f"{OK}：オブジェクト",
    ),
    case("PTBL-CHECK-13-extra", lambda d: ok(d).update(hint=1), f"{OK}：置ける欄は"),
    case(
        "PTBL-CHECK-13-no-name", lambda d: cancel(d).pop("name"), f"{CANCEL}：欄 name"
    ),
    case("PTBL-CHECK-14-number", lambda d: ok(d).update(name=1), f"{OK}の欄 name"),
    case(
        "PTBL-CHECK-15-same-element",
        lambda d: cancel(d).update(name="ok"),
        f"{CANCEL}の欄 name：一つの画面の状態に",
    ),
    case(
        "PTBL-CHECK-16-neither",
        lambda d: cancel(d).pop("key"),
        f"{CANCEL}の欄 position・key",
    ),
    case(
        "PTBL-CHECK-17-null",
        lambda d: ok(d).update(position=None),
        f"{OK}の欄 position：オブジェクト",
    ),
    case(
        "PTBL-CHECK-17-no-y",
        lambda d: ok(d)["position"].pop("y"),
        f"{OK}の欄 position：欄 y",
    ),
    case(
        "PTBL-CHECK-17-extra",
        lambda d: ok(d)["position"].update(z=1),
        f"{OK}の欄 position：置ける欄は x・y",
    ),
    *(
        case(
            f"PTBL-RANGE-04-x-{label}",
            set_x(value),
            f"{OK}の欄 position.x",
        )
        for label, value in [
            ("negative", -1),
            ("fraction", 1.5),
            ("bool", True),
            ("string", "1"),
            ("null", None),
            ("infinity", float("inf")),
        ]
    ),
    case(
        "PTBL-CHECK-18-unknown",
        lambda d: cancel(d).update(key="NoSuchKey"),
        f"{CANCEL}の欄 key",
    ),
    case(
        "PTBL-RANGE-05-lowercase",
        lambda d: ok(d).update(key="enter"),
        f"{OK}の欄 key",
    ),
    case("PTBL-CHECK-18-null", lambda d: ok(d).update(key=None), f"{OK}の欄 key"),
    case(
        "PTBL-RANGE-01-65",
        lambda d: ok(d).update(name="あ" * 65),
        f"{OK}の欄 name",
    ),
    case("PTBL-RANGE-01-empty", lambda d: ok(d).update(name=""), f"{OK}の欄 name"),
    case(
        "PTBL-RANGE-02-501",
        lambda d: d.update(description="a" * 501),
        "欄 description",
    ),
    case(
        "PTBL-RANGE-03-elements",
        lambda d: d["screen_states"][1].update(elements=[]),
        "2 番目の画面の状態の欄 elements",
    ),
]


@pytest.mark.parametrize(("edit", "where"), REFUSED)
def test_refused_with_place_and_without_contents(edit: Edit, where: str):
    """PTBL-CAUSE-08：外れたところと決まりを言い、ファイルの中身は書かない。"""
    document = example()
    edit(document)
    message = refusal(as_text(document))
    assert where in message
    for content in ("sample-config", "見本の構成", "cancel", "NoSuchKey", "hint"):
        assert content not in message


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param('{\n "a": 1,\n}', "（3 行目）", id="PTBL-CHECK-01-comma"),
        pytest.param("", "（1 行目）", id="PTBL-CHECK-01-empty"),
        pytest.param("\ufeff{}", "（1 行目）", id="PTBL-FILE-03-second-bom"),
        pytest.param("[" * 100_000, "扱えない", id="PTBL-CHECK-02-deep"),
        pytest.param(
            '{"a": ' + "1" * 5000 + "}", "扱えない", id="PTBL-CHECK-02-digits"
        ),
        pytest.param("[]", "一番外：オブジェクト", id="PTBL-CHECK-03-array"),
        pytest.param("null", "一番外：オブジェクト", id="PTBL-CHECK-03-null"),
        pytest.param(
            '{"configuration": "a", "configuration": "b"}',
            "一番外：同じ欄を二つ",
            id="PTBL-CHECK-04-top",
        ),
        pytest.param(
            '{"configuration": "a", "screen_states": [{"name": "s", "elements": '
            '[{"name": "e", "position": {"x": 1, "x": 2, "y": 3}}]}]}',
            "欄 position：同じ欄を二つ",
            id="PTBL-CHECK-04-position",
        ),
    ],
)
def test_refused_text(text: str, expected: str):
    """JSON として読めない・扱えない・一番外の形。"""
    assert expected in refusal(text)


def test_only_the_first_problem_is_told():
    """PTBL-CHECK-06：いくつも外れていても、最初の一つだけ。"""
    message = refusal(as_text({"configuration": "a/b", "screen_states": []}))
    assert "configuration" in message
    assert "screen_states" not in message


ACCEPTED = [
    case("PTBL-RANGE-01-64", lambda d: ok(d).update(name="a" * 64), ""),
    case("PTBL-RANGE-01-1", lambda d: ok(d).update(name="a"), ""),
    case("PTBL-RANGE-02-500", lambda d: d.update(description="a" * 500), ""),
    case("PTBL-RANGE-02-omitted", lambda d: d.pop("description"), ""),
    case(
        "PTBL-RANGE-04-zero-and-float",
        lambda d: ok(d).update(position={"x": 0, "y": 1.0}),
        "",
    ),
    case(
        "PTBL-RANGE-04-no-upper-limit",
        lambda d: ok(d).update(position={"x": 10**30, "y": 0}),
        "",
    ),
    case("PTBL-CHECK-19-case-differs", lambda d: cancel(d).update(name="OK"), ""),
]


@pytest.mark.parametrize(("edit", "_where"), ACCEPTED)
def test_accepted_at_the_edges(edit: Edit, _where: str):
    document = example()
    edit(document)
    assert parsed(document).element_count == 3


@pytest.mark.parametrize(
    "field",
    [
        pytest.param("configuration", id="PTBL-RANGE-01-surrogate"),
        pytest.param("description", id="PTBL-RANGE-02-surrogate"),
    ],
)
def test_lone_surrogate_is_refused(field: str):
    """保存できない文字は、決まりに合わないものにする。"""
    document = example()
    document[field] = "a\ud800b"
    text = as_text(document).encode("utf-8", "backslashreplace").decode()
    assert f"欄 {field}" in refusal(text)
