import base64
import errno
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from typing import Any

import pytest

from qata_agent.__main__ import DEFAULT_PORT, HOST, listen, parse_args

WINDOWS = pytest.mark.skipif(sys.platform != "win32", reason="Windows だけ")


def test_ポートを省いたら契約の既定のポートになる() -> None:
    assert parse_args([]).port == DEFAULT_PORT == 8101


def test_ポートの引数で待ち受けのポートを変えられる() -> None:
    assert parse_args(["--port", "9000"]).port == 9000


@pytest.mark.parametrize("value", ["0", "65536", "abc"])
def test_範囲外のポートは起動の引数で断る(value: str) -> None:
    with pytest.raises(SystemExit):
        parse_args(["--port", value])


def test_待ち受けは127_0_0_1だけで開く() -> None:
    sock = listen(_free_port())
    try:
        assert sock.getsockname()[0] == HOST == "127.0.0.1"
    finally:
        sock.close()


def test_使われているポートは理由を一行出して終わる() -> None:
    first = listen(_free_port())
    try:
        port = first.getsockname()[1]
        with pytest.raises(SystemExit) as e:
            listen(port)
        message = str(e.value)
        assert "ほかのプロセスが使っている" in message
        assert "\n" not in message
        # os-boundary: bind の TIME_WAIT の行（待つか別のポートが分かる）
        assert "しばらく待つか" in message
        assert "--port" in message
    finally:
        first.close()


def _os_error(number: int) -> OSError:
    return OSError(number, "os error text")


def test_bindが権限で断られたら理由を一行出して終わる(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """os-boundary: bind WSAEACCES"""

    def deny(*_a: object) -> None:
        raise _os_error(getattr(errno, "WSAEACCES", errno.EACCES))

    port = _free_port()
    monkeypatch.setattr(socket.socket, "bind", deny)
    with pytest.raises(SystemExit) as e:
        listen(port)
    message = str(e.value)
    assert "権限" in message
    assert "\n" not in message


def test_bindがほかのエラーでも理由を一行出して終わる(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """os-boundary: bind ほかのエラー"""

    def fail(*_a: object) -> None:
        raise _os_error(errno.ENETDOWN)

    port = _free_port()
    monkeypatch.setattr(socket.socket, "bind", fail)
    with pytest.raises(SystemExit) as e:
        listen(port)
    message = str(e.value)
    assert "os error text" in message
    assert "\n" not in message


def test_0_0_0_0で待ち受けているプロセスがいるポートでは起動しない() -> None:
    """os-boundary: bind 0.0.0.0 で待ち受けている（要件の決まり）"""
    other = socket.socket()
    try:
        other.bind(("0.0.0.0", 0))  # noqa: S104  確かめ用に全アドレスで bind する
        other.listen()
        port = other.getsockname()[1]
        with pytest.raises(SystemExit, match="ほかのプロセスが使っている"):
            listen(port)
    finally:
        other.close()


@WINDOWS
def test_ほかのプロセスが排他で0_0_0_0を使うポートでは理由を一行出して終わる() -> None:
    """os-boundary: bind 排他で使われている（WSAEACCES）"""
    other = socket.socket()
    other.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)  # pyright: ignore[reportAttributeAccessIssue]  Windows だけにある定数
    try:
        other.bind(("0.0.0.0", 0))  # noqa: S104  確かめ用に全アドレスで bind する
        port = other.getsockname()[1]
        with pytest.raises(SystemExit) as e:
            listen(port)
        message = str(e.value)
        assert "ほかのプロセスが使っている" in message
        assert "\n" not in message
    finally:
        other.close()


@WINDOWS
def test_待ち受けた後に同じポートをbindしようとするプロセスは断られる() -> None:
    """os-boundary: bind 後から同じポートを使うプロセス（排他）"""
    mine = listen(_free_port())
    later = socket.socket()
    try:
        with pytest.raises(OSError, match=r".") as e:
            later.bind((HOST, mine.getsockname()[1]))
        assert e.value.errno in (10013, 10048)
    finally:
        later.close()
        mine.close()


def test_待ち受けていないだけで0_0_0_0をbindしているプロセスがいても起動しない() -> (
    None
):
    """os-boundary: bind listen していないソケット"""
    other = socket.socket()
    try:
        other.bind(("0.0.0.0", 0))  # noqa: S104  確かめ用に全アドレスで bind する
        with pytest.raises(SystemExit, match="ほかのプロセスが使っている"):
            listen(other.getsockname()[1])
    finally:
        other.close()


def _run_agent(port: int) -> subprocess.Popen[bytes]:
    return subprocess.Popen(  # noqa: S603  固定の引数で自分自身を起動する
        [sys.executable, "-m", "qata_agent", "--port", str(port)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )


def test_使われているポートで起動すると終了コード1で理由を一行出して終わる() -> None:
    """os-boundary: bind WSAEADDRINUSE（プロセスの終了コード）"""
    first = listen(_free_port())
    try:
        proc = _run_agent(first.getsockname()[1])
        _, err = proc.communicate(timeout=30)
        assert proc.returncode == 1
        text = err.decode("utf-8", "replace").strip()
        assert "ほかのプロセスが使っている" in text
        assert "\n" not in text
    finally:
        first.close()


def _wait_listening(port: int, proc: subprocess.Popen[bytes]) -> None:
    for _ in range(100):
        if proc.poll() is not None:
            raise AssertionError("qata-agent が終わった")
        try:
            socket.create_connection((HOST, port), timeout=0.2).close()
        except OSError:
            time.sleep(0.1)
        else:
            return
    raise AssertionError("待ち受けが始まらない")


def _post_call(port: int, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    request = urllib.request.Request(
        f"http://{HOST}:{port}/call",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as res:  # noqa: S310  http のループバックだけを開く
            return res.status, json.loads(res.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def _with_agent(body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    port = _free_port()
    proc = _run_agent(port)
    try:
        _wait_listening(port, proc)
        return _post_call(port, body)
    finally:
        proc.terminate()
        proc.communicate(timeout=30)


def test_本物のHTTP待ち受けで知らない機能を呼ぶと404のproblemが返る() -> None:
    status, body = _with_agent({"function": "no_such_function"})
    assert status == 404
    assert body["code"] == "unknown_function"


@pytest.mark.real_screen
@WINDOWS
def test_本物のHTTP待ち受けからスクリーンショットを撮ってPNGが返る() -> None:
    status, body = _with_agent({"function": "take_screenshot"})
    assert status == 200
    image = body["result"]
    assert (image["type"], image["mime_type"]) == ("image", "image/png")
    assert base64.b64decode(image["data"]).startswith(b"\x89PNG")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind((HOST, 0))
        return s.getsockname()[1]
