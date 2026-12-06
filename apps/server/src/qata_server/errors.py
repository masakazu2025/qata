"""エラーのコードの一覧と、例外を MCP の結果の文に変える表（ここ一か所）。

結果の文は、一行目が code、二行目から説明。
"""

from __future__ import annotations

from enum import StrEnum

INTERNAL_DETAIL = "予期しないエラーが起きた。qata-server のログを見る"


class Code(StrEnum):
    AGENT_UNREACHABLE = "agent_unreachable"
    AGENT_TIMEOUT = "agent_timeout"
    AGENT_BAD_RESPONSE = "agent_bad_response"
    INVALID_ARGUMENTS = "invalid_arguments"
    INTERNAL_ERROR = "internal_error"


class QataError(Exception):
    """code を持つ例外。MCP の結果の形は知らない。

    code は、qata-server が自分で返すもの（Code）のほか、qata-agent が返した契約の code
    （qata-server は意味を見ずにそのまま通す）も入る。
    """

    code: str = Code.INTERNAL_ERROR

    def __init__(self, detail: str, code: str | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        if code is not None:
            self.code = code


class AgentUnreachableError(QataError):
    code = Code.AGENT_UNREACHABLE


class AgentTimeoutError(QataError):
    code = Code.AGENT_TIMEOUT


class AgentBadResponseError(QataError):
    code = Code.AGENT_BAD_RESPONSE


class InvalidArgumentsError(QataError):
    code = Code.INVALID_ARGUMENTS


class AgentProblemError(QataError):
    """qata-agent が Problem Details で返したエラー。code と detail はそのまま通す。"""


def to_text(error: Exception) -> str:
    """例外を結果の文にする。

    QataError 以外は internal_error にし、中の様子を載せない。
    """
    if isinstance(error, QataError):
        return f"{error.code}\n{error.detail}"
    return f"{Code.INTERNAL_ERROR}\n{INTERNAL_DETAIL}"
