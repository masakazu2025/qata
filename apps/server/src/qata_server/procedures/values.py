"""渡す値 values の形と、呼ぶ手順のパラメータと合っているか。I/O はしない。

図や表は docs/design/procedure-values.md の VAL-RANGE-05〜07・VAL-ARGS・VAL-MATCH。
渡した値は、どの説明にも載せない（パラメータの名前だけ）。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, cast

from ..errors import Code, QataError
from ..operations.model import as_integer
from .parameters import INTEGER, STRING, Parameter, is_parameter_name
from .references import VALUES, check_reference

MAX_VALUE_CHARS = 500
MAX_SHOWN_NAMES = 20


def parse_values(
    value: object, parameters: Mapping[str, str] | None = None
) -> dict[str, Any]:
    """values の形を確かめる（VAL-ARGS）。誤っていれば invalid_arguments。

    parameters があれば（call_procedure）、値に呼ぶ側のパラメータの参照も書ける。
    None（run_procedure）なら、参照は受け付けない。
    """
    if not isinstance(value, dict):
        raise _invalid(f"{VALUES} は、パラメータの名前をキーにしたオブジェクトで渡す")
    given = cast("dict[str, Any]", value)
    for name, one in given.items():
        if not is_parameter_name(name):
            raise _invalid(f"{VALUES} のキーは、パラメータの名前にする")
        if parameters is not None and isinstance(one, dict):
            check_reference(f"{VALUES} の {name}", cast("object", one), parameters)
        elif not _is_literal(one):
            kinds = "整数" if parameters is None else "整数か、パラメータの参照"
            raise _invalid(
                f"{VALUES} のパラメータ {name} の値は、"
                f"{MAX_VALUE_CHARS} 文字までの文字か{kinds}で渡す"
            )
    return given


def value_types(
    values: Mapping[str, Any], parameters: Mapping[str, str] | None = None
) -> dict[str, str]:
    """確かめ済みの values の、名前から値の種類。

    参照は、参照する呼ぶ側のパラメータ（parameters）の種類にする。
    """
    found: dict[str, str] = {}
    for name, one in values.items():
        if isinstance(one, dict):
            reference = cast("dict[str, str]", one)["parameter"]
            found[name] = (parameters or {})[reference]
        else:
            found[name] = STRING if isinstance(one, str) else INTEGER
    return found


def mismatch(expected: Sequence[Parameter], actual: Mapping[str, str]) -> str:
    """呼ぶ手順のパラメータと、渡す値の種類を比べる。合っていれば空の文字（VAL-MATCH）。

    足りない・種類が違う・余るの順に、当たったものを全部書く。
    """
    names = {one.name for one in expected}
    found = [
        ("足りない", [p.name for p in expected if p.name not in actual]),
        (
            "種類が違う",
            [p.name for p in expected if p.name in actual and actual[p.name] != p.type],
        ),
        ("余る", [name for name in actual if name not in names]),
    ]
    return "、".join(f"{kind}：{_listed(some)}" for kind, some in found if some)


def mismatch_message(procedure: str, detail: str) -> str:
    return f"手順 {procedure} の parameters と values が合わない（{detail}）"


def _listed(names: Sequence[str]) -> str:
    # 余る値の名前は呼ぶ側が決めるので、数を切る（一つは 32 文字まで）
    text = ", ".join(names[:MAX_SHOWN_NAMES])
    if len(names) > MAX_SHOWN_NAMES:
        text += f" ほか {len(names) - MAX_SHOWN_NAMES} 個"
    return text


def _is_literal(value: object) -> bool:
    if isinstance(value, str):
        return len(value) <= MAX_VALUE_CHARS
    return as_integer(value) is not None


def _invalid(message: str) -> QataError:
    return QataError(Code.INVALID_ARGUMENTS, message)
