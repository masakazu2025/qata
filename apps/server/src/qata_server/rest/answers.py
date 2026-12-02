"""REST のエンドポイントに共通の部分：ログを出し、例外を code の Problem に変える。

図や表は docs/design/rest-api.md の REST-LOG と「失敗の原因」。
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

from starlette.requests import ClientDisconnect
from starlette.responses import Response

from .. import log
from ..errors import HTTP_PROBLEMS, Code, http_status, to_code
from ..problem import problem_response
from ..procedures.names import is_valid_name

logger = logging.getLogger(__name__)

# 呼んだ側の接続が切れた後に返す、形だけの応答の状態。届かない
NOT_DELIVERED = 204


async def answer(
    operation: str,
    handle: Callable[[], Awaitable[Response]],
    procedure: str | None = None,
) -> Response:
    """handle() を実行する。operation は、同じ中身の MCP のツールの名前（ログの文脈）。

    procedure は呼ばれた手順の名前。名前の決まりに合うものだけ、ログの文脈に入れる。
    """
    shown = {"procedure": procedure} if procedure and is_valid_name(procedure) else {}
    with log.add_context(operation=operation, **shown):
        logger.info("REST が呼ばれた")
        try:
            return await handle()
        except ClientDisconnect:
            logger.info("本文を読む前に接続が切れた")
            return Response(status_code=NOT_DELIVERED)
        except Exception as exc:  # ここで受け止め、どの例外も Problem に変える
            return _problem(exc)


def _problem(exc: Exception) -> Response:
    code, message = to_code(exc)
    if code not in HTTP_PROBLEMS:
        code = Code.INTERNAL_ERROR
    _, title = HTTP_PROBLEMS[code]
    status = http_status(code, exc)
    with log.add_context(code=code):
        if code == Code.INTERNAL_ERROR:
            # 例外のスタックは、ここで一回だけ出す。応答には中の様子を出さない
            logger.error("REST で予期しないエラー", exc_info=exc)
            return problem_response(status, code, title)
        logger.info("REST がエラーを返した")
        return problem_response(status, code, title, detail=message)
