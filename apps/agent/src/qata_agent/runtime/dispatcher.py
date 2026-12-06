"""ディスパッチャー。どの呼び出しも、ここを通ってから機能を実行する（docs/design/call.md）。

状態を持たない。
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from ..core.feature import Feature
from ..core.problem import InvalidArgumentsError, UnknownFunctionError
from . import log

logger = logging.getLogger(__name__)


class Dispatcher:
    def __init__(self, features: Mapping[str, Feature]) -> None:
        self._features = features

    def dispatch(self, function: str, arguments: dict[str, Any]) -> object:
        """名前と引数を確かめて実行する。断るなら QataError を投げ、機能は呼ばない。"""
        feature = self._features.get(function)
        if feature is None:  # CALL-RULE-05
            raise UnknownFunctionError(
                f"知らない機能の名前: 呼べる機能は {', '.join(sorted(self._features))}"
            )
        try:
            parsed = feature.arguments.model_validate(arguments)
        except ValidationError as e:  # CALL-RULE-06
            raise InvalidArgumentsError(f"引数が誤っている（{describe(e)}）") from None
        with log.context(operation=function):
            logger.info("execute function=%s", function)  # CALL-SEQ-01
            return feature.run(parsed)


def describe(error: ValidationError) -> str:
    """何が誤りかを、欄の名前と種類だけで書く。送られた値は載せない。

    本文の全体が誤っている（欄の名前がない）ときは「(全体)」と書く。
    """
    return "、".join(
        f"{'.'.join(str(p) for p in e['loc']) or '(全体)'}: {e['type']}"
        for e in error.errors()
    )
