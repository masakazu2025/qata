"""道具の結果で返すエラーの code。一覧は contracts/qata-server/mcp.md と README.md。"""

from __future__ import annotations

from enum import StrEnum


class Code(StrEnum):
    # 契約（contracts/qata-server/mcp.md）にあるもの
    AGENT_UNREACHABLE = "agent_unreachable"
    SCREENSHOT_FAILED = "screenshot_failed"
    INTERNAL_ERROR = "internal_error"
    # 担当が仮に足したもの（docs/adr/0002-error-codes.md）
    AGENT_TIMEOUT = "agent_timeout"
    AGENT_ERROR = "agent_error"
    INVALID_ARGUMENTS = "invalid_arguments"


class QataError(Exception):
    """qata-server の中身が投げる例外の基底。code と、人が読める説明を持つ。"""

    def __init__(self, code: Code, message: str = "") -> None:
        super().__init__(f"{code}: {message}" if message else str(code))
        self.code = code
        self.message = message
