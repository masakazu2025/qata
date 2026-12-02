"""手順のパラメータ（呼ばれるときに受け取る値の名前と種類）。I/O はしない。

図や表は docs/design/procedure-values.md の VAL-RANGE-01〜04 と VAL-DEF。
形の正は contracts/schemas/procedure.schema.json の parameters。
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, cast

from ..errors import Code, QataError
from ..operations.model import names_text

STRING = "string"
INTEGER = "integer"
PARAMETER_TYPES = (STRING, INTEGER)
PARAMETER_NAME_PATTERN = r"^[a-z][a-z0-9_]{0,31}$"
MAX_PARAMETERS = 20
MAX_PARAMETER_DESCRIPTION_CHARS = 200

_FIELDS = ("name", "type", "description")


@dataclass(frozen=True)
class Parameter:
    """パラメータ一つ。description は、省いたら None（空の文字と区別する）。"""

    name: str
    type: str
    description: str | None = None

    def as_dict(self) -> dict[str, str]:
        """保存し、get_procedure で返す形。省いた description は出さない。"""
        body = {"name": self.name, "type": self.type}
        if self.description is not None:
            body["description"] = self.description
        return body


def is_parameter_name(value: object) -> bool:
    # fullmatch にする（$ は、末尾の改行の前にも合う）
    return isinstance(value, str) and bool(
        re.fullmatch(PARAMETER_NAME_PATTERN[1:-1], value)
    )


def types_of(parameters: tuple[Parameter, ...]) -> dict[str, str]:
    """パラメータの名前から種類。"""
    return {one.name: one.type for one in parameters}


def parse_parameters(value: object) -> tuple[Parameter, ...]:
    """parameters の形を確かめる（VAL-DEF）。誤っていれば invalid_arguments。

    番号の小さいパラメータから順に見る。渡した値は、説明に載せない。
    """
    if not isinstance(value, list):
        raise _invalid("parameters は、パラメータの並びで渡す")
    items = cast("list[object]", value)
    if not 1 <= len(items) <= MAX_PARAMETERS:
        raise _invalid(f"parameters は、1〜{MAX_PARAMETERS} 個にする")
    found: dict[str, Parameter] = {}
    for number, item in enumerate(items, start=1):
        try:
            one = _parse_one(item)
            if one.name in found:
                raise _invalid("name が、前のパラメータと重なっている")
        except QataError as exc:
            raise _invalid(
                f"parameters の {number} 番目のパラメータ：{exc.message}"
            ) from exc
        found[one.name] = one
    return tuple(found.values())


def _parse_one(item: object) -> Parameter:
    if not isinstance(item, dict):
        raise _invalid("name と type を持つオブジェクトで渡す")
    fields = cast("Mapping[str, Any]", item)
    others = sorted(str(key) for key in fields if key not in _FIELDS)
    if others:
        raise _invalid(f"取らない欄：{names_text(others)}")
    missing = [key for key in ("name", "type") if key not in fields]
    if missing:
        raise _invalid(f"欄 {', '.join(missing)} が要る")
    name, kind = fields["name"], fields["type"]
    if not is_parameter_name(name):
        raise _invalid(
            "name は、英小文字で始め、英小文字・数字・_ だけの 1〜32 文字にする"
        )
    if kind not in PARAMETER_TYPES:
        raise _invalid(f"type は、{' か '.join(PARAMETER_TYPES)} にする")
    description = fields.get("description")
    if "description" in fields and (
        not isinstance(description, str)
        or len(description) > MAX_PARAMETER_DESCRIPTION_CHARS
    ):
        raise _invalid(
            f"description は、{MAX_PARAMETER_DESCRIPTION_CHARS} 文字までの文字で渡す"
        )
    return Parameter(cast("str", name), kind, description)


def _invalid(message: str) -> QataError:
    return QataError(Code.INVALID_ARGUMENTS, message)
