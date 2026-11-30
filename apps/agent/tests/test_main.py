"""起動の設定。docs/design/startup.md（BOOT-RANGE・BOOT-CAUSE）。"""

from __future__ import annotations

import errno
import logging
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from qata_agent import __main__ as cli

from .conftest import no_logging_config


def test_default_port():
    """BOOT-RANGE-01：ポートを省くと 8000。"""
    assert cli.parse_args([]).port == 8000


@pytest.mark.parametrize("value", ["1", "8123", "65535"])
def test_port_can_be_changed(value: str):
    """BOOT-RANGE-01：1〜65535 は受け付ける（境界の 1 と 65535 も）。"""
    assert cli.parse_args(["--port", value]).port == int(value)


@pytest.mark.parametrize("value", ["0", "65536", "-1", "abc", "8000.5", ""])
def test_invalid_port(capsys: pytest.CaptureFixture[str], value: str):
    """BOOT-CAUSE-01・BOOT-RANGE-01：範囲の外や整数でないポートは、終了コード 2。"""
    with pytest.raises(SystemExit) as info:
        cli.parse_args(["--port", value])
    assert info.value.code == 2
    assert "--port" in capsys.readouterr().err


def test_out_of_range_port_message(capsys: pytest.CaptureFixture[str]):
    """BOOT-CAUSE-01：範囲の外なら、受け付ける範囲を伝える。"""
    with pytest.raises(SystemExit):
        cli.parse_args(["--port", "0"])
    assert "ポートは 1〜65535" in capsys.readouterr().err


@pytest.mark.parametrize(
    "argv", [["--host", "0.0.0.0"], ["--port", "8000", "--host", "0.0.0.0"], ["x"]]
)
def test_unknown_arguments_are_refused(
    capsys: pytest.CaptureFixture[str], argv: list[str]
):
    """BOOT-CAUSE-02・BOOT-RANGE-02：知らない引数（--host など）は終了コード 2。"""
    with pytest.raises(SystemExit) as info:
        cli.parse_args(argv)
    assert info.value.code == 2
    assert "unrecognized arguments" in capsys.readouterr().err


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_listens_only_on_loopback(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """BOOT-RANGE-02・LOG-LEVEL-04：127.0.0.1 だけで待ち受け、場所を info で出す。"""
    # uvicorn のログの設定は root に伝えないので、設定を入れさせずに受け手を直接付ける
    monkeypatch.setattr(cli.uvicorn.Config, "configure_logging", no_logging_config)
    error_logger = logging.getLogger("uvicorn.error")
    monkeypatch.setattr(error_logger, "handlers", [caplog.handler])
    # setLevel で入れる（ロガーが覚えている、段ごとに出すかどうかも消すため）
    caplog.set_level(logging.INFO, logger="uvicorn.error")
    monkeypatch.setattr(error_logger, "disabled", False)
    seen: dict[str, object] = {}

    def run(
        server: cli.uvicorn.Server, sockets: list[socket.socket] | None = None
    ) -> None:
        seen["host"] = server.config.host
        seen["port"] = server.config.port
        seen["sockets"] = [s.getsockname() for s in sockets or []]

    monkeypatch.setattr(cli.uvicorn.Server, "run", run)
    port = free_port()
    cli.main(["--port", str(port)])
    assert seen == {"host": "127.0.0.1", "port": port, "sockets": [("127.0.0.1", port)]}
    messages = [(r.levelname, r.getMessage()) for r in caplog.records]
    assert (
        "INFO",
        f"http://127.0.0.1:{port} で待ち受ける（止めるときは Ctrl+C）",
    ) in messages


def run_agent(port: int, cwd: Path) -> subprocess.CompletedProcess[bytes]:
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(  # noqa: S603  自分のモジュールを、決まった引数で起動する
        [sys.executable, "-m", "qata_agent", "--port", str(port)],
        capture_output=True,
        timeout=60,
        cwd=cwd,
        env=env,
    )


def test_port_in_use_stops(tmp_path: Path):
    """BOOT-CAUSE-03：ポートをほかが使っていたら、日本語の文を出して終了コード 1。"""
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        result = run_agent(port, tmp_path)
    assert result.returncode == 1
    err = result.stderr.decode("utf-8")
    assert f"ポート {port} は、ほかのプロセスが使っているので待ち受けられない" in err
    assert "--port でほかのポートを選ぶ" in err
    assert "error while attempting to bind" not in err
    assert "Traceback" not in err


@pytest.mark.parametrize(
    "error",
    [
        pytest.param(
            PermissionError(errno.EACCES, "アクセスが拒否された"), id="access"
        ),
        pytest.param(OSError(errno.EADDRNOTAVAIL, "使えないアドレス"), id="not-avail"),
    ],
)
def test_other_bind_error_stops(monkeypatch: pytest.MonkeyPatch, error: OSError):
    """BOOT-CAUSE-04：ほかの理由で待ち受けられないときも、日本語の文で終了コード 1。"""

    def bind(self: socket.socket, address: object) -> None:
        raise error

    monkeypatch.setattr(cli.socket.socket, "bind", bind)
    with pytest.raises(SystemExit) as info:
        cli.listen(8123)
    message = str(info.value.code)
    assert message.startswith("ポート 8123 で待ち受けられない（")
    assert error.strerror
    assert error.strerror in message
    assert message.endswith("--port でほかのポートを選ぶ")


def test_addr_in_use_errno_is_recognized(monkeypatch: pytest.MonkeyPatch):
    """BOOT-CAUSE-03：EADDRINUSE（Windows の 10048 も）は、使われているときの文。"""
    codes = {errno.EADDRINUSE, getattr(errno, "WSAEADDRINUSE", errno.EADDRINUSE)}
    for code in codes:

        def bind(self: socket.socket, address: object, code: int = code) -> None:
            raise OSError(code, "in use")

        monkeypatch.setattr(cli.socket.socket, "bind", bind)
        with pytest.raises(SystemExit) as info:
            cli.listen(8123)
        assert "ほかのプロセスが使っている" in str(info.value.code)


def access_record(path: str) -> logging.LogRecord:
    return logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        __file__,
        0,
        '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1:50000", "GET", path, "1.1", 200),
        None,
    )


@pytest.mark.parametrize(
    ("path", "shown"),
    [
        ("/screenshot?token=s3cret", "/screenshot"),
        ("/screenshot?", "/screenshot"),
        ("/screenshot", "/screenshot"),
        ("/nothing?a=1&b=s3cret", "/nothing"),
    ],
)
def test_access_log_hides_query(path: str, shown: str):
    """ERR-SECRET-01：アクセスのログの行から、? から後ろを外す。"""
    record = access_record(path)
    assert cli.HideQuery().filter(record) is True
    assert record.getMessage() == f'127.0.0.1:50000 - "GET {shown} HTTP/1.1" 200'


def test_access_log_filter_is_installed(monkeypatch: pytest.MonkeyPatch):
    """ERR-SECRET-01：起動すると、uvicorn のアクセスのログに一度だけ掛かる。"""

    def run(
        server: cli.uvicorn.Server, sockets: list[socket.socket] | None = None
    ) -> None:
        return None

    monkeypatch.setattr(cli.uvicorn.Server, "run", run)
    monkeypatch.setattr(cli.uvicorn.Config, "configure_logging", no_logging_config)
    cli.main(["--port", str(free_port())])
    cli.main(["--port", str(free_port())])
    access = logging.getLogger("uvicorn.access")
    assert sum(isinstance(f, cli.HideQuery) for f in access.filters) == 1
    record = access_record("/screenshot?token=s3cret")
    assert access.filter(record)
    assert "s3cret" not in record.getMessage()
