import pytest

from qata_agent.core.files import write_bytes
from qata_agent.core.problem import (
    FileAccessDeniedError,
    FileWriteFailedError,
    InvalidPathError,
    NoSuchDirectoryError,
    PathIsDirectoryError,
)

BS = chr(92)
PATH = "C:" + BS + "a" + BS + "s.png"


class FakeWriter:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[tuple[str, bytes]] = []

    def write(self, path: str, data: bytes) -> None:
        self.calls.append((path, data))
        if self.error:
            raise self.error


def test_WRITE_SEQ_01_絶対パスならバイト列をそのまま部品に渡す() -> None:
    """WRITE-SEQ-01"""
    w = FakeWriter()
    write_bytes(PATH, b"a\r\nb", w)
    assert w.calls == [(PATH, b"a\r\nb")]


@pytest.mark.parametrize(
    "path", ["a.ini", BS + "a.ini", "C:a.ini", "", "C:" + BS + "a" + chr(0) + "b"]
)
def test_WRITE_SEQ_02_絶対パスでないかNULなら書かない(path: str) -> None:
    """WRITE-SEQ-02"""
    w = FakeWriter()
    with pytest.raises(InvalidPathError):
        write_bytes(path, b"x", w)
    assert w.calls == []


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (FileNotFoundError(), NoSuchDirectoryError),  # WRITE-SEQ-02
        (IsADirectoryError(), PathIsDirectoryError),  # WRITE-SEQ-03
        (PermissionError(), FileAccessDeniedError),  # WRITE-SEQ-05
        (OSError(), FileWriteFailedError),  # WRITE-SEQ-06
    ],
)
def test_部品の失敗を契約のcodeにする(
    error: Exception, expected: type[Exception]
) -> None:
    """WRITE-SEQ-02、WRITE-SEQ-03、WRITE-SEQ-05、WRITE-SEQ-06"""
    with pytest.raises(expected):
        write_bytes(PATH, b"x", FakeWriter(error))
