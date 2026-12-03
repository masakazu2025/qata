"""位置の表のファイルを読む。図や表は docs/design/position-tables.md。"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from qata_server.errors import Code, QataError
from qata_server.translation.file import read_table_file
from qata_server.translation.model import MAX_FILE_BYTES


def reason(path: str) -> str:
    with pytest.raises(QataError) as info:
        read_table_file(path)
    assert info.value.code == Code.POSITION_TABLE_FILE_UNREADABLE
    # 投げた例外に、場所の入る元の例外をつなげて出さない
    assert info.value.__cause__ is None
    return info.value.message


def put(folder: Path, data: bytes) -> str:
    path = folder / "table.json"
    path.write_bytes(data)
    return str(path)


def test_size_limit(tmp_path: Path):
    """PTBL-FILE-01、PTBL-CAUSE-05：10 MiB ちょうどは読み、1 バイト多いと読まない。"""
    assert MAX_FILE_BYTES == 10 * 1024 * 1024
    assert len(read_table_file(put(tmp_path, b" " * MAX_FILE_BYTES))) == MAX_FILE_BYTES
    over = put(tmp_path, b" " * (MAX_FILE_BYTES + 1))
    assert reason(over) == "ファイルが 10 MiB を超える"


def test_bom_is_counted_in_the_size(tmp_path: Path):
    """PTBL-FILE-01：BOM も大きさに数える。"""
    data = b"\xef\xbb\xbf" + b" " * (MAX_FILE_BYTES - 2)
    assert reason(put(tmp_path, data)) == "ファイルが 10 MiB を超える"


@pytest.mark.parametrize(
    ("data", "text"),
    [
        pytest.param("あ".encode(), "あ", id="PTBL-FILE-02-utf8"),
        pytest.param(b"\xef\xbb\xbf{}", "{}", id="PTBL-FILE-03-bom"),
        pytest.param(
            b"\xef\xbb\xbf\xef\xbb\xbf{}", "\ufeff{}", id="PTBL-FILE-03-two-boms"
        ),
    ],
)
def test_decoding(tmp_path: Path, data: bytes, text: str):
    assert read_table_file(put(tmp_path, data)) == text


@pytest.mark.parametrize("encoding", ["shift_jis", "utf-16"])
def test_not_utf8(tmp_path: Path, encoding: str):
    """PTBL-FILE-02、PTBL-CAUSE-06：UTF-8 として読めない。"""
    path = put(tmp_path, "見本".encode(encoding))
    assert reason(path) == "ファイルを UTF-8 として読めない"


def test_separators(tmp_path: Path):
    """PTBL-FILE-04：区切りが / でも読む。"""
    put(tmp_path, b"{}")
    assert read_table_file(f"{tmp_path.as_posix()}/table.json") == "{}"


def test_missing(tmp_path: Path):
    """PTBL-CAUSE-02：ファイルがない。途中がファイルのときも。"""
    assert reason(str(tmp_path / "none.json")) == "ファイルがない"
    assert reason(str(tmp_path / "no" / "none.json")) == "ファイルがない"


@pytest.mark.parametrize("path", [None, os.devnull], ids=["folder", "device"])
def test_not_a_regular_file(tmp_path: Path, path: str | None):
    """PTBL-CAUSE-03：フォルダとデバイスは、開かずに断る。"""
    assert reason(path or str(tmp_path)) == "フォルダか、通常のファイルでない"


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        pytest.param(
            PermissionError("secret"),
            "ファイルを読む権限がない",
            id="PTBL-CAUSE-04",
        ),
        pytest.param(OSError("secret"), "ファイルを読めない", id="PTBL-CAUSE-07"),
    ],
)
def test_open_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    error: OSError,
    expected: str,
):
    """OS の文は、説明に載せない。"""
    path = put(tmp_path, b"{}")

    def fail(*args: object, **kwargs: object) -> None:
        raise error

    monkeypatch.setattr(Path, "open", fail)
    assert reason(path) == expected


def test_path_the_os_does_not_take(tmp_path: Path):
    """PTBL-CAUSE-07：NUL 文字を含む場所。"""
    assert reason(f"{tmp_path}{os.sep}a\0b") == "ファイルを読めない"
