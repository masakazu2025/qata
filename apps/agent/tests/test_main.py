import socket

import pytest

from qata_agent.__main__ import DEFAULT_PORT, HOST, listen, parse_args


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
    finally:
        first.close()


def _free_port() -> int:
    with socket.socket() as s:
        s.bind((HOST, 0))
        return s.getsockname()[1]
