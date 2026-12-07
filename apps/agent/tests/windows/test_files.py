"""実際のファイルで、共有の開き方と、ない・フォルダ・長いパスの扱いを確かめるもの。"""

import hashlib
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from qata_agent.windows.directory import WindowsDirectory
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


def _notepad() -> str:
    return os.path.join(os.environ["SYSTEMROOT"], "System32", "notepad.exe")


def test_INFO_SEQ_06_書き込みのために開かれたexeでもバージョンが取れる(
    tmp_path: Path,
) -> None:
    """INFO-SEQ-06、INFO-SEQ-01。パスで開き直す読み方に戻すと落ちる"""
    copy = tmp_path / "app.exe"
    shutil.copyfile(_notepad(), copy)
    expected = WindowsFileInfo().stat(str(copy), False).version
    assert expected is not None
    with open(copy, "r+b"):
        assert WindowsFileInfo().stat(str(copy), False).version == expected


def test_INFO_SEQ_06_調べている間もバージョン付きのexeを書き込みのために開ける(
    tmp_path: Path,
) -> None:
    """INFO-SEQ-06。調べる側が書き込みを許さずに開くと、開く側が落ちる"""
    copy = tmp_path / "app.exe"
    shutil.copyfile(_notepad(), copy)
    stop = threading.Event()
    failures: list[OSError] = []

    def opener() -> None:
        while not stop.is_set():
            try:
                with open(copy, "r+b"):
                    pass
            except OSError as e:
                failures.append(e)

    thread = threading.Thread(target=opener)
    thread.start()
    try:
        for _ in range(300):
            WindowsFileInfo().stat(str(copy), False)
    finally:
        stop.set()
        thread.join()
    assert failures == []


def test_LIST_SEQ_01_実際のフォルダの直下を種類と大きさつきで返し_ドットは含めない(
    tmp_path: Path,
) -> None:
    """LIST-SEQ-01、LIST-DEC-01、LIST-DEC-02"""
    (tmp_path / "a.txt").write_bytes(b"abc")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "deep.txt").write_bytes(b"x")
    found = {e.name: e for e in WindowsDirectory().scan(str(tmp_path))}
    assert set(found) == {"a.txt", "sub"}  # . と .. と、下の中身は含めない
    assert (found["a.txt"].type, found["a.txt"].size) == ("file", 3)
    assert (found["sub"].type, found["sub"].size) == ("directory", None)
    expected = int((os.stat(tmp_path / "a.txt").st_mtime + 11644473600) * 1e7)
    assert abs(found["a.txt"].modified - expected) < 10**7


def test_LIST_SEQ_01_空のフォルダは空で_隠しとシステムの属性も含める(
    tmp_path: Path,
) -> None:
    """LIST-SEQ-01、LIST-DEC-04"""
    assert WindowsDirectory().scan(str(tmp_path)) == []
    hidden = tmp_path / "h.txt"
    hidden.write_bytes(b"")
    subprocess.run(["attrib", "+h", "+s", str(hidden)], check=True)  # noqa: S603, S607  固定の引数のテスト用コマンド
    assert [e.name for e in WindowsDirectory().scan(str(tmp_path))] == ["h.txt"]


def test_LIST_DEC_03_ジャンクションはlinkでたどらない(tmp_path: Path) -> None:
    """LIST-DEC-03。ジャンクションの判定を外すと directory になって落ちる"""
    target = tmp_path / "target"
    target.mkdir()
    (target / "inner.txt").write_bytes(b"x")
    junction = tmp_path / "j"
    made = subprocess.run(  # noqa: S603  固定の引数のテスト用コマンド
        ["cmd", "/c", "mklink", "/J", str(junction), str(target)],  # noqa: S607  Windows 標準のコマンド
        capture_output=True,
        check=False,
    )
    if made.returncode != 0:
        pytest.skip("ジャンクションを作れない")
    found = {e.name: e for e in WindowsDirectory().scan(str(tmp_path))}
    assert found["j"].type == "link"
    assert found["j"].size is None
    assert found["target"].type == "directory"


def test_LIST_SEQ_03_ない_ファイル_使えない文字はFileNotFound(tmp_path: Path) -> None:
    """LIST-SEQ-03"""
    f = tmp_path / "f.txt"
    f.write_bytes(b"")
    for bad in (tmp_path / "none", f, tmp_path / "a<b"):
        with pytest.raises(FileNotFoundError):
            WindowsDirectory().scan(str(bad))


def test_LIST_SEQ_01_260文字を超えるパスのフォルダも一覧できる(tmp_path: Path) -> None:
    """LIST-SEQ-01"""
    folder = str(tmp_path)
    while len(folder) < 280:
        folder = os.path.join(folder, "d" * 40)
    os.makedirs(extended_path(folder))
    with open(extended_path(os.path.join(folder, "a.log")), "wb"):
        pass
    assert [e.name for e in WindowsDirectory().scan(folder)] == ["a.log"]


def test_LIST_SEQ_01_ルートのフォルダも一覧できる() -> None:
    """LIST-SEQ-01"""
    names = {e.name for e in WindowsDirectory().scan(os.environ["SYSTEMDRIVE"] + "\\")}
    assert "Windows" in names


def test_LIST_SEQ_01_中身のないドライブのルートは空で返す(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """LIST-SEQ-01。ERROR_FILE_NOT_FOUND を空にする分岐を外すと落ちる"""
    import ctypes
    from ctypes import wintypes

    from qata_agent.windows import directory

    real = directory._kernel32_find()  # pyright: ignore[reportPrivateUsage]  本物の関数を借りるため

    class K:
        GetFileAttributesW = staticmethod(real.GetFileAttributesW)

        @staticmethod
        def FindFirstFileExW(*_: object) -> int:
            return int(wintypes.HANDLE(-1).value or 0)

    monkeypatch.setattr(directory, "_kernel32_find", lambda: K())
    monkeypatch.setattr(ctypes, "get_last_error", lambda: 2)
    assert directory.WindowsDirectory().scan(str(tmp_path)) == []
