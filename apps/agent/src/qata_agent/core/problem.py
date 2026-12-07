"""エラーの形（契約の problem）と、例外を契約の code に変える表（ここ一か所）。"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Code(StrEnum):
    INVALID_REQUEST = "invalid_request"
    UNSUPPORTED_MEDIA_TYPE = "unsupported_media_type"
    ORIGIN_NOT_ALLOWED = "origin_not_allowed"
    UNKNOWN_FUNCTION = "unknown_function"
    INVALID_ARGUMENTS = "invalid_arguments"
    SCREENSHOT_FAILED = "screenshot_failed"
    KEY_INPUT_FAILED = "key_input_failed"
    POSITION_OUT_OF_SCREEN = "position_out_of_screen"
    TOUCH_INPUT_FAILED = "touch_input_failed"
    INVALID_PATH = "invalid_path"
    FILE_NOT_FOUND = "file_not_found"
    DIRECTORY_NOT_FOUND = "directory_not_found"
    FILE_ACCESS_DENIED = "file_access_denied"
    FILE_TOO_LARGE = "file_too_large"
    TEXT_DECODE_FAILED = "text_decode_failed"
    FILE_READ_FAILED = "file_read_failed"
    PATH_IS_DIRECTORY = "path_is_directory"
    TEXT_ENCODE_FAILED = "text_encode_failed"
    FILE_WRITE_FAILED = "file_write_failed"
    COMMAND_NOT_FOUND = "command_not_found"
    COMMAND_TIMED_OUT = "command_timed_out"
    COMMAND_START_FAILED = "command_start_failed"
    INTERNAL_ERROR = "internal_error"


# code ごとの（状態コード, title）。契約の「エラーの code の一覧」と同じ
_TABLE: dict[Code, tuple[int, str]] = {
    Code.INVALID_REQUEST: (400, "Invalid request"),
    Code.UNSUPPORTED_MEDIA_TYPE: (415, "Unsupported media type"),
    Code.ORIGIN_NOT_ALLOWED: (403, "Origin not allowed"),
    Code.UNKNOWN_FUNCTION: (404, "Unknown function"),
    Code.INVALID_ARGUMENTS: (400, "Invalid arguments"),
    Code.SCREENSHOT_FAILED: (500, "Screenshot failed"),
    Code.KEY_INPUT_FAILED: (500, "Key input failed"),
    Code.POSITION_OUT_OF_SCREEN: (400, "Position out of screen"),
    Code.TOUCH_INPUT_FAILED: (500, "Touch input failed"),
    Code.INVALID_PATH: (400, "Invalid path"),
    Code.FILE_NOT_FOUND: (404, "File not found"),
    Code.DIRECTORY_NOT_FOUND: (404, "Directory not found"),
    Code.FILE_ACCESS_DENIED: (403, "File access denied"),
    Code.FILE_TOO_LARGE: (400, "File too large"),
    Code.TEXT_DECODE_FAILED: (400, "Text decode failed"),
    Code.FILE_READ_FAILED: (500, "File read failed"),
    Code.PATH_IS_DIRECTORY: (400, "Path is directory"),
    Code.TEXT_ENCODE_FAILED: (400, "Text encode failed"),
    Code.FILE_WRITE_FAILED: (500, "File write failed"),
    Code.COMMAND_NOT_FOUND: (404, "Command not found"),
    Code.COMMAND_TIMED_OUT: (500, "Command timed out"),
    Code.COMMAND_START_FAILED: (500, "Command start failed"),
    Code.INTERNAL_ERROR: (500, "Internal error"),
}

INTERNAL_DETAIL = "予期しないエラーが起きた。qata-agent のログを見る"


class QataError(Exception):
    """契約の code を持つ例外。HTTP の状態や応答の形は知らない。"""

    code: Code = Code.INTERNAL_ERROR

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class OriginNotAllowedError(QataError):
    code = Code.ORIGIN_NOT_ALLOWED


class UnsupportedMediaTypeError(QataError):
    code = Code.UNSUPPORTED_MEDIA_TYPE


class InvalidRequestError(QataError):
    code = Code.INVALID_REQUEST


class UnknownFunctionError(QataError):
    code = Code.UNKNOWN_FUNCTION


class InvalidArgumentsError(QataError):
    code = Code.INVALID_ARGUMENTS


class ScreenshotFailedError(QataError):
    code = Code.SCREENSHOT_FAILED


class KeyInputFailedError(QataError):
    code = Code.KEY_INPUT_FAILED


class PositionOutOfScreenError(QataError):
    code = Code.POSITION_OUT_OF_SCREEN


class TouchInputFailedError(QataError):
    code = Code.TOUCH_INPUT_FAILED


class InvalidPathError(QataError):
    code = Code.INVALID_PATH


class NoSuchFileError(QataError):
    code = Code.FILE_NOT_FOUND


class NoSuchDirectoryError(QataError):
    code = Code.DIRECTORY_NOT_FOUND


class FileAccessDeniedError(QataError):
    code = Code.FILE_ACCESS_DENIED


class FileTooLargeError(QataError):
    code = Code.FILE_TOO_LARGE


class TextDecodeFailedError(QataError):
    code = Code.TEXT_DECODE_FAILED


class FileReadFailedError(QataError):
    code = Code.FILE_READ_FAILED


class PathIsDirectoryError(QataError):
    code = Code.PATH_IS_DIRECTORY


class TextEncodeFailedError(QataError):
    code = Code.TEXT_ENCODE_FAILED


class FileWriteFailedError(QataError):
    code = Code.FILE_WRITE_FAILED


class CommandNotFoundError(QataError):
    code = Code.COMMAND_NOT_FOUND


class CommandTimedOutError(QataError):
    code = Code.COMMAND_TIMED_OUT


class CommandStartFailedError(QataError):
    code = Code.COMMAND_START_FAILED


@dataclass(frozen=True)
class Problem:
    status: int
    body: dict[str, str | int]


def to_problem(error: Exception) -> Problem:
    """例外を応答にする。QataError 以外は internal_error にし、中の様子を載せない。"""
    if isinstance(error, QataError):
        code, detail = error.code, error.detail
    else:
        code, detail = Code.INTERNAL_ERROR, INTERNAL_DETAIL
    status, title = _TABLE[code]
    body: dict[str, str | int] = {
        "type": "about:blank",
        "title": title,
        "status": status,
        "code": code.value,
        "detail": detail,
    }
    return Problem(status, body)
