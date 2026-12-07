import pytest

from qata_agent.core.files import MAX_FILE_BYTES
from qata_agent.core.problem import (
    FileAccessDeniedError,
    FileReadFailedError,
    FileTooLargeError,
    InvalidPathError,
    NoSuchFileError,
    TextDecodeFailedError,
)
from qata_agent.features.read_file import FEATURE, ReadFileArguments, read_file


class FakeFiles:
    """決めたバイト列か例外を返し、呼ばれたかを残す。"""

    def __init__(self, data: bytes | Exception = b"") -> None:
        self._data = data
        self.calls: list[tuple[str, int]] = []

    def read_head(self, path: str, limit: int) -> bytes:
        self.calls.append((path, limit))
        if isinstance(self._data, Exception):
            raise self._data
        return self._data[:limit]


def _read(data: bytes | Exception, encoding: str = "utf-8") -> str:
    args = ReadFileArguments.model_validate({"path": "C:\\a.log", "encoding": encoding})
    return read_file(args, FakeFiles(data))


@pytest.mark.parametrize(
    ("data", "encoding", "expected"),
    [
        (b"a\r\nb\rc\nd", "utf-8", "a\r\nb\rc\nd"),
        (b"\xef\xbb\xbfabc", "utf-8", "abc"),
        ("あ\r\n".encode("utf-16"), "utf-16", "あ\r\n"),
        ("あ".encode("utf-16-le"), "utf-16", "あ"),
        ("あ".encode("cp932"), "cp932", "あ"),
    ],
    ids=[
        "改行を変えない",
        "utf-8のBOMを外す",
        "utf-16はBOMで読む",
        "BOMなしutf-16はリトルエンディアン",
        "cp932",
    ],
)
def test_FILE_SEQ_01_読んだ中身を改行を変えず_BOMを外した文字列で返す(
    data: bytes, encoding: str, expected: str
) -> None:
    """FILE-SEQ-01、FILE-DEC-01"""
    assert _read(data, encoding) == expected


@pytest.mark.parametrize(
    "path",
    ["a.log", "\\a.log", "C:a.log", ""],
    ids=["相対", "ドライブなし", "ドライブだけ", "空"],
)
def test_FILE_SEQ_02_絶対パスでなければ読まずに断る(path: str) -> None:
    """FILE-SEQ-02。絶対パスの確かめを外すと落ちる"""
    files = FakeFiles(b"x")
    with pytest.raises(InvalidPathError):
        read_file(ReadFileArguments(path=path), files)
    assert files.calls == []


def test_FILE_SEQ_02_UNCのパスは絶対パスとして読む() -> None:
    """FILE-SEQ-02"""
    files = FakeFiles(b"x")
    read_file(ReadFileArguments(path="\\\\host\\share\\a.log"), files)
    assert len(files.calls) == 1


def test_FILE_SEQ_03_ないファイルは見つからないで断る() -> None:
    """FILE-SEQ-03"""
    with pytest.raises(NoSuchFileError):
        _read(FileNotFoundError())


def test_FILE_SEQ_04_権限がないか排他で開かれていれば断る() -> None:
    """FILE-SEQ-04"""
    with pytest.raises(FileAccessDeniedError):
        _read(PermissionError())


def test_FILE_SEQ_05_上限ちょうどは読み_1バイト超えたら断る() -> None:
    """FILE-SEQ-05、FILE-DEC-02。上限の確かめを外すと落ちる"""
    assert len(_read(b"a" * MAX_FILE_BYTES)) == MAX_FILE_BYTES
    with pytest.raises(FileTooLargeError):
        _read(b"a" * (MAX_FILE_BYTES + 1))


def test_FILE_SEQ_05_上限を超えて読まないよう_上限より1バイト多くだけ頼む() -> None:
    """FILE-SEQ-05"""
    files = FakeFiles(b"x")
    read_file(ReadFileArguments(path="C:\\a.log"), files)
    assert files.calls == [("C:\\a.log", MAX_FILE_BYTES + 1)]


@pytest.mark.parametrize(
    ("data", "encoding"),
    [(b"\xff\xfe\xfd", "utf-8"), (b"\x81", "cp932"), (b"a\x00b", "utf-16")],
    ids=["utf-8", "cp932", "utf-16の奇数バイト"],
)
def test_FILE_SEQ_06_文字コードで読めなければ置き換えずに断る(
    data: bytes, encoding: str
) -> None:
    """FILE-SEQ-06、FILE-DEC-03。読めない中身を置き換えて通すなら落ちる"""
    with pytest.raises(TextDecodeFailedError) as e:
        _read(data, encoding)
    assert "\ufffd" not in e.value.detail


def test_FILE_SEQ_07_ほかの理由で読めなければ読めないで断る() -> None:
    """FILE-SEQ-07"""
    with pytest.raises(FileReadFailedError) as e:
        _read(OSError("secret"))
    assert e.value.detail == "読めなかった（OSError）"


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"path": 1},
        {"path": "C:\\a", "encoding": "latin-1"},
        {"path": "C:\\a", "x": 1},
    ],
    ids=["pathがない", "文字でない", "未対応の文字コード", "ほかの欄"],
)
def test_引数はpathと決めた文字コードだけを通しそれ以外を断る(bad: object) -> None:
    with pytest.raises(ValueError, match=r"path|encoding|extra"):
        FEATURE.arguments.model_validate(bad)


def test_FILE_SEQ_02_pathにNULがあれば開かずに断る() -> None:
    """FILE-SEQ-02。NUL の確かめを外すと落ちる"""
    files = FakeFiles(b"x")
    with pytest.raises(InvalidPathError):
        read_file(ReadFileArguments(path="C:\a.log\0.other"), files)
    assert files.calls == []


def test_FILE_SEQ_06_utf8のBOMがあっても誤りの位置はファイルの先頭から数える() -> None:
    """FILE-SEQ-06"""
    with pytest.raises(TextDecodeFailedError) as e:
        _read(b"\xef\xbb\xbfab\xff")
    assert "5 バイト目" in e.value.detail
