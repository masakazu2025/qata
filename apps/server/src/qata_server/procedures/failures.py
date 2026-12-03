"""手順の振る舞いが投げる QataError の組み立て（説明の文）。I/O はしない。"""

from __future__ import annotations

from ..errors import Code, QataError
from ..names import is_valid_name


def not_found(name: str) -> QataError:
    """名前は、決まりに合うものだけ載せる（PROC-RANGE-07）。"""
    if is_valid_name(name):
        return QataError(Code.PROCEDURE_NOT_FOUND, f"手順 {name} がない")
    return QataError(
        Code.PROCEDURE_NOT_FOUND, "その名前の手順はない（名前の決まりに合わない）"
    )


def already_exists(name: str) -> QataError:
    return QataError(Code.PROCEDURE_ALREADY_EXISTS, f"手順 {name} がもうある")


MAX_SHOWN_CALLERS = 20


def in_use(name: str, callers: list[str]) -> QataError:
    """呼んでいる手順の名前を、コードポイントの順に並べる（多いときは切る。CALL-DEL-02）。"""
    shown = "、".join(f"「{one}」" for one in callers[:MAX_SHOWN_CALLERS])
    if len(callers) > MAX_SHOWN_CALLERS:
        shown += f" ほか {len(callers) - MAX_SHOWN_CALLERS} 個"
    return QataError(
        Code.PROCEDURE_IN_USE,
        f"手順 {name} は、ほかの手順から呼ばれている（呼んでいる手順：{shown}）",
    )
