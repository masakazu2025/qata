"""起動の設定。docs/design/startup.md（BOOT-RANGE・BOOT-CAUSE）。"""

from __future__ import annotations

import socket
import subprocess
import sys

import pytest

from qata_agent import __main__ as cli


def test_default_port():
    """BOOT-RANGE-01：ポートを省くと 8000。"""
    assert cli.parse_args([]).port == 8000


@pytest.mark.parametrize("value", ["1", "8123", "65535"])
def test_port_can_be_changed(value):
    """BOOT-RANGE-01：1〜65535 は受け付ける（境界の 1 と 65535 も）。"""
    assert cli.parse_args(["--port", value]).port == int(value)


@pytest.mark.parametrize("value", ["0", "65536", "-1", "abc", "8000.5", ""])
def test_invalid_port(capsys, value):
    """BOOT-CAUSE-01・BOOT-RANGE-01：範囲の外や整数でないポートは、終了コード 2。"""
    with pytest.raises(SystemExit) as info:
        cli.parse_args(["--port", value])
    assert info.value.code == 2
    assert "--port" in capsys.readouterr().err


def test_out_of_range_port_message(capsys):
    """BOOT-CAUSE-01：範囲の外なら、受け付ける範囲を伝える。"""
    with pytest.raises(SystemExit):
        cli.parse_args(["--port", "0"])
    assert "ポートは 1〜65535" in capsys.readouterr().err


@pytest.mark.parametrize(
    "argv", [["--host", "0.0.0.0"], ["--port", "8000", "--host", "0.0.0.0"], ["x"]]
)
def test_unknown_arguments_are_refused(capsys, argv):
    """BOOT-CAUSE-02・BOOT-RANGE-02：知らない引数（--host など）は終了コード 2。"""
    with pytest.raises(SystemExit) as info:
        cli.parse_args(argv)
    assert info.value.code == 2
    assert "unrecognized arguments" in capsys.readouterr().err


def test_listens_only_on_loopback(monkeypatch):
    """BOOT-RANGE-02：待ち受けるのは 127.0.0.1 だけ。"""
    seen = {}
    monkeypatch.setattr(cli.uvicorn, "run", lambda app, **kwargs: seen.update(kwargs))
    cli.main(["--port", "8123"])
    assert seen == {"host": "127.0.0.1", "port": 8123}


def test_port_in_use_stops(tmp_path):
    """BOOT-CAUSE-03：ポートをほかが使っていたら、uvicorn のエラーを出して止まる。"""
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        result = subprocess.run(
            [sys.executable, "-m", "qata_agent", "--port", str(port)],
            capture_output=True,
            timeout=60,
            cwd=tmp_path,
        )
    assert result.returncode != 0
    assert b"error while attempting to bind on address" in result.stderr
