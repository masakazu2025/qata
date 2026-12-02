"""パラメータの参照 {"parameter": 名前} の確かめと、渡す値への置き換え。I/O はしない。

図や表は docs/design/procedure-values.md の VAL-REF と VAL-RUN。
参照を書ける場所と、参照できる種類は、この表（REFERABLE）と、call_procedure の values。
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any, cast

from ..errors import Code, QataError
from ..operations.model import (
    KEY,
    MILLISECONDS,
    PRESS_KEY,
    TAP_SCREEN,
    WAIT,
    X,
    Y,
    names_text,
)
from .parameters import INTEGER, STRING, is_parameter_name

PARAMETER = "parameter"
VALUES = "values"

REFERABLE: dict[str, dict[str, str]] = {
    PRESS_KEY: {KEY: STRING},
    TAP_SCREEN: {X: INTEGER, Y: INTEGER},
    WAIT: {MILLISECONDS: INTEGER},
}

# 置き換えた欄の一つ：（欄の名前、パラメータの名前）
Used = tuple[str, str]


def check_reference(field: str, value: object, parameters: Mapping[str, str]) -> str:
    """参照の形と、参照する先があるかを確かめ、参照したパラメータの名前を返す。

    field は、説明に出す欄の名前。誤っていれば invalid_arguments（VAL-REF-02・03）。
    """
    fields = cast("dict[str, Any]", value) if isinstance(value, dict) else {}
    name = fields.get(PARAMETER)
    if set(fields) != {PARAMETER} or not is_parameter_name(name):
        raise _invalid(
            f"{field} の参照は、{PARAMETER}（パラメータの名前）の欄だけを持つ形にする",
            name,
        )
    if name not in parameters:
        raise _invalid(
            f"{field} が参照するパラメータが、この手順の parameters にない", name
        )
    return cast("str", name)


def literal_arguments(
    operation: str,
    arguments: Mapping[str, Any],
    parameters: Mapping[str, str],
    key_names: Collection[str],
) -> dict[str, Any]:
    """引数の参照を確かめ、参照の欄を仮の値にした引数を返す（残りを今の決まりで見るため）。

    引数は書いた順に見る（VAL-REF-01〜04）。
    call_procedure の values は、ここでは見ない。
    """
    allowed = REFERABLE.get(operation, {})
    placeholders: dict[str, Any] = {KEY: next(iter(key_names), "")}
    # call_procedure の values は、values.py が見る
    skipped = VALUES if operation == "call_procedure" else None
    result: dict[str, Any] = {}
    for field, value in arguments.items():
        result[field] = value
        if field in allowed and isinstance(value, dict):
            name = check_reference(field, cast("object", value), parameters)
            if parameters[name] != allowed[field]:
                raise _invalid(
                    f"{field} には {allowed[field]} のパラメータを参照する", name
                )
            result[field] = placeholders.get(field, 1)
        elif field != skipped and isinstance(value, dict) and PARAMETER in value:
            raise _invalid(
                f"{names_text([field])} には、パラメータの参照を書けない",
                cast("dict[str, Any]", value)[PARAMETER],
            )
    return result


def substitute(
    operation: object, values: Mapping[str, Any]
) -> tuple[object, tuple[Used, ...]]:
    """保存した操作の参照を、受け取った値に置き換える。置き換えた欄も返す。

    受け取っていない名前の参照と、書けない場所の参照は、そのまま残す（このあとの確かめで断る）。
    保存先の中身が決まりから外れていても落ちない。
    """
    if not isinstance(operation, dict):
        return operation, ()
    fields = cast("dict[str, Any]", operation)
    name, arguments = fields.get("operation"), fields.get("arguments")
    if not isinstance(name, str) or not isinstance(arguments, dict):
        return fields, ()
    replaced = dict(cast("dict[str, Any]", arguments))
    used: list[Used] = []
    if name == "call_procedure":
        inner = replaced.get(VALUES)
        if isinstance(inner, dict):
            copied = dict(cast("dict[str, Any]", inner))
            for key in copied:
                _replace(copied, key, f"{VALUES} の {names_text([key])}", values, used)
            replaced[VALUES] = copied
    else:
        for field in REFERABLE.get(name, {}):
            _replace(replaced, field, field, values, used)
    return {**fields, "arguments": replaced}, tuple(used)


def _replace(
    target: dict[str, Any],
    key: str,
    label: str,
    values: Mapping[str, Any],
    used: list[Used],
) -> None:
    value = target.get(key)
    if not isinstance(value, dict):
        return
    fields = cast("dict[str, Any]", value)
    name = fields.get(PARAMETER)
    if set(fields) == {PARAMETER} and isinstance(name, str) and name in values:
        target[key] = values[name]
        used.append((label, name))


def _invalid(message: str, name: object) -> QataError:
    """参照したパラメータの名前は、名前の決まりに合うときだけ載せる。"""
    if is_parameter_name(name):
        message += f"（参照したパラメータ：{name}）"
    return QataError(Code.INVALID_ARGUMENTS, message)
