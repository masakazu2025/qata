"""再生の前に、呼び出しをたどって、実行する操作を順に並べる（一つも実行する前に確かめる）。

I/O はしない。図や表は docs/design/procedure-call.md の CALL-RUN と CALL-PATH、
docs/design/procedure-run.md の RUN-CHECK、docs/design/procedure-values.md の VAL-RUN。
始めに読んだ手順の全体（名前をキーにした表）から、再生したときに実行する順に歩き、
当たった最初のものを、道筋つきの procedure_step_failed にする。
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any, cast

from ..errors import Code, QataError
from ..operations.execute import Step
from ..operations.model import names_text
from .calls import MAX_DEPTH, MAX_EXPANDED_OPERATIONS
from .definition import check_operation
from .model import OPERATION, Call, Procedure
from .references import Used, substitute
from .values import mismatch, mismatch_message, value_types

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
    """実行する操作と、そこまでの道筋（最後の一段が、この操作自身）。

    is_substituted は、参照を渡した値に置き換えた操作（値を出さない。VAL-HIDE）。
    """

    step: Step
    frames: tuple[Frame, ...]
    is_substituted: bool = False


def path_text(frames: tuple[Frame, ...]) -> str:
    """道筋を、一段ごとの文にして ` → ` でつなぐ（CALL-PATH-01）。"""
    return ARROW.join(
        f"手順 {one.procedure} の {one.number} 番目の操作（{one.operation}）"
        for one in frames
    )


class StepFailedError(QataError):
    """途中で止まった（procedure_step_failed）。

    frames は止まった操作までの道筋、reason は元の code、
    detail は元の説明（なければ空）。
    MCP は文（message）を使い、REST は欄を使う（docs/adr/0020）。
    """

    def __init__(self, frames: tuple[Frame, ...], reason: Code, detail: str) -> None:
        text = f"{path_text(frames)}で止まった：{reason}"
        if detail:
            text += f"\n{detail}"
        super().__init__(Code.PROCEDURE_STEP_FAILED, text)
        self.frames = frames
        self.reason = reason
        self.detail = detail


class RunStoppedError(StepFailedError):
    """再生を始めた後の止まり。再生した手順に書いた操作の個数も持つ。"""

    def __init__(self, failed: StepFailedError, operation_count: int) -> None:
        super().__init__(failed.frames, failed.reason, failed.detail)
        self.operation_count = operation_count


def step_failed(frames: tuple[Frame, ...], code: Code, message: str) -> StepFailedError:
    return StepFailedError(frames, code, message)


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
    values: Mapping[str, Any] | None = None,
) -> list[PlanStep]:
    """name の手順を再生したときに実行する操作の並び。確かめて当たれば、投げる。

    values は、name の手順に渡す値（パラメータと合うと確かめたもの）。参照を値に
    置き換えた後の操作を確かめる。

    呼ぶ手順が保存先で読めないときは、ValueError（internal_error。CALL-CAUSE-08）。
    """
    walk = _Walk(graph, key_names, unreadable)
    walk.visit(name, (), (name,), values or {})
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
        self,
        name: str,
        calls: tuple[Frame, ...],
        stack: tuple[str, ...],
        values: Mapping[str, Any],
    ) -> None:
        """手順の操作を先頭から順に見る。calls は、ここに来るまでの呼び出しの道筋。

        values は、この呼び出しで手順が受け取った値。
        """
        for number, operation in enumerate(self._graph[name].operations, start=1):
            here = (*calls, Frame(name, number, shown(operation)))
            replaced, used = substitute(operation, values)
            try:
                checked, _ = check_operation(replaced, self._key_names, {})
            except QataError as exc:
                raise step_failed(here, exc.code, _noted(exc.message, used)) from exc
            if isinstance(checked, Call):
                self._enter(checked, here, stack)
                continue
            if len(self.steps) >= MAX_EXPANDED_OPERATIONS:
                # 当たったことが分かる、一番内側の呼び出し（なければ、この操作）を指す
                over = f"実行する操作が {MAX_EXPANDED_OPERATIONS} 個を超える"
                raise step_failed(calls or here, Code.PROCEDURE_TOO_LARGE, over)
            self.steps.append(PlanStep(checked, here, bool(used)))

    def _enter(
        self, call: Call, here: tuple[Frame, ...], stack: tuple[str, ...]
    ) -> None:
        callee = call.name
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
        detail = mismatch(self._graph[callee].parameters, value_types(call.values))
        if detail:
            message = mismatch_message(callee, detail)
            raise step_failed(here, Code.PROCEDURE_VALUES_MISMATCH, message)
        self.visit(callee, here, (*stack, callee), call.values)


def _noted(message: str, used: tuple[Used, ...]) -> str:
    """置き換えた欄があれば、どのパラメータの値かを足す（値は書かない。VAL-RUN-07）。"""
    if not used:
        return message
    fields = "、".join(f"{field}（パラメータ {name}）" for field, name in used)
    return f"{message}\nパラメータの値を使った欄：{fields}"
