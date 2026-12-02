"""再生の前に、呼び出しをたどって、実行する操作を順に並べる（一つも実行する前に確かめる）。

I/O はしない。図や表は docs/design/procedure-call.md の CALL-RUN と CALL-PATH、
docs/design/procedure-run.md の RUN-CHECK。
始めに読んだ手順の全体（名前をキーにした表）から、再生したときに実行する順に歩き、
当たった最初のものを、道筋つきの procedure_step_failed にする。
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import cast

from ..errors import Code, QataError
from ..operations.execute import Step
from ..operations.model import names_text
from .calls import MAX_DEPTH, MAX_EXPANDED_OPERATIONS
from .definition import check_operation
from .model import OPERATION, Call, Procedure

# 一段ごとのつなぎ（CALL-PATH-01）
ARROW = " → "


@dataclass(frozen=True)
class Frame:
    """道筋の一段：どの手順の、何番目の、どの操作か。"""

    procedure: str
    number: int
    operation: str


@dataclass(frozen=True)
class PlanStep:
    """実行する操作と、そこまでの道筋（最後の一段が、この操作自身）。"""

    step: Step
    frames: tuple[Frame, ...]


def path_text(frames: tuple[Frame, ...]) -> str:
    """道筋を、一段ごとの文にして ` → ` でつなぐ（CALL-PATH-01）。"""
    return ARROW.join(
        f"手順 {one.procedure} の {one.number} 番目の操作（{one.operation}）"
        for one in frames
    )


def step_failed(frames: tuple[Frame, ...], code: Code, message: str) -> QataError:
    text = f"{path_text(frames)}で止まった：{code}"
    if message:
        text += f"\n{message}"
    return QataError(Code.PROCEDURE_STEP_FAILED, text)


def shown(operation: object) -> str:
    """止まった操作の名前。保存した中身が決まりから外れていても、短く出す。"""
    if isinstance(operation, dict):
        fields = cast("dict[str, object]", operation)
        value = fields.get(OPERATION)
        if isinstance(value, str):
            return names_text([value])
    return "不明"


def build_plan(
    name: str,
    graph: Mapping[str, Procedure],
    key_names: Collection[str],
    unreadable: frozenset[str] = frozenset(),
) -> list[PlanStep]:
    """name の手順を再生したときに実行する操作の並び。確かめて当たれば、投げる。

    呼ぶ手順が保存先で読めないときは、ValueError（internal_error。CALL-CAUSE-08）。
    """
    walk = _Walk(graph, key_names, unreadable)
    walk.visit(name, (), (name,))
    return walk.steps


class _Walk:
    def __init__(
        self,
        graph: Mapping[str, Procedure],
        key_names: Collection[str],
        unreadable: frozenset[str],
    ) -> None:
        self._graph = graph
        self._unreadable = unreadable
        self._key_names = key_names
        self.steps: list[PlanStep] = []

    def visit(
        self, name: str, calls: tuple[Frame, ...], stack: tuple[str, ...]
    ) -> None:
        """手順の操作を先頭から順に見る。calls は、ここに来るまでの呼び出しの道筋。"""
        for number, operation in enumerate(self._graph[name].operations, start=1):
            here = (*calls, Frame(name, number, shown(operation)))
            try:
                checked, _ = check_operation(operation, self._key_names)
            except QataError as exc:
                raise step_failed(here, exc.code, exc.message) from exc
            if isinstance(checked, Call):
                self._enter(checked.name, here, stack)
                continue
            if len(self.steps) >= MAX_EXPANDED_OPERATIONS:
                # 当たったことが分かる、一番内側の呼び出し（なければ、この操作）を指す
                over = f"実行する操作が {MAX_EXPANDED_OPERATIONS} 個を超える"
                raise step_failed(calls or here, Code.PROCEDURE_TOO_LARGE, over)
            self.steps.append(PlanStep(checked, here))

    def _enter(
        self, callee: str, here: tuple[Frame, ...], stack: tuple[str, ...]
    ) -> None:
        if callee in self._unreadable:
            raise ValueError("呼ぶ手順が保存先で読めない")
        if callee not in self._graph:
            raise step_failed(
                here, Code.PROCEDURE_NOT_FOUND, f"呼ぶ手順 {callee} がない"
            )
        if callee in stack:
            way = ARROW.join([*stack[stack.index(callee) :], callee])
            raise step_failed(
                here, Code.PROCEDURE_CALL_CYCLE, f"呼び出しが循環する：{way}"
            )
        if len(stack) >= MAX_DEPTH:
            deep = f"入れ子の深さが {len(stack) + 1} 段になる（{MAX_DEPTH} 段まで）"
            raise step_failed(here, Code.PROCEDURE_TOO_LARGE, deep)
        self.visit(callee, here, (*stack, callee))
