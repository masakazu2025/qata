import pytest

from qata_agent.core.files import MAX_FILE_BYTES
from qata_agent.core.problem import (
    FileAccessDeniedError,
    FileTooLargeError,
    FileWriteFailedError,
    InvalidPathError,
    NoSuchDirectoryError,
    PathIsDirectoryError,
    TextEncodeFailedError,
)
from qata_agent.features.write_file import FEATURE, WriteFileArguments, write_file


class FakeWriter:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[tuple[str, bytes]] = []

    def write(self, path: str, data: bytes) -> None:
        self.calls.append((path, data))
        if self.error:
            raise self.error


def _run(writer: FakeWriter, **kw: object) -> None:
    args = WriteFileArguments.model_validate(
        {"path": "C:\\a\\s.ini", "content": "x", **kw}
    )
    write_file(args, writer)


def test_WRITE_SEQ_01_改行を変えずutf8で書きBOMは付けない() -> None:
    """WRITE-SEQ-01、WRITE-ENC-01"""
    w = FakeWriter()
    _run(w, content="a\r\nb\n\u3042")
    assert w.calls == [("C:\\a\\s.ini", "a\r\nb\n\u3042".encode())]


@pytest.mark.parametrize(
    ("encoding", "bom", "expected"),
    [
        ("utf-8", True, b"\xef\xbb\xbfA"),
        ("utf-16", True, b"\xff\xfeA\x00"),
        ("utf-16", False, b"A\x00"),
        ("cp932", True, b"A"),
    ],
)
def test_WRITE_ENC_03_BOMは頼まれたときだけ付けcp932では付けない(
    encoding: str, bom: bool, expected: bytes
) -> None:
    """WRITE-ENC-03、WRITE-ENC-01"""
    w = FakeWriter()
    _run(w, content="A", encoding=encoding, bom=bom)
    assert w.calls[0][1] == expected


def test_WRITE_ENC_02_表せない文字は置き換えず書かない() -> None:
    """WRITE-ENC-02。置き換え（errors=replace）にすると落ちる"""
    w = FakeWriter()
    with pytest.raises(TextEncodeFailedError) as e:
        _run(w, content="ab\U0001f600", encoding="cp932")
    assert "2 文字目" in e.value.detail
    assert "\U0001f600" not in e.value.detail
    with pytest.raises(TextEncodeFailedError):
        _run(w, content="\ud800")  # 対の片割れだけのサロゲート
    assert w.calls == []


@pytest.mark.parametrize("path", ["a.ini", "\\a.ini", "C:a.ini", "", "C:\\a\0b"])
def test_WRITE_SEQ_02_絶対パスでないかNULなら書かない(path: str) -> None:
    """WRITE-SEQ-02"""
    w = FakeWriter()
    with pytest.raises(InvalidPathError):
        _run(w, path=path)
    assert w.calls == []


def test_WRITE_SEQ_07_上限ちょうどは書き1バイト超えたら書かない() -> None:
    """WRITE-SEQ-07"""
    w = FakeWriter()
    _run(w, content="a" * MAX_FILE_BYTES)
    with pytest.raises(FileTooLargeError):
        _run(w, content="a" * (MAX_FILE_BYTES + 1))
    with pytest.raises(FileTooLargeError):  # BOM も数える
        _run(w, content="a" * MAX_FILE_BYTES, bom=True)
    assert len(w.calls) == 1


@pytest.mark.parametrize(
    ("error", "expected", "seq"),
    [
        (FileNotFoundError(), NoSuchDirectoryError, "WRITE-SEQ-02"),
        (IsADirectoryError(), PathIsDirectoryError, "WRITE-SEQ-03"),
        (PermissionError(), FileAccessDeniedError, "WRITE-SEQ-05"),
        (OSError(), FileWriteFailedError, "WRITE-SEQ-06"),
    ],
)
def test_部品の失敗を契約のcodeにする(
    error: Exception, expected: type[Exception], seq: str
) -> None:
    """WRITE-SEQ-02、WRITE-SEQ-03、WRITE-SEQ-05、WRITE-SEQ-06"""
    with pytest.raises(expected):
        _run(FakeWriter(error))


def test_機能の名前はwrite_file() -> None:
    assert FEATURE.name == "write_file"
