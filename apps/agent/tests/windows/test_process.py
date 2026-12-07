"""実際のプロセスで、時間切れ・子孫・引数の引用・出力の上限・終了コードを確かめるもの。"""

import os
import sys
import time
from pathlib import Path

import pytest

from qata_agent.windows.process import WindowsCommandRunner

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows だけ")

PY = sys.executable


def _py(code: str) -> list[str]:
    return [PY, "-c", code]


def test_CMD_RES_01_終わったら終了コードと出力を返す() -> None:
    """CMD-RES-01"""
    r = WindowsCommandRunner().run(
        _py("import sys;print('o');print('e',file=sys.stderr);sys.exit(3)"), None
    )
    assert (r.exit_code, r.stdout.strip(), r.stderr.strip()) == (3, b"o", b"e")
    assert not (r.stdout_truncated)
    assert not (r.stderr_truncated)


def test_CMD_SEQ_01_負に見える大きな終了コードは符号なしで返す() -> None:
    """CMD-SEQ-01"""
    r = WindowsCommandRunner().run(
        _py("import ctypes;ctypes.windll.kernel32.ExitProcess(0xC0000005)"), None
    )
    assert r.exit_code == 0xC0000005


def test_CMD_SEQ_07_標準入力は空で閉じ入力を待つコマンドで止まらない() -> None:
    """CMD-SEQ-07。標準入力を呼び出し側から引き継ぐと、読み終わらず時間切れで落ちる"""
    read_end, write_end = os.pipe()  # 書かれも閉じられもしない入力
    saved = os.dup(0)
    os.dup2(read_end, 0)
    try:
        r = WindowsCommandRunner(timeout=5).run(
            _py("import sys;print(repr(sys.stdin.read()))"), None
        )
    finally:
        os.dup2(saved, 0)
        for fd in (saved, read_end, write_end):
            os.close(fd)
    assert r.stdout.strip() == b"''"


def test_CMD_RES_03_終わらないコマンドは止めてTimeoutErrorにする() -> None:
    """CMD-RES-03"""
    start = time.monotonic()
    with pytest.raises(TimeoutError):
        WindowsCommandRunner(timeout=1, grace=1).run(
            _py("import time;time.sleep(60)"), None
        )
    assert time.monotonic() - start < 10


def test_CMD_RES_04_時間切れで子孫も止める(tmp_path: Path) -> None:
    """CMD-RES-04。ジョブで止めずに本体だけ止めると、子が書き続けて落ちる"""
    marker = tmp_path / "alive.txt"
    child = (
        "import time,pathlib\n"
        f"p=pathlib.Path({str(marker)!r})\n"
        "for i in range(100):\n p.write_text(str(i));time.sleep(0.2)\n"
    )
    parent = (
        "import subprocess,sys,time\n"
        f"subprocess.Popen([sys.executable,'-c',{child!r}])\n"
        "time.sleep(60)\n"
    )
    with pytest.raises(TimeoutError):
        WindowsCommandRunner(timeout=2, grace=1).run(_py(parent), None)
    time.sleep(0.5)
    before = marker.read_text() if marker.exists() else ""
    time.sleep(1.0)
    after = marker.read_text() if marker.exists() else ""
    assert before == after  # 子が止まっている


def test_CMD_RES_02_本体が終わったら子がパイプを持っていても返る() -> None:
    """CMD-RES-02。読み終わりを待つと、子が終わるまで返らず落ちる"""
    parent = (
        "import subprocess,sys\n"
        "subprocess.Popen([sys.executable,'-c','import time;time.sleep(8)'])\n"
        "print('parent done')\n"
    )
    start = time.monotonic()
    r = WindowsCommandRunner(timeout=20, grace=1).run(_py(parent), None)
    assert time.monotonic() - start < 6
    assert r.stdout.strip() == b"parent done"
    assert r.exit_code == 0


def test_CMD_SEQ_08_空白と引用符と円記号を含む引数がそのまま届く() -> None:
    """CMD-SEQ-08。引用を自前で組むと別の引数になって落ちる"""
    args = ["a b", 'say "hi"', "C:\\dir with space\\", 'x\\"y', ""]
    r = WindowsCommandRunner().run(
        _py("import sys,json;print(json.dumps(sys.argv[1:]))") + args, None
    )
    import json

    assert json.loads(r.stdout) == args


def test_CMD_OUT_02_大きな出力でも詰まらず上限で切り残りは捨てる() -> None:
    """CMD-OUT-02。stdout と stderr を並行して読まないと、詰まって時間切れで落ちる"""
    code = (
        "import sys\n"
        "sys.stderr.write('e'*300000);sys.stderr.flush()\n"
        "sys.stdout.write('o'*600000);sys.stdout.flush()\n"
        "sys.stderr.write('e'*300000)\n"
    )
    r = WindowsCommandRunner(timeout=20, limit=100_000).run(_py(code), None)
    assert len(r.stdout) == 100_000
    assert r.stdout_truncated is True
    assert r.stderr_truncated is True
    assert r.exit_code == 0


def test_CMD_OUT_01_上限以内なら切らない() -> None:
    """CMD-OUT-01"""
    r = WindowsCommandRunner(limit=100).run(_py("print('x'*98,end='')"), None)
    assert len(r.stdout) == 98
    assert r.stdout_truncated is False


def test_CMD_SEQ_04_見つからないプログラムはFileNotFoundError() -> None:
    """CMD-SEQ-04"""
    with pytest.raises(FileNotFoundError):
        WindowsCommandRunner().run(["no-such-program-qata-xyz"], None)


def test_CMD_SEQ_03_cwdがフォルダでなければ起動しない(tmp_path: Path) -> None:
    """CMD-SEQ-03"""
    f = tmp_path / "f.txt"
    f.write_text("x")
    for bad in (str(tmp_path / "none"), str(f)):
        with pytest.raises(NotADirectoryError):
            WindowsCommandRunner().run(_py("pass"), bad)


def test_CMD_SEQ_01_cwdで動く(tmp_path: Path) -> None:
    """CMD-SEQ-01"""
    # 子の出力の文字コードに依らないよう、utf-8 のバイト列で書かせる
    code = "import os,sys;sys.stdout.buffer.write(os.getcwd().encode('utf-8'))"
    r = WindowsCommandRunner().run(_py(code), str(tmp_path))
    assert Path(r.stdout.decode("utf-8")).samefile(tmp_path)


def test_CMD_SEQ_05_argv0がフォルダなら起動の失敗でOSError(tmp_path: Path) -> None:
    """CMD-SEQ-05"""
    with pytest.raises(OSError, match=r".") as e:
        WindowsCommandRunner().run([str(tmp_path)], None)
    assert not isinstance(e.value, FileNotFoundError)


def test_CMD_OUT_01_出力はデコードせずバイト列のまま返す() -> None:
    """CMD-OUT-01。cmd の組み込みコマンドは argv を渡して起動できる"""
    r = WindowsCommandRunner().run(["cmd", "/c", "echo", "A"], None)
    assert r.stdout.strip() == b"A"
