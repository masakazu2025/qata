"""手順の引数の確かめ。図や表は docs/design/procedures.md（PROC-ARGS・PROC-RANGE）。"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from qata_server.errors import Code, QataError
from qata_server.operations.key_names import key_names
from qata_server.procedures.definition import parse_procedure
from qata_server.procedures.lookup import parse_name_argument, parse_no_arguments
from qata_server.procedures.model import is_valid_name

from .fakes import CREATE_ARGS, OPS

SECRET = "secret-value-12345"  # noqa: S105  渡した値を載せない確かめ用
FULLWIDTH_SPACE = chr(0x3000)
BOM = chr(0xFEFF)
NEL = chr(0x85)


def with_ops(*ops: object) -> dict[str, Any]:
    return {"name": "n", "operations": list(ops)}


def op(name: str, arguments: object) -> dict[str, Any]:
    return {"operation": name, "arguments": arguments}


def bad(args: dict[str, Any] | None, tool: str = "create_procedure") -> str:
    with pytest.raises(QataError) as info:
        parse_procedure(tool, args, key_names())
    assert info.value.code == Code.INVALID_ARGUMENTS
    return info.value.message


CASES: list[Any] = [
    pytest.param(
        {**CREATE_ARGS, "x": 1}, "create_procedure が取らない引数：x", id="PROC-ARGS-01"
    ),
    pytest.param({"operations": OPS}, "には引数 name が要る", id="PROC-ARGS-02-name"),
    pytest.param(
        {"name": "n"}, "には引数 operations が要る", id="PROC-ARGS-02-operations"
    ),
    pytest.param({}, "には引数 name, operations が要る", id="PROC-ARGS-02-empty"),
    pytest.param(None, "には引数 name, operations が要る", id="PROC-ARGS-02-none"),
    pytest.param(
        {"name": 1, "operations": OPS}, "name は、文字で渡す", id="PROC-ARGS-03"
    ),
    pytest.param(
        {"name": "", "operations": OPS}, "name は、1〜64 文字", id="PROC-ARGS-04-empty"
    ),
    pytest.param(
        {"name": "a/b", "operations": OPS},
        "name は、1〜64 文字",
        id="PROC-ARGS-04-slash",
    ),
    pytest.param(
        {"name": "a\nb", "operations": OPS},
        "name は、1〜64 文字",
        id="PROC-ARGS-04-control",
    ),
    pytest.param(
        {"name": " a", "operations": OPS},
        "name は、1〜64 文字",
        id="PROC-ARGS-04-space",
    ),
    pytest.param(
        {**CREATE_ARGS, "description": None},
        "description は、文字で渡す",
        id="PROC-ARGS-05-null",
    ),
    pytest.param(
        {**CREATE_ARGS, "description": 1},
        "description は、文字で渡す",
        id="PROC-ARGS-05",
    ),
    pytest.param(
        {**CREATE_ARGS, "description": "あ" * 501},
        "description は、500 文字までにする",
        id="PROC-ARGS-06",
    ),
    pytest.param(
        {"name": "n", "operations": "x"},
        "operations は、操作の並びで渡す",
        id="PROC-ARGS-07",
    ),
    pytest.param(
        {"name": "n", "operations": []},
        "operations は、1〜100 個にする",
        id="PROC-ARGS-08-empty",
    ),
    pytest.param(
        {"name": "n", "operations": [OPS[2]] * 101},
        "operations は、1〜100 個にする",
        id="PROC-ARGS-08-101",
    ),
    pytest.param(
        with_ops(OPS[2], 1),
        "operations の 2 番目の操作：operation と arguments を持つオブジェクト",
        id="PROC-ARGS-09",
    ),
    pytest.param(
        with_ops({**OPS[2], "z": 1}),
        "operations の 1 番目の操作：取らない欄：z",
        id="PROC-ARGS-10",
    ),
    pytest.param(
        with_ops({"operation": "take_screenshot"}),
        "1 番目の操作：欄 arguments が要る",
        id="PROC-ARGS-11",
    ),
    pytest.param(
        with_ops(op("click", {})),
        "1 番目の操作：operation は、"
        "take_screenshot・press_key・tap_screen・wait・call_procedure のどれかにする",
        id="PROC-ARGS-12",
    ),
    pytest.param(
        with_ops(op("take_screenshot", [])),
        "1 番目の操作：arguments は、オブジェクトで渡す",
        id="PROC-ARGS-13",
    ),
    pytest.param(
        with_ops(op("take_screenshot", {"a": 1})),
        "1 番目の操作：take_screenshot は引数を取らない：a",
        id="PROC-ARGS-14-shot",
    ),
    pytest.param(
        with_ops(OPS[0], op("press_key", {"key": "Nope"})),
        "2 番目の操作：key が、受け付けるキーの名前でない",
        id="PROC-ARGS-14-key",
    ),
    pytest.param(
        with_ops(op("tap_screen", {"x": -1, "y": 0})),
        "1 番目の操作：x は、0 以上で渡す",
        id="PROC-ARGS-14-tap",
    ),
]


@pytest.mark.parametrize(("args", "expected"), CASES)
def test_rejects_bad_arguments(args: dict[str, Any] | None, expected: str):
    """PROC-ARGS-01〜14：上の行から順に見て、最初に当たった行の説明で断る。"""
    assert expected in bad(args)


def test_first_wrong_operation_is_reported():
    """PROC-ARGS-14：いくつも誤っているときは、番号の小さい操作を先に言う。"""
    message = bad(with_ops(op("click", {}), op("tap_screen", {})))
    assert message.startswith("operations の 1 番目の操作")


def test_values_are_not_echoed():
    """PROC-CAUSE-01：渡した値そのものは、説明に載せない。"""
    cases = [
        {"name": SECRET + "/", "operations": OPS},
        {"name": "n", "description": 5, "operations": [op(SECRET, {})]},
        {"name": "n", "operations": [op("press_key", {"key": SECRET})]},
        {"name": "n", "operations": [op("tap_screen", {"x": SECRET, "y": 1})]},
        {"name": "n", "operations": [op("take_screenshot", {})], SECRET: 1},
    ]
    for args in cases:
        message = bad(args)
        assert SECRET not in message or "取らない引数" in message
    assert SECRET not in bad({"name": SECRET + "/", "operations": OPS})


def test_valid_arguments_are_parsed():
    """PROC-ARGS-15：すべて正しければ手順になる。1.0 の座標も整数として受ける。"""
    args = deepcopy(CREATE_ARGS)
    args["operations"][0]["arguments"]["x"] = 1.0
    result = parse_procedure("update_procedure", args, key_names())
    assert result.name == CREATE_ARGS["name"]
    assert result.description == CREATE_ARGS["description"]
    assert [one["operation"] for one in result.operations] == [
        "tap_screen",
        "press_key",
        "take_screenshot",
    ]
    assert (
        parse_procedure("create_procedure", with_ops(OPS[2]), key_names()).description
        is None
    )


@pytest.mark.parametrize(
    ("name", "ok"),
    [
        pytest.param("a", True, id="PROC-RANGE-01-1"),
        pytest.param("あ" * 64, True, id="PROC-RANGE-01-64"),
        pytest.param("", False, id="PROC-RANGE-01-0"),
        pytest.param("あ" * 65, False, id="PROC-RANGE-01-65"),
        pytest.param("a b", True, id="PROC-RANGE-02-inner-space"),
        pytest.param(
            "a" + FULLWIDTH_SPACE + "b", True, id="PROC-RANGE-02-inner-fullwidth"
        ),
        pytest.param(FULLWIDTH_SPACE + "a", False, id="PROC-RANGE-02-lead-fullwidth"),
        pytest.param("a" + BOM, False, id="PROC-RANGE-02-trail-bom"),
        pytest.param("a\t", False, id="PROC-RANGE-02-trail-tab"),
        pytest.param("a" + NEL, True, id="PROC-RANGE-02-nel-is-not-space"),
        pytest.param("a" + chr(127), False, id="PROC-RANGE-02-del"),
        pytest.param("a/b", False, id="PROC-RANGE-02-slash"),
        pytest.param("A", True, id="PROC-RANGE-03-case"),
    ],
)
def test_name_range(name: str, ok: bool):
    """PROC-RANGE-01、PROC-RANGE-02、PROC-RANGE-03：名前の長さと文字。"""
    assert is_valid_name(name) is ok


def test_description_and_operation_count_boundaries():
    """PROC-RANGE-04、PROC-RANGE-05：説明は 0〜500 文字、操作は 1〜100 個。"""
    for description in ("", "あ" * 500):
        args = {**CREATE_ARGS, "description": description}
        assert (
            parse_procedure("create_procedure", args, key_names()).description
            == description
        )
    for count in (1, 100):
        args = {"name": "n", "operations": [OPS[2]] * count}
        assert (
            len(parse_procedure("create_procedure", args, key_names()).operations)
            == count
        )


def test_long_names_of_extra_arguments_are_cut():
    """PROC-RANGE-06：取らない引数の名前は、40 文字・5 個で切る。"""
    extra = {f"{i}" + "x" * 50: 1 for i in range(6)}
    message = bad({**CREATE_ARGS, **extra})
    assert "…" in message
    assert "ほか 1 個" in message


@pytest.mark.parametrize("args", [{"name": "n", "z": 1}])
def test_name_argument_errors(args: dict[str, Any]):
    """PROC-ARGS-16：name のほかの引数は断る。"""
    with pytest.raises(QataError, match="get_procedure が取らない引数：z"):
        parse_name_argument("get_procedure", args)


@pytest.mark.parametrize(
    ("args", "message"),
    [
        pytest.param(None, "には引数 name が要る", id="PROC-ARGS-17"),
        pytest.param({"name": 1}, "name は、文字で渡す", id="PROC-ARGS-18"),
    ],
)
def test_name_argument_missing_or_not_text(args: dict[str, Any] | None, message: str):
    """PROC-ARGS-17、PROC-ARGS-18：name がない・文字でない。"""
    with pytest.raises(QataError, match=message) as info:
        parse_name_argument("run_procedure", args)
    assert info.value.code == Code.INVALID_ARGUMENTS


def test_name_argument_accepts_any_text():
    """PROC-ARGS-19：文字なら、名前の決まりを確かめずに引く。"""
    assert parse_name_argument("get_procedure", {"name": "a/b"}) == "a/b"


def test_list_takes_no_arguments():
    """PROC-ARGS-20：list_procedures は引数を取らない。"""
    parse_no_arguments("list_procedures", None)
    parse_no_arguments("list_procedures", {})
    with pytest.raises(QataError, match="list_procedures は引数を取らない：a"):
        parse_no_arguments("list_procedures", {"a": 1})
