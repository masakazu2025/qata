"""位置の表のファイルの中身を確かめて、PositionTable にする。I/O はしない。

形の正は contracts/schemas/position-table.schema.json。
図や表は docs/design/position-tables.md の PTBL-CHECK・PTBL-RANGE。
最初に当たった一つだけを invalid_position_table にする。説明には、どこがどの決まりに
外れたかだけを書き、ファイルの中の名前・値・置けない欄の名前は書かない。
"""

from __future__ import annotations

import json
from collections.abc import Collection
from typing import Any, cast

from ..errors import Code, QataError
from ..names import MAX_NAME_CHARS, is_valid_name
from ..operations.model import as_integer
from .model import (
    CONFIGURATION,
    DESCRIPTION,
    ELEMENTS,
    KEY,
    MAX_DESCRIPTION_CHARS,
    NAME,
    POSITION,
    SCREEN_STATES,
    Element,
    PositionTable,
    ScreenState,
    X,
    Y,
)

TOP = "一番外"
NAME_RULE = (
    f"1〜{MAX_NAME_CHARS} 文字で、前後に空白を置かず、制御文字と / を入れない文字にする"
)


class _Object(dict[str, Any]):
    """JSON のオブジェクト。同じ欄が二つあったかを覚える（PTBL-CHECK-04）。"""

    repeated = False


def _object_of(pairs: list[tuple[str, Any]]) -> _Object:
    found = _Object(pairs)
    found.repeated = len(found) != len(pairs)
    return found


def is_storable(text: str) -> bool:
    """組になっていないサロゲートがない（UTF-8 にして保存できる）。"""
    return not any("\ud800" <= char <= "\udfff" for char in text)


def is_name(value: object) -> bool:
    return isinstance(value, str) and is_valid_name(value) and is_storable(value)


def parse_table(text: str, key_names: Collection[str]) -> PositionTable:
    """BOM を除いた中身の文字から、位置の表を作る。"""
    fields = _fields(_load(text), TOP, (CONFIGURATION, DESCRIPTION, SCREEN_STATES))
    configuration = _name(fields, CONFIGURATION, f"欄 {CONFIGURATION}")
    description = _description(fields)
    states: list[ScreenState] = []
    seen: set[str] = set()
    for number, item in enumerate(_items(fields, SCREEN_STATES, ""), start=1):
        states.append(_screen_state(item, number, seen, frozenset(key_names)))
    return PositionTable(configuration, description, tuple(states))


def _load(text: str) -> object:
    try:
        return json.loads(text, object_pairs_hook=_object_of)
    except json.JSONDecodeError as exc:
        # exc の文には中身が入りうるので、行だけを使う
        raise _invalid(f"JSON として読めない（{exc.lineno} 行目）") from None
    except (ValueError, RecursionError):  # 桁の多すぎる数、深すぎる入れ子
        raise _invalid(
            "JSON として扱えない（入れ子が深すぎるか、桁の多すぎる数がある）"
        ) from None


def _screen_state(
    item: object, number: int, seen: set[str], key_names: frozenset[str]
) -> ScreenState:
    where = f"{number} 番目の画面の状態"
    fields = _fields(item, where, (NAME, ELEMENTS))
    _require(fields, (NAME, ELEMENTS), where)
    name = _name(fields, NAME, f"{where}の欄 {NAME}")
    if name in seen:
        raise _invalid(f"{where}の欄 {NAME}：同じ名前の画面の状態を二つ書かない")
    seen.add(name)
    elements: list[Element] = []
    names: set[str] = set()
    for index, one in enumerate(_items(fields, ELEMENTS, f"{where}の"), start=1):
        elements.append(
            _element(one, f"{where}の {index} 番目の UI 要素", names, key_names)
        )
    return ScreenState(name, tuple(elements))


def _element(
    item: object, where: str, seen: set[str], key_names: frozenset[str]
) -> Element:
    fields = _fields(item, where, (NAME, POSITION, KEY))
    _require(fields, (NAME,), where)
    name = _name(fields, NAME, f"{where}の欄 {NAME}")
    if name in seen:
        raise _invalid(
            f"{where}の欄 {NAME}：一つの画面の状態に、同じ名前の UI 要素を二つ書かない"
        )
    seen.add(name)
    if POSITION not in fields and KEY not in fields:
        raise _invalid(f"{where}の欄 {POSITION}・{KEY}：少なくともどちらか一つを書く")
    position = _position(fields[POSITION], where) if POSITION in fields else None
    key = None
    if KEY in fields:
        key = fields[KEY]
        if not isinstance(key, str) or key not in key_names:
            raise _invalid(
                f"{where}の欄 {KEY}：受け付けるキーの名前"
                "（KeyboardEvent.code の値）にする"
            )
    return Element(name, position, key)


def _position(value: object, where: str) -> tuple[int, int]:
    at = f"{where}の欄 {POSITION}"
    fields = _fields(value, at, (X, Y))
    _require(fields, (X, Y), at)
    return _coordinate(fields[X], f"{at}.{X}"), _coordinate(fields[Y], f"{at}.{Y}")


def _coordinate(value: object, where: str) -> int:
    number = as_integer(value)
    if number is None or number < 0:
        raise _invalid(f"{where}：0 以上の整数にする")
    return number


def _fields(value: object, where: str, known: tuple[str, ...]) -> dict[str, Any]:
    """決まった欄だけを持つオブジェクトであることを確かめる。"""
    if not isinstance(value, _Object):
        raise _invalid(f"{where}：オブジェクトにする")
    if value.repeated:
        raise _invalid(f"{where}：同じ欄を二つ書かない")
    if any(key not in known for key in value):
        raise _invalid(f"{where}：置ける欄は {'・'.join(known)} だけ")
    return cast("dict[str, Any]", value)


def _require(fields: dict[str, Any], needed: tuple[str, ...], where: str) -> None:
    missing = [key for key in needed if key not in fields]
    if missing:
        raise _invalid(f"{where}：欄 {'・'.join(missing)} が要る")


def _name(fields: dict[str, Any], key: str, where: str) -> str:
    if key not in fields:
        raise _invalid(f"{where}：この欄が要る")
    value = fields[key]
    if not is_name(value):
        raise _invalid(f"{where}：{NAME_RULE}")
    return cast("str", value)


def _items(fields: dict[str, Any], key: str, owner: str) -> list[object]:
    value = fields.get(key)
    if not isinstance(value, list) or not value:
        raise _invalid(f"{owner}欄 {key}：1 個以上の並びにする")
    return cast("list[object]", value)


def _description(fields: dict[str, Any]) -> str:
    value = fields.get(DESCRIPTION, "")
    if (
        not isinstance(value, str)
        or len(value) > MAX_DESCRIPTION_CHARS
        or not is_storable(value)
    ):
        raise _invalid(
            f"欄 {DESCRIPTION}：{MAX_DESCRIPTION_CHARS} 文字までの文字にする"
        )
    return value


def _invalid(message: str) -> QataError:
    return QataError(Code.INVALID_POSITION_TABLE, message)
