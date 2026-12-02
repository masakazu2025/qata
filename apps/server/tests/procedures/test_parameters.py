"""パラメータ・参照・渡す値の形と、合っているか。

図や表は docs/design/procedure-values.md。
"""

from __future__ import annotations

from typing import Any

import pytest

from qata_server.errors import Code, QataError
from qata_server.operations.key_names import key_names
from qata_server.procedures.definition import parse_procedure
from qata_server.procedures.parameters import Parameter, parse_parameters
from qata_server.procedures.values import mismatch, parse_values, value_types

from .values_fakes import (
    arguments_of,
    call,
    declared,
    param,
    press,
    ref,
    tap,
    wait,
)

SECRET = "secret-value-12345"  # noqa: S105  渡した値を載せない確かめ用
SHOT: dict[str, Any] = {"operation": "take_screenshot", "arguments": {}}
P = [param("n"), param("s", "string")]


def refused_message(arguments: dict[str, Any]) -> str:
    with pytest.raises(QataError) as info:
        parse_procedure("create_procedure", arguments, key_names())
    assert info.value.code == Code.INVALID_ARGUMENTS
    assert SECRET not in info.value.message
    return info.value.message


@pytest.mark.parametrize(
    "parameters",
    [
        pytest.param([param("a")], id="VAL-RANGE-01-one"),
        pytest.param([param(f"p{n}") for n in range(20)], id="VAL-RANGE-01-twenty"),
        pytest.param([param("a" * 32)], id="VAL-RANGE-02-32"),
        pytest.param([param("a_1")], id="VAL-RANGE-02-underscore"),
        pytest.param([param("a", "string"), param("b")], id="VAL-RANGE-03"),
        pytest.param([{**param("a"), "description": ""}], id="VAL-RANGE-04-empty"),
        pytest.param([{**param("a"), "description": "あ" * 200}], id="VAL-RANGE-04"),
        pytest.param([param("unused")], id="VAL-DEF-10"),
    ],
)
def test_parameters_are_accepted(parameters: list[dict[str, str]]):
    """VAL-RANGE-01〜04 の境界の内側と、VAL-DEF-10。並びと欄は書いたとおり。"""
    found = parse_parameters(parameters)
    assert [one.as_dict() for one in found] == parameters


@pytest.mark.parametrize(
    ("parameters", "number", "message"),
    [
        pytest.param(None, 0, "並びで渡す", id="VAL-DEF-01"),
        pytest.param({}, 0, "並びで渡す", id="VAL-DEF-01-object"),
        pytest.param([], 0, "1〜20 個", id="VAL-DEF-02"),
        pytest.param(
            [param(f"p{n}") for n in range(21)], 0, "1〜20 個", id="VAL-DEF-02-21"
        ),
        pytest.param([1], 1, "name と type を持つ", id="VAL-DEF-03"),
        pytest.param([{**param("a"), "x": 1}], 1, "取らない欄：x", id="VAL-DEF-04"),
        pytest.param([{"name": "a"}], 1, "欄 type が要る", id="VAL-DEF-05"),
        pytest.param([param("a"), param("Key")], 2, "英小文字", id="VAL-DEF-06"),
        pytest.param([param("1a")], 1, "英小文字", id="VAL-DEF-06-digit"),
        pytest.param([param("a" * 33)], 1, "英小文字", id="VAL-DEF-06-long"),
        pytest.param([param("")], 1, "英小文字", id="VAL-DEF-06-empty"),
        pytest.param([param("a\n")], 1, "英小文字", id="VAL-DEF-06-newline"),
        pytest.param([param("a", SECRET)], 1, "string か integer", id="VAL-DEF-07"),
        pytest.param(
            [{**param("a"), "description": "あ" * 201}],
            1,
            "200 文字",
            id="VAL-DEF-08",
        ),
        pytest.param(
            [{**param("a"), "description": None}], 1, "200 文字", id="VAL-DEF-08-null"
        ),
        pytest.param(
            [param("a"), param("b"), param("a", "string")],
            3,
            "重なっている",
            id="VAL-DEF-09",
        ),
    ],
)
def test_wrong_parameters(parameters: Any, number: int, message: str):
    """VAL-DEF-01〜09、VAL-CAUSE-01：何番目のパラメータかを言う。"""
    got = refused_message({"name": "n", "parameters": parameters, "operations": [SHOT]})
    if number:
        assert got.startswith(f"parameters の {number} 番目のパラメータ：")
    assert message in got


def test_references_are_accepted_where_allowed():
    """VAL-REF-06、VAL-REF-05：書ける場所の参照は受け付け、保存する形は書いたとおり。"""
    operations = [
        press(ref("s")),
        tap(ref("n"), 3),
        tap(1, ref("n")),
        wait(ref("n")),
        call("w", {"a": ref("s"), "b": ref("n"), "c": "x", "d": 1}),
    ]
    got = declared("p", operations, *P)
    assert list(got.operations) == operations


@pytest.mark.parametrize(
    ("operation", "message"),
    [
        pytest.param(
            {"operation": "take_screenshot", "arguments": {"x": ref("n")}},
            "x には、パラメータの参照を書けない（参照したパラメータ：n）",
            id="VAL-REF-01-screenshot",
        ),
        pytest.param(
            {"operation": "call_procedure", "arguments": {"name": ref("s")}},
            "name には、パラメータの参照を書けない（参照したパラメータ：s）",
            id="VAL-REF-01-call-name",
        ),
        pytest.param(
            {"operation": "press_key", "arguments": {"key": "KeyA", "z": ref("n")}},
            "z には、パラメータの参照を書けない",
            id="VAL-REF-01-unknown",
        ),
        pytest.param(
            {"operation": "wait", "arguments": {"values": ref("n")}},
            "values には、パラメータの参照を書けない",
            id="VAL-REF-01-values",
        ),
        pytest.param(
            wait({"parameter": "n", "x": SECRET}),
            "milliseconds の参照は、parameter（パラメータの名前）の欄だけ"
            "を持つ形にする（参照したパラメータ：n）",
            id="VAL-REF-02-extra",
        ),
        pytest.param(wait({}), "欄だけを持つ形", id="VAL-REF-02-empty"),
        pytest.param(press(ref("Key")), "欄だけを持つ形", id="VAL-REF-02-name"),
        pytest.param(
            wait(ref("zz")),
            "milliseconds が参照するパラメータが、この手順の parameters にない"
            "（参照したパラメータ：zz）",
            id="VAL-REF-03",
        ),
        pytest.param(
            wait(ref("s")),
            "milliseconds には integer のパラメータを参照する（参照したパラメータ：s）",
            id="VAL-REF-04-wait",
        ),
        pytest.param(
            press(ref("n")), "key には string のパラメータ", id="VAL-REF-04-key"
        ),
        pytest.param(
            tap(ref("s"), 1), "x には integer のパラメータ", id="VAL-REF-04-tap"
        ),
        pytest.param(
            call("w", {"a": ref("zz")}),
            "values の a が参照するパラメータが、この手順の parameters にない",
            id="VAL-REF-05-missing",
        ),
        pytest.param(
            call("w", {"a": {"parameter": "n", "x": 1}}),
            "values の a の参照は",
            id="VAL-REF-05-form",
        ),
        pytest.param(
            tap(ref("n"), -1), "y は、0 以上で渡す", id="VAL-REF-06-literal-rest"
        ),
    ],
)
def test_wrong_references(operation: dict[str, Any], message: str):
    """VAL-REF-01〜06、VAL-CAUSE-01：何番目の操作かと、参照したパラメータの名前。"""
    got = refused_message(arguments_of("p", [SHOT, operation], *P))
    assert got.startswith("operations の 2 番目の操作：")
    assert message in got


@pytest.mark.parametrize(
    "values",
    [
        pytest.param({}, id="VAL-ARGS-05-empty"),
        pytest.param({"a": ""}, id="VAL-RANGE-05-empty"),
        pytest.param({"a": "あ" * 500}, id="VAL-RANGE-05-500"),
        pytest.param({"a": -1, "b": 1.0, "c": 10**30}, id="VAL-RANGE-06"),
    ],
)
def test_values_are_accepted(values: dict[str, Any]):
    """VAL-ARGS-05、VAL-RANGE-05・06。"""
    assert parse_values(values) == values


@pytest.mark.parametrize(
    ("values", "message"),
    [
        pytest.param(None, "オブジェクトで渡す", id="VAL-ARGS-01-null"),
        pytest.param([SECRET], "オブジェクトで渡す", id="VAL-ARGS-01-array"),
        pytest.param(
            {SECRET: 1}, "values のキーは、パラメータの名前", id="VAL-ARGS-02"
        ),
        pytest.param(
            {"a": "x" * 501},
            "values のパラメータ a の値は、500 文字までの文字か整数で渡す",
            id="VAL-ARGS-03-long",
        ),
        pytest.param({"a": 1.5}, "文字か整数", id="VAL-RANGE-06-fraction"),
        pytest.param({"a": True}, "文字か整数", id="VAL-RANGE-06-bool"),
        pytest.param({"a": None}, "文字か整数", id="VAL-ARGS-03-null"),
        pytest.param({"a": ref("n")}, "文字か整数で渡す", id="VAL-ARGS-04"),
    ],
)
def test_wrong_values(values: Any, message: str):
    """VAL-ARGS-01〜04、VAL-CAUSE-02：渡した値と、決まりに合わないキーは載せない。"""
    with pytest.raises(QataError) as info:
        parse_values(values)
    assert info.value.code == Code.INVALID_ARGUMENTS
    assert message in info.value.message
    assert SECRET not in info.value.message


def test_wrong_call_values_say_reference_is_allowed():
    """VAL-ARGS-03：call_procedure では、参照も書けると言う。"""
    got = refused_message(arguments_of("p", [call("w", {"a": [1]})]))
    assert "整数か、パラメータの参照で渡す" in got
    got = refused_message(arguments_of("p", [call("w", None) | {"arguments": {}}]))
    assert "引数 name が要る" in got


EXPECTED = (Parameter("k", "string"), Parameter("n", "integer"))


@pytest.mark.parametrize(
    ("values", "detail"),
    [
        pytest.param({"k": "a", "n": 1}, "", id="VAL-MATCH-01"),
        pytest.param({"k": "a", "n": 1.0}, "", id="VAL-MATCH-01-float"),
        pytest.param({"n": 1}, "足りない：k", id="VAL-MATCH-02"),
        pytest.param({"k": 1, "n": "1"}, "種類が違う：k, n", id="VAL-MATCH-03"),
        pytest.param({"k": "a", "n": 1, "z": 1}, "余る：z", id="VAL-MATCH-04"),
        pytest.param(
            {"z": 1, "n": "x"},
            "足りない：k、種類が違う：n、余る：z",
            id="VAL-MATCH-05",
        ),
    ],
)
def test_mismatch(values: dict[str, Any], detail: str):
    """VAL-MATCH-01〜05。"""
    assert mismatch(EXPECTED, value_types(values)) == detail


def test_mismatch_by_reference_type():
    """VAL-MATCH-06：参照は、呼ぶ側のパラメータの種類で比べる。"""
    values = {"k": ref("mine"), "n": ref("mine")}
    types = value_types(values, {"mine": "string"})
    assert mismatch(EXPECTED, types) == "種類が違う：n"


def test_mismatch_without_parameters():
    """VAL-MATCH-01、VAL-MATCH-04：パラメータのない手順は、値なしで合い、値があれば余る。"""
    assert mismatch((), {}) == ""
    assert mismatch((), {"a": "integer"}) == "余る：a"


def test_many_names_are_cut():
    """VAL-RANGE-07：名前は 20 個まで。"""
    detail = mismatch((), {f"p{n}": "integer" for n in range(23)})
    assert detail.endswith("p19 ほか 3 個")
    assert "p20" not in detail
