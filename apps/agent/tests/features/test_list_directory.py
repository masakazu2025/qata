from typing import Any

import pytest

from qata_agent.core.files import MAX_ENTRIES, DirEntry
from qata_agent.core.problem import (
    FileAccessDeniedError,
    FileReadFailedError,
    InvalidPathError,
    NoSuchDirectoryError,
)
from qata_agent.features.list_directory import (
    FEATURE,
    ListDirectoryArguments,
    list_directory,
)

_TICKS = 134_411_653_231_234_567


class FakeFolders:
    def __init__(self, result: list[DirEntry] | Exception) -> None:
        self._result = result
        self.calls: list[str] = []

    def scan(self, path: str) -> list[DirEntry]:
        self.calls.append(path)
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def _e(name: str, kind: str = "file") -> DirEntry:
    return DirEntry(name, kind, 3 if kind == "file" else None, _TICKS)


def _run(folders: FakeFolders, path: str = "C:\\app") -> dict[str, Any]:
    args = ListDirectoryArguments.model_validate({"path": path})
    return list_directory(args, folders)


def test_LIST_SEQ_01_名前_種類_大きさ_時刻を返す() -> None:
    """LIST-SEQ-01"""
    result = _run(FakeFolders([_e("a.txt"), _e("sub", "directory"), _e("l", "link")]))
    assert result == {
        "entries": [
            {
                "name": "a.txt",
                "type": "file",
                "size": 3,
                "modified": "2026-12-08T01:02:03.1234567Z",
            },
            {
                "name": "l",
                "type": "link",
                "size": None,
                "modified": "2026-12-08T01:02:03.1234567Z",
            },
            {
                "name": "sub",
                "type": "directory",
                "size": None,
                "modified": "2026-12-08T01:02:03.1234567Z",
            },
        ],
        "truncated": False,
    }


def test_LIST_SEQ_01_空のフォルダは空の一覧で成功する() -> None:
    """LIST-SEQ-01"""
    assert _run(FakeFolders([])) == {"entries": [], "truncated": False}


def test_LIST_ORD_01_大文字と小文字を区別せず_符号単位の順に並べる() -> None:
    """LIST-ORD-01"""
    names = ["b", "B2", "a", "_x", "Z", "あ", "\U0001f600", "\uff21", "A"]
    result = _run(FakeFolders([_e(n) for n in names]))
    got = [e["name"] for e in result["entries"]]
    # a と A は同じ鍵なので名前そのものの順。UTF-16 なので絵文字は全角 A より前
    assert got == ["A", "a", "b", "B2", "Z", "_x", "あ", "\U0001f600", "\uff21"]


def test_LIST_LIM_01_上限ちょうどは切らない() -> None:
    """LIST-LIM-01"""
    result = _run(FakeFolders([_e(f"{i:05d}") for i in range(MAX_ENTRIES)]))
    assert len(result["entries"]) == MAX_ENTRIES
    assert result["truncated"] is False


def test_LIST_LIM_02_上限を超えたら先頭から上限の件数で切り_切ったと返す() -> None:
    """LIST-LIM-02"""
    result = _run(
        FakeFolders([_e(f"{i:05d}") for i in reversed(range(MAX_ENTRIES + 1))])
    )
    entries = result["entries"]
    assert len(entries) == MAX_ENTRIES
    assert entries[0]["name"] == "00000"
    assert entries[-1]["name"] == f"{MAX_ENTRIES - 1:05d}"
    assert result["truncated"] is True


@pytest.mark.parametrize("path", ["a\\b", "", "C:", "C:a", "C:\\a\0b"])
def test_LIST_SEQ_02_絶対パスでないかNULを含むpathは開かずに断る(path: str) -> None:
    """LIST-SEQ-02。検査を外すと落ちる"""
    folders = FakeFolders([])
    with pytest.raises(InvalidPathError):
        _run(folders, path)
    assert folders.calls == []


def test_LIST_SEQ_03_ない_ファイルならdirectory_not_found() -> None:
    """LIST-SEQ-03"""
    with pytest.raises(NoSuchDirectoryError):
        _run(FakeFolders(FileNotFoundError()))


def test_LIST_SEQ_04_権限がなければfile_access_denied() -> None:
    """LIST-SEQ-04"""
    with pytest.raises(FileAccessDeniedError):
        _run(FakeFolders(PermissionError()))


def test_LIST_SEQ_05_ほかの理由はfile_read_failedで例外の種類だけ載せる() -> None:
    """LIST-SEQ-05"""
    with pytest.raises(FileReadFailedError) as e:
        _run(FakeFolders(OSError("C:\\secret")))
    assert "secret" not in str(e.value)


def test_機能の名前はlist_directory() -> None:
    assert FEATURE.name == "list_directory"
