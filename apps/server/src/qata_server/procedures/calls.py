"""保存のときの、呼び出しの確かめ（呼ぶ手順がある・循環しない・大きすぎない・値が合う）。

I/O はしない。

図や表は docs/design/procedure-call.md の CALL-CHECK と CALL-SIZE、
docs/design/procedure-values.md の VAL-SAVE。
手順の全体（名前をキーにした表。呼び出しは名前）を受け、当たれば QataError を投げる。
"""

from __future__ import annotations

from collections.abc import Mapping

from ..errors import Code, QataError
from .model import ARGUMENTS, Procedure, call_name
from .parameters import types_of
from .references import VALUES
from .values import mismatch, mismatch_message, value_types

MAX_DEPTH = 5
MAX_EXPANDED_OPERATIONS = 1000

Graph = Mapping[str, Procedure]


def calls_of(procedure: Procedure) -> list[tuple[int, str]]:
    """手順に書いた呼び出しの、（番号、呼ぶ手順の名前）の並び。"""
    found: list[tuple[int, str]] = []
    for number, operation in enumerate(procedure.operations, start=1):
        callee = call_name(operation)
        if callee is not None:
            found.append((number, callee))
    return found


def callers_by_name(graph: Graph) -> dict[str, set[str]]:
    """手順の名前から、それを直接呼んでいる手順の名前の集まり。"""
    callers: dict[str, set[str]] = {}
    for name, procedure in graph.items():
        for _, callee in calls_of(procedure):
            callers.setdefault(callee, set()).add(name)
    return callers


def direct_callers(graph: Graph, name: str) -> list[str]:
    """名前の手順を直接呼んでいる手順の名前。名前のコードポイントの順（CALL-DEL-01）。"""
    return sorted(callers_by_name(graph).get(name, set()) - {name})


def check_calls(
    root: Procedure, graph: Graph, unreadable: frozenset[str] = frozenset()
) -> None:
    """保存する手順 root を、今ある手順 graph の上で確かめる（CALL-CHECK）。

    順に、呼ぶ手順がある・循環しない・大きすぎない・値が合う。
    最初に当たったものだけを投げる。
    """
    whole = {**graph, root.name: root}  # 保存する自分の名前も、あるものとして見る
    # 直す手順の名前は、読めなくても置き換えるので、読めない手順から除く
    _check_exists(root, whole, unreadable - {root.name})
    _check_cycle(root, whole)
    _check_size(root, whole)
    _check_values(root, whole)


def _check_exists(root: Procedure, graph: Graph, unreadable: frozenset[str]) -> None:
    for number, callee in calls_of(root):
        if callee in unreadable:
            raise ValueError(
                "呼ぶ手順が保存先で読めない"
            )  # internal_error（CALL-CAUSE-08）
        if callee not in graph:
            raise QataError(
                Code.PROCEDURE_NOT_FOUND,
                f"operations の {number} 番目の操作：呼ぶ手順 {callee} がない",
            )


def _check_cycle(root: Procedure, graph: Graph) -> None:
    for number, callee in calls_of(root):
        way = _way_to(callee, root.name, graph, set())
        if way is not None:
            names = " → ".join([root.name, *way])
            raise QataError(
                Code.PROCEDURE_CALL_CYCLE,
                f"operations の {number} 番目の操作：呼び出しが循環する：{names}",
            )


def _way_to(
    current: str, target: str, graph: Graph, seen: set[str]
) -> list[str] | None:
    """current から呼び出しをたどって target に着く道筋（current から target まで）。"""
    if current == target:
        return [current]
    if current in seen or current not in graph:  # 読めない手順は、たどれない
        return None
    seen.add(current)
    for _, callee in calls_of(graph[current]):
        way = _way_to(callee, target, graph, seen)
        if way is not None:
            return [current, *way]
    return None


def _check_values(root: Procedure, graph: Graph) -> None:
    """call_procedure の values が、呼ぶ手順のパラメータと合うか（番号の小さい順）。

    root を呼んでいる手順の values は見ない（直しを断らない。VAL-SAVE-03）。
    """
    own = types_of(root.parameters)
    for number, callee in calls_of(root):
        values = root.operations[number - 1][ARGUMENTS].get(VALUES, {})
        detail = mismatch(graph[callee].parameters, value_types(values, own))
        if detail:
            raise QataError(
                Code.PROCEDURE_VALUES_MISMATCH,
                f"operations の {number} 番目の操作："
                f"{mismatch_message(callee, detail)}",
            )


def _check_size(root: Procedure, graph: Graph) -> None:
    """root と、root を呼び出しをたどって呼ぶ手順のどれかが大きすぎれば断る。"""
    callers = callers_by_name(graph)
    affected = {root.name}
    pending = [root.name]
    while pending:
        for caller in callers.get(pending.pop(), set()) - affected:
            affected.add(caller)
            pending.append(caller)
    memo: dict[str, tuple[int, int]] = {}
    for name in sorted(affected):
        depth, count = _measure(name, graph, memo)
        if depth > MAX_DEPTH:
            raise QataError(
                Code.PROCEDURE_TOO_LARGE,
                f"手順 {name} を展開すると、入れ子の深さが {depth} 段になる"
                f"（{MAX_DEPTH} 段まで）",
            )
        if count > MAX_EXPANDED_OPERATIONS:
            raise QataError(
                Code.PROCEDURE_TOO_LARGE,
                f"手順 {name} を展開すると、実行する操作が {count} 個になる"
                f"（{MAX_EXPANDED_OPERATIONS} 個まで）",
            )


def _measure(
    name: str, graph: Graph, memo: dict[str, tuple[int, int]]
) -> tuple[int, int]:
    """手順を展開したときの、入れ子の深さと、実行する操作の個数。

    個数は、call_procedure を除いて数える。
    """
    if name in memo:
        return memo[name]
    if (
        name not in graph
    ):  # 読めない手順は、深さ 1・操作 1 個として数える（CALL-CAUSE-08）
        return 1, 1
    depth, count = 1, 0
    for operation in graph[name].operations:
        callee = call_name(operation)
        if callee is None:
            count += 1
            continue
        inner_depth, inner_count = _measure(callee, graph, memo)
        depth = max(depth, inner_depth + 1)
        count += inner_count
    memo[name] = (depth, count)
    return depth, count
