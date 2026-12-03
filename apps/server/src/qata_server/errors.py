"""エラーの code の一覧と、例外を契約の code に変える表（アプリに一か所）。

code の一覧は contracts/qata-server/mcp.md と contracts/README.md を正にする。
中身は QataError を投げ、口（MCP の道具・HTTP の口）がここの表で code と説明に変え、
結果の形（MCP の結果・Problem）にする。このモジュールは I/O も口の形も知らない。
"""

from __future__ import annotations

from enum import StrEnum
from http import HTTPStatus


class Code(StrEnum):
    # 道具の結果で返すもの。契約（contracts/qata-server/mcp.md）にあるもの
    AGENT_UNREACHABLE = "agent_unreachable"
    SCREENSHOT_FAILED = "screenshot_failed"
    INPUT_FAILED = "input_failed"
    POSITION_OUT_OF_SCREEN = "position_out_of_screen"
    INTERNAL_ERROR = "internal_error"
    PROCEDURE_NOT_FOUND = "procedure_not_found"
    PROCEDURE_ALREADY_EXISTS = "procedure_already_exists"
    PROCEDURE_STEP_FAILED = "procedure_step_failed"
    PROCEDURE_RUNNING = "procedure_running"
    PROCEDURE_CALL_CYCLE = "procedure_call_cycle"
    PROCEDURE_TOO_LARGE = "procedure_too_large"
    PROCEDURE_IN_USE = "procedure_in_use"
    PROCEDURE_VALUES_MISMATCH = "procedure_values_mismatch"
    POSITION_TABLE_FILE_UNREADABLE = "position_table_file_unreadable"
    INVALID_POSITION_TABLE = "invalid_position_table"
    POSITION_TABLE_NOT_FOUND = "position_table_not_found"
    SCREEN_STATE_NOT_FOUND = "screen_state_not_found"
    ELEMENT_NOT_FOUND = "element_not_found"
    # 担当が仮に足したもの（docs/adr/0002-error-codes.md）
    AGENT_TIMEOUT = "agent_timeout"
    AGENT_ERROR = "agent_error"
    INVALID_ARGUMENTS = "invalid_arguments"
    # HTTP の口で返す、アプリ共通のもの（contracts/README.md）
    NOT_FOUND = "not_found"
    METHOD_NOT_ALLOWED = "method_not_allowed"
    CLIENT_NOT_ALLOWED = "client_not_allowed"
    # REST と画面のファイルで返すもの（contracts/qata-server/openapi.yaml）
    HOST_NOT_ALLOWED = "host_not_allowed"
    ORIGIN_NOT_ALLOWED = "origin_not_allowed"
    UNSUPPORTED_MEDIA_TYPE = "unsupported_media_type"


class QataError(Exception):
    """qata-server の中身が投げる例外の基底。code と、人が読める説明を持つ。"""

    def __init__(self, code: Code, message: str = "") -> None:
        super().__init__(f"{code}: {message}" if message else str(code))
        self.code = code
        self.message = message


class CalleeNotFoundError(QataError):
    """保存する手順の call_procedure の呼ぶ手順がない。

    code は procedure_not_found のままで、HTTP の状態だけが違う（http_status）。
    """

    def __init__(self, message: str) -> None:
        super().__init__(Code.PROCEDURE_NOT_FOUND, message)


def to_code(exc: Exception) -> tuple[Code, str]:
    """例外を、契約の code と説明に変える。

    予期しない例外は internal_error にし、中の様子が漏れないよう説明を付けない
    （docs/design/take-screenshot.md の SHOT-CAUSE-04）。
    """
    if isinstance(exc, QataError):
        return exc.code, exc.message
    return Code.INTERNAL_ERROR, ""


# HTTP の口のエラー（docs/design/mcp-endpoint.md）。同じ code なら同じ title にする。
# FastAPI の 404・405 を置き換えるもの（app.py）。ほかの状態は FastAPI の既定のまま
ROUTING_PROBLEMS: dict[int, tuple[Code, str]] = {
    HTTPStatus.NOT_FOUND: (Code.NOT_FOUND, "Not Found"),
    HTTPStatus.METHOD_NOT_ALLOWED: (Code.METHOD_NOT_ALLOWED, "Method Not Allowed"),
}
# 同じ端末でない相手を断るもの（loopback.py）
CLIENT_NOT_ALLOWED = (
    HTTPStatus.FORBIDDEN,
    Code.CLIENT_NOT_ALLOWED,
    "Client not allowed",
)
# REST のエンドポイントと browser_guard.py が Problem で返すもの。
# ここにない code は internal_error にする（rest/answers.py）
HTTP_PROBLEMS: dict[Code, tuple[HTTPStatus, str]] = {
    Code.INVALID_ARGUMENTS: (HTTPStatus.BAD_REQUEST, "Invalid arguments"),
    Code.ORIGIN_NOT_ALLOWED: (HTTPStatus.FORBIDDEN, "Origin not allowed"),
    Code.PROCEDURE_NOT_FOUND: (HTTPStatus.NOT_FOUND, "Procedure not found"),
    Code.PROCEDURE_RUNNING: (HTTPStatus.CONFLICT, "Procedure running"),
    Code.PROCEDURE_ALREADY_EXISTS: (HTTPStatus.CONFLICT, "Procedure already exists"),
    Code.PROCEDURE_IN_USE: (HTTPStatus.CONFLICT, "Procedure in use"),
    Code.PROCEDURE_CALL_CYCLE: (
        HTTPStatus.UNPROCESSABLE_ENTITY,
        "Procedure call cycle",
    ),
    Code.PROCEDURE_TOO_LARGE: (
        HTTPStatus.UNPROCESSABLE_ENTITY,
        "Procedure too large",
    ),
    Code.UNSUPPORTED_MEDIA_TYPE: (
        HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
        "Unsupported media type",
    ),
    Code.HOST_NOT_ALLOWED: (HTTPStatus.MISDIRECTED_REQUEST, "Host not allowed"),
    Code.PROCEDURE_VALUES_MISMATCH: (
        HTTPStatus.UNPROCESSABLE_ENTITY,
        "Procedure values mismatch",
    ),
    Code.INTERNAL_ERROR: (HTTPStatus.INTERNAL_SERVER_ERROR, "Internal Server Error"),
}


def http_status(code: Code, exc: Exception) -> HTTPStatus:
    """code の HTTP の状態。code は HTTP_PROBLEMS にあるもの。

    procedure_not_found は、パスの手順がなければ 404、本文の呼ぶ手順がなければ 422。
    """
    if isinstance(exc, CalleeNotFoundError):
        return HTTPStatus.UNPROCESSABLE_ENTITY
    return HTTP_PROBLEMS[code][0]
