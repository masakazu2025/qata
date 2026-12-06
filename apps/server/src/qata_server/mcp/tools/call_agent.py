"""ツール call_agent。qata-agent の POST /call に、機能の名前と引数をそのまま渡す。"""

from __future__ import annotations

import logging
from typing import Any

from mcp.types import CallToolResult

from qata_server import log
from qata_server.agent.client import AgentClient
from qata_server.errors import Code, QataError
from qata_server.mcp import answers

logger = logging.getLogger(__name__)

NAME = "call_agent"

DESCRIPTION = (
    "qata-agent で機能を一つ実行して、結果を返す。"
    "引数は、機能の名前（function）と、"
    "その機能の引数（arguments。object。省くと {}）。\n\n"
    "呼べる機能：\n"
    "- take_screenshot：端末につないだすべてのモニターを合わせた画面を、"
    "PNG で一枚撮って画像で返す。arguments はなし（省くか {}）。\n\n"
    "機能の名前の誤りと、機能の引数の誤りは、qata-agent が断る。"
    "失敗は isError で、文の一行目が code、二行目から説明。"
)


async def run(
    client: AgentClient, function: str, arguments: dict[str, Any] | None
) -> CallToolResult:
    with log.context(operation=NAME):
        logger.info("受けた function=%s", function)
        try:
            result = answers.success(await client.call(function, arguments or {}))
        except Exception as error:
            code = error.code if isinstance(error, QataError) else Code.INTERNAL_ERROR
            with log.context(code=code):
                if isinstance(error, QataError):
                    logger.info("エラーを返す function=%s", function)
                else:
                    logger.exception("予期しない例外 function=%s", function)
            return answers.failure(error)
        logger.info("結果を返す function=%s", function)
        return result
