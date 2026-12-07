"""実際のファイルで、置き換え・属性・一時ファイルの後始末・親がない場合を確かめるもの。"""

import contextlib
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from qata_agent.windows.file_write import WindowsFileWriter
from qata_agent.windows.files import WindowsFiles, extended_path

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows だけ")


def test_WRITE_SEQ_01_新しいファイルに書き_すでにあれば上書きする(
    tmp_path: Path,
) -> None:
    """WRITE-SEQ-01"""
    f = tmp_path / "a.ini"
    WindowsFileWriter().write(str(f), b"a\r\nb\n")
    assert f.read_bytes() == b"a\r\nb\n"
    WindowsFileWriter().write(str(f), b"new")
    assert f.read_bytes() == b"new"
    assert [p.name for p in tmp_path.iterdir()] == ["a.ini"]


def test_WRITE_SEQ_02_親のフォルダがないか親がファイルなら作らず見つからない(
    tmp_path: Path,
) -> None:
    """WRITE-SEQ-02"""
    with pytest.raises(FileNotFoundError):
        WindowsFileWriter().write(str(tmp_path / "no" / "a.ini"), b"x")
    assert not (tmp_path / "no").exists()
    parent = tmp_path / "f"
    parent.write_bytes(b"")
    with pytest.raises(FileNotFoundError):
        WindowsFileWriter().write(str(parent / "a.ini"), b"x")


def test_WRITE_SEQ_03_pathがフォルダなら書かない(tmp_path: Path) -> None:
    """WRITE-SEQ-03"""
    with pytest.raises(IsADirectoryError):
        WindowsFileWriter().write(str(tmp_path), b"x")


def test_WRITE_SEQ_04_置き換えても元の属性を保つ(tmp_path: Path) -> None:
    """WRITE-SEQ-04。ReplaceFileW を単なる移動にすると落ちる"""
    f = tmp_path / "h.ini"
    f.write_bytes(b"old")
    subprocess.run(["attrib", "+h", str(f)], check=True)  # noqa: S603, S607  固定の引数のテスト用コマンド
    WindowsFileWriter().write(str(f), b"new")
    assert f.read_bytes() == b"new"
    out = subprocess.run(  # noqa: S603  固定の引数のテスト用コマンド
        ["attrib", str(f)],  # noqa: S607  Windows 標準のコマンド
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "H" in out.split(str(f))[0]


def test_WRITE_SEQ_05_読み取り専用の元は変えずに断り一時ファイルを残さない(
    tmp_path: Path,
) -> None:
    """WRITE-SEQ-05、WRITE-SEQ-06。後始末を外すと一時ファイルが残って落ちる"""
    f = tmp_path / "r.ini"
    f.write_bytes(b"old")
    subprocess.run(["attrib", "+r", str(f)], check=True)  # noqa: S603, S607  固定の引数のテスト用コマンド
    try:
        with pytest.raises(PermissionError):
            WindowsFileWriter().write(str(f), b"new")
        assert f.read_bytes() == b"old"
        assert [p.name for p in tmp_path.iterdir()] == ["r.ini"]
    finally:
        subprocess.run(["attrib", "-r", str(f)], check=True)  # noqa: S603, S607  固定の引数のテスト用コマンド


def test_WRITE_SEQ_01_書いている間に読む側は元の中身か新しい中身だけを見る(
    tmp_path: Path,
) -> None:
    """WRITE-SEQ-01。一時ファイルを経ずに直接書くと、空や途中の中身が見えて落ちる"""
    f = tmp_path / "s.ini"
    old, new = b"o" * 4_000_000, b"n" * 4_000_000
    f.write_bytes(old)
    seen: set[bytes] = set()
    stop = threading.Event()

    def reader() -> None:
        while not stop.is_set():
            # 置き換えの瞬間は開けないことがある。中身は見えない
            with contextlib.suppress(OSError):
                seen.add(WindowsFiles().read_head(str(f), 10_000_000))

    t = threading.Thread(target=reader)
    t.start()
    try:
        for _ in range(5):
            WindowsFileWriter().write(str(f), new)
            WindowsFileWriter().write(str(f), old)
    finally:
        stop.set()
        t.join()
    assert seen <= {old, new}


def test_WRITE_SEQ_01_260文字を超えるパスにも書ける(tmp_path: Path) -> None:
    """WRITE-SEQ-01"""
    folder = str(tmp_path)
    while len(folder) < 280:
        folder = os.path.join(folder, "d" * 40)
    os.makedirs(extended_path(folder))
    target = os.path.join(folder, "a.log")
    WindowsFileWriter().write(target, b"x")
    with open(extended_path(target), "rb") as f:
        assert f.read() == b"x"
