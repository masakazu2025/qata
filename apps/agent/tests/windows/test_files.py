"""実際のファイルで、共有の開き方と、ない・フォルダ・長いパスの扱いを確かめるもの。"""

import hashlib
import os
import sys
from pathlib import Path

import pytest

from qata_agent.windows.file_info import WindowsFileInfo
from qata_agent.windows.files import WindowsFiles, extended_path

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows だけ")


def test_FILE_SEQ_01_ファイルの先頭を上限まで読み改行をそのまま返す(
    tmp_path: Path,
) -> None:
    """FILE-SEQ-01"""
    f = tmp_path / "a.log"
    f.write_bytes(b"a\r\nb\r\n")
    assert WindowsFiles().read_head(str(f), 100) == b"a\r\nb\r\n"
    assert WindowsFiles().read_head(str(f), 3) == b"a\r\n"


def test_FILE_SEQ_03_ないファイルとフォルダは見つからない(tmp_path: Path) -> None:
    """FILE-SEQ-03"""
    with pytest.raises(FileNotFoundError):
        WindowsFiles().read_head(str(tmp_path / "none.log"), 10)
    with pytest.raises(FileNotFoundError):
        WindowsFiles().read_head(str(tmp_path), 10)


def test_FILE_SEQ_08_書き込みのために開かれたファイルを読め_読んでいる間も書ける(
    tmp_path: Path,
) -> None:
    """FILE-SEQ-08。共有の指定を外すと落ちる"""
    f = tmp_path / "w.log"
    with open(f, "wb") as writer:
        writer.write(b"abc")
        writer.flush()
        assert WindowsFiles().read_head(str(f), 10) == b"abc"
        writer.write(b"def")
        writer.flush()
    assert f.read_bytes() == b"abcdef"


def test_FILE_SEQ_08_読んだあとファイルを閉じていて消せる(tmp_path: Path) -> None:
    """FILE-SEQ-08"""
    f = tmp_path / "d.log"
    f.write_bytes(b"x")
    WindowsFiles().read_head(str(f), 10)
    f.unlink()
    assert not f.exists()


def test_FILE_SEQ_09_260文字を超えるパスも読める(tmp_path: Path) -> None:
    """FILE-SEQ-09。\\\\?\\ の形にしないと落ちる"""
    folder = str(tmp_path)
    while len(folder) < 280:
        folder = os.path.join(folder, "d" * 40)
    long_file = os.path.join(folder, "a.log")
    os.makedirs(extended_path(folder))
    with open(extended_path(long_file), "wb") as w:
        w.write(b"long")
    assert len(long_file) > 260
    assert WindowsFiles().read_head(long_file, 10) == b"long"


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("C:\\a\\b.log", "\\\\?\\C:\\a\\b.log"),
        ("C:/a/../b.log", "\\\\?\\C:\\b.log"),
        ("\\\\host\\s\\b.log", "\\\\?\\UNC\\host\\s\\b.log"),
        ("\\\\?\\C:\\b.log", "\\\\?\\C:\\b.log"),
    ],
)
def test_FILE_SEQ_09_長いパスの形に直す(path: str, expected: str) -> None:
    """FILE-SEQ-09"""
    assert extended_path(path) == expected


def test_INFO_SEQ_01_実際のファイルの大きさと時刻を返す(tmp_path: Path) -> None:
    """INFO-SEQ-01"""
    f = tmp_path / "i.bin"
    f.write_bytes(b"abc")
    stat = WindowsFileInfo().stat(str(f), False)
    assert stat.size == 3
    assert stat.sha256 is None
    assert stat.version is None  # バージョンのリソースがない
    expected = int((f.stat().st_mtime + 11644473600) * 1e7)
    assert abs(stat.modified - expected) < 10**7  # 1 秒以内


def test_INFO_DEC_02_ハッシュは中身のSHA256と同じ(tmp_path: Path) -> None:
    """INFO-DEC-02"""
    f = tmp_path / "h.bin"
    data = os.urandom(3 * 1024 * 1024 + 5)  # 読みの区切りをまたぐ
    f.write_bytes(data)
    assert (
        WindowsFileInfo().stat(str(f), True).sha256 == hashlib.sha256(data).hexdigest()
    )


def test_INFO_SEQ_01_バージョンのリソースを持つexeの数値の版を返す() -> None:
    """INFO-SEQ-01。システムの notepad.exe は 4 つの数の版を持つ"""
    path = os.path.join(os.environ["SYSTEMROOT"], "System32", "notepad.exe")
    version = WindowsFileInfo().stat(path, False).version
    assert version is not None
    assert len(version.split(".")) == 4
    assert all(part.isdigit() for part in version.split("."))


def test_INFO_SEQ_03_ないファイルとフォルダは見つからない(tmp_path: Path) -> None:
    """INFO-SEQ-03、INFO-DEC-03"""
    with pytest.raises(FileNotFoundError):
        WindowsFileInfo().stat(str(tmp_path / "none"), False)
    with pytest.raises(FileNotFoundError):
        WindowsFileInfo().stat(str(tmp_path), False)


def test_INFO_SEQ_06_書き込みのために開かれたファイルも調べられ_その間も書ける(
    tmp_path: Path,
) -> None:
    """INFO-SEQ-06。共有の指定を外すと落ちる"""
    f = tmp_path / "w.log"
    with open(f, "wb") as writer:
        writer.write(b"abc")
        writer.flush()
        assert WindowsFileInfo().stat(str(f), True).size == 3
        writer.write(b"def")
        writer.flush()
    f.unlink()
