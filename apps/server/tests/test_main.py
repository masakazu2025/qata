"""起動の設定。図や表は docs/design/startup.md。"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
from typing import Any

import pytest

from qata_server import __main__ as entry
from qata_server.operations.key_names import KeyNamesError

from .conftest import free_port

DEFAULT = "http://127.0.0.1:8000"
ARG = "http://127.0.0.1:8001"
ENV = "http://192.0.2.5:8000"
BAD = "http://127.0.0.1:abc"


def test_defaults():
    """BOOT-COMB-01、BOOT-RANGE-01：何も渡さなければ、既定のポートと場所。"""
    args = entry.parse_args([], environ={})
    assert args.port == 8100
    assert args.agent_url == DEFAULT


def test_port_and_agent_url_can_be_changed():
    """BOOT-COMB-05、BOOT-RANGE-06：引数で変えられ、末尾の / は除く。"""
    args = entry.parse_args(["--port", "8123", "--agent-url", ARG + "/"], environ={})
    assert args.port == 8123
    assert args.agent_url == ARG


def test_agent_url_from_environment():
    """BOOT-COMB-03、BOOT-COMB-07：環境変数で変えられ、引数のほうが勝つ。"""
    environ = {"QATA_AGENT_URL": ENV}
    assert entry.parse_args([], environ=environ).agent_url == ENV
    args = entry.parse_args(["--agent-url", ARG], environ=environ)
    assert args.agent_url == ARG


@pytest.mark.parametrize("value", ["", "  "])
def test_empty_environment_is_not_set(value: str):
    """BOOT-COMB-02：空の環境変数は、設定していないものとして扱う。"""
    args = entry.parse_args([], environ={"QATA_AGENT_URL": value})
    assert args.agent_url == DEFAULT


def test_bad_environment_names_the_variable(capsys: pytest.CaptureFixture[str]):
    """BOOT-COMB-04、BOOT-CAUSE-04：誤りは環境変数の名前で知らせる。"""
    with pytest.raises(SystemExit) as info:
        entry.parse_args([], environ={"QATA_AGENT_URL": BAD})
    assert info.value.code == 2
    err = capsys.readouterr().err
    assert "QATA_AGENT_URL" in err
    assert "--agent-url" not in err.split("error:", 1)[1]


def test_argument_wins_over_bad_environment():
    """BOOT-COMB-08：引数があれば、環境変数は確かめない。"""
    environ = {"QATA_AGENT_URL": "not a url"}
    args = entry.parse_args(["--agent-url", ARG], environ=environ)
    assert args.agent_url == ARG


# 組み合わせの表の、すべての列
ARGS = {"なし": [], "正しい": ["--agent-url", ARG], "誤り": ["--agent-url", BAD]}
ENVS: dict[str, dict[str, str]] = {
    "ない": {},
    "空": {"QATA_AGENT_URL": " "},
    "正しい": {"QATA_AGENT_URL": ENV},
    "誤り": {"QATA_AGENT_URL": BAD},
}


@pytest.mark.parametrize(
    ("arg", "env", "expected"),
    [
        pytest.param("なし", "ない", DEFAULT, id="BOOT-COMB-01"),
        pytest.param("なし", "空", DEFAULT, id="BOOT-COMB-02"),
        pytest.param("なし", "正しい", ENV, id="BOOT-COMB-03"),
        pytest.param("なし", "誤り", "QATA_AGENT_URL", id="BOOT-COMB-04"),
        pytest.param("正しい", "ない", ARG, id="BOOT-COMB-05"),
        pytest.param("正しい", "空", ARG, id="BOOT-COMB-06"),
        pytest.param("正しい", "正しい", ARG, id="BOOT-COMB-07"),
        pytest.param("正しい", "誤り", ARG, id="BOOT-COMB-08"),
        pytest.param("誤り", "ない", "--agent-url", id="BOOT-COMB-09"),
        pytest.param("誤り", "空", "--agent-url", id="BOOT-COMB-10"),
        pytest.param("誤り", "正しい", "--agent-url", id="BOOT-COMB-11"),
        pytest.param("誤り", "誤り", "--agent-url", id="BOOT-COMB-12"),
    ],
)
def test_agent_url_resolution(
    arg: str, env: str, expected: str, capsys: pytest.CaptureFixture[str]
):
    """BOOT-COMB-01〜12：引数と環境変数の、すべての組み合わせ。"""
    if expected.startswith("http"):
        assert entry.parse_args(ARGS[arg], environ=ENVS[env]).agent_url == expected
        return
    # 止まるときは、誤りのあるほうの名前だけで知らせる
    with pytest.raises(SystemExit) as info:
        entry.parse_args(ARGS[arg], environ=ENVS[env])
    assert info.value.code == 2
    message = capsys.readouterr().err.split("error:", 1)[1]
    assert expected in message
    other = "QATA_AGENT_URL" if expected == "--agent-url" else "--agent-url"
    assert other not in message


@pytest.mark.parametrize(
    "value",
    [
        pytest.param("1", id="BOOT-RANGE-01-low"),
        pytest.param("65535", id="BOOT-RANGE-01-high"),
    ],
)
def test_port_boundaries_are_accepted(value: str):
    """BOOT-RANGE-01：ポートの境界は受け付ける。"""
    assert entry.parse_args(["--port", value], environ={}).port == int(value)


@pytest.mark.parametrize(
    ("value", "message"),
    [
        pytest.param("0", "1〜65535", id="BOOT-CAUSE-02-0"),
        pytest.param("65536", "1〜65535", id="BOOT-CAUSE-02-65536"),
        pytest.param("70000", "1〜65535", id="BOOT-CAUSE-02-70000"),
        pytest.param("abc", "invalid port value", id="BOOT-CAUSE-01-abc"),
        pytest.param("", "invalid port value", id="BOOT-CAUSE-01-empty"),
        pytest.param("8100.5", "invalid port value", id="BOOT-CAUSE-01-float"),
    ],
)
def test_rejects_bad_port(value: str, message: str, capsys: pytest.CaptureFixture[str]):
    """BOOT-CAUSE-01、BOOT-CAUSE-02：使えないポートは、待ち受ける前に止まる。"""
    with pytest.raises(SystemExit) as info:
        entry.parse_args(["--port", value], environ={})
    assert info.value.code == 2
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    "value",
    # 全角の数字を断ることを確かめる
    ["+8100", "8_100", " 8100 ", "８１００", "-1", "0x1f"],  # noqa: RUF001
)
def test_port_spelling_variants_are_rejected(
    value: str, capsys: pytest.CaptureFixture[str]
):
    """BOOT-RANGE-02、BOOT-CAUSE-01：半角の数字だけを受け付ける。"""
    with pytest.raises(SystemExit) as info:
        entry.parse_args(["--port", value], environ={})
    assert info.value.code == 2
    assert "invalid port value" in capsys.readouterr().err


def test_port_with_leading_zero_is_accepted():
    """BOOT-RANGE-02：前の 0 は受け付ける。"""
    assert entry.parse_args(["--port", "08100"], environ={}).port == 8100


AT = "qata-agent の場所に、ユーザー名やパスワード（…@）は付けない"
Q = "qata-agent の場所に ? や # は付けない"
BOTH = "qata-agent の場所に、ユーザー名やパスワード（…@）や、? や # は付けない"
SCHEME = (
    "qata-agent の場所は、http:// か https:// で始まり、名前（ホスト）のある URL にする"
)
UNREADABLE = (
    "qata-agent の場所を URL として読めない（ポートは数字、IPv6 は [ ] で囲む）"
)
PORT = "qata-agent の場所のポートは 1〜65535 にする"

# 秘密を入れた場所と、出す文。どれも、入れた URL を一部も出さない
SECRET_URLS = [
    pytest.param("http://user:secret@127.0.0.1:8000", AT, id="BOOT-CAUSE-05"),
    pytest.param("http://user:secret@127.0.0.1:abc", AT, id="BOOT-CAUSE-05-port"),
    pytest.param("http://user:secret@127.0.0.1:99999", AT, id="BOOT-CAUSE-05-range"),
    pytest.param("ftp://user:secret@127.0.0.1", AT, id="BOOT-CAUSE-05-scheme"),
    pytest.param("http://user:secret@", AT, id="BOOT-CAUSE-05-no-host"),
    pytest.param("user://secret@h:8000", AT, id="BOOT-CAUSE-05-slashes"),
    pytest.param("user:pw@h/x://y", AT, id="BOOT-CAUSE-05-no-scheme"),
    pytest.param("u:pw@h:8000/a://b@c", AT, id="BOOT-CAUSE-05-later-scheme"),
    pytest.param("http://127.0.0.1:8000/?token=secret", Q, id="BOOT-CAUSE-06-query"),
    pytest.param("http://127.0.0.1:8000/#secret", Q, id="BOOT-CAUSE-06-fragment"),
    pytest.param("http://user:pa#ss@127.0.0.1:8000", BOTH, id="BOOT-CAUSE-06-hash"),
    pytest.param("http://user:pa?ss@127.0.0.1:8000", BOTH, id="BOOT-CAUSE-06-qmark"),
    pytest.param(
        "http://127.0.0.1:8000/?token=abc@SECRETTAIL", BOTH, id="BOOT-CAUSE-06-tail"
    ),
    pytest.param(
        "http://127.0.0.1:8000/#k=v@SECRETTAIL", BOTH, id="BOOT-CAUSE-06-hash-tail"
    ),
    pytest.param("http://u:p@h/?q=a@b", BOTH, id="BOOT-CAUSE-06"),
]


def error_line(capsys: pytest.CaptureFixture[str]) -> str:
    err = capsys.readouterr().err
    return err.split("error:", 1)[1].strip()


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        pytest.param("127.0.0.1:8000", SCHEME, id="BOOT-RANGE-03"),
        pytest.param(BAD, UNREADABLE, id="BOOT-RANGE-05"),
        pytest.param("http://127.0.0.1:0", PORT, id="BOOT-RANGE-05-0"),
        pytest.param("http://h/?a=1", Q, id="BOOT-RANGE-08"),
        pytest.param("http://h/#a", Q, id="BOOT-RANGE-08-fragment"),
    ],
)
def test_rejects_bad_agent_url(
    url: str, expected: str, capsys: pytest.CaptureFixture[str]
):
    """BOOT-CAUSE-03：使えない場所は、--agent-url の誤りとして止まる。

    文は、どの設定から来たかと、何が誤りかだけ。入れた URL は出さない。
    """
    with pytest.raises(SystemExit) as info:
        entry.parse_args(["--agent-url", url], environ={})
    assert info.value.code == 2
    assert error_line(capsys) == f"argument --agent-url: {expected}"


@pytest.mark.parametrize(("url", "expected"), SECRET_URLS)
def test_secrets_in_argument_are_not_echoed(
    url: str, expected: str, capsys: pytest.CaptureFixture[str]
):
    """BOOT-CAUSE-05、BOOT-CAUSE-06、BOOT-RANGE-07：秘密のある場所でも、URL を出さない。

    ほかの誤りと一緒でも、確かめの順番によらない。
    """
    with pytest.raises(SystemExit) as info:
        entry.parse_args(["--agent-url", url], environ={})
    assert info.value.code == 2
    err = capsys.readouterr().err
    assert err.split("error:", 1)[1].strip() == f"argument --agent-url: {expected}"
    for piece in ("secret", "SECRETTAIL", "user", "pa", "ss", "pw", "127.0.0.1"):
        assert piece not in err


@pytest.mark.parametrize(("url", "expected"), SECRET_URLS)
def test_secrets_in_environment_are_not_echoed(
    url: str, expected: str, capsys: pytest.CaptureFixture[str]
):
    """BOOT-CAUSE-06、BOOT-CAUSE-04：環境変数の誤りの文にも、URL を出さない。"""
    with pytest.raises(SystemExit) as info:
        entry.parse_args([], environ={"QATA_AGENT_URL": url})
    assert info.value.code == 2
    err = capsys.readouterr().err
    assert err.split("error:", 1)[1].strip() == f"環境変数 QATA_AGENT_URL：{expected}"
    for piece in ("secret", "SECRETTAIL", "user", "pa", "ss", "pw", "127.0.0.1"):
        assert piece not in err


def test_unknown_argument_stops(capsys: pytest.CaptureFixture[str]):
    """BOOT-CAUSE-07、EP-RANGE-01：待ち受けるアドレスは変えられない。"""
    with pytest.raises(SystemExit) as info:
        # 渡しても断られることを確かめる。待ち受けはしない
        entry.parse_args(["--host", "0.0.0.0"], environ={})  # noqa: S104
    assert info.value.code == 2
    assert "unrecognized arguments" in capsys.readouterr().err


def test_listens_on_loopback_only(monkeypatch: pytest.MonkeyPatch):
    """EP-RANGE-01：127.0.0.1 だけで待ち受ける。"""
    seen: dict[str, Any] = {}

    def fake_run(app: object, **kwargs: Any) -> None:
        seen.update(kwargs)

    monkeypatch.setattr(entry.uvicorn, "run", fake_run)
    monkeypatch.delenv("QATA_AGENT_URL", raising=False)
    entry.main(["--port", "8123"])
    # log_config=None は、ログを log.py の形のままにするため（LOG-FORM-08）
    assert seen == {"host": "127.0.0.1", "port": 8123, "log_config": None}


def test_starts_without_agent(monkeypatch: pytest.MonkeyPatch):
    """BOOT-CAUSE-09：起動のときは、qata-agent を確かめない。"""
    started: list[bool] = []

    def fake_run(app: object, **kwargs: Any) -> None:
        started.append(True)

    monkeypatch.setattr(entry.uvicorn, "run", fake_run)
    monkeypatch.delenv("QATA_AGENT_URL", raising=False)
    entry.main(["--agent-url", f"http://127.0.0.1:{free_port()}"])
    assert started == [True]


def test_port_in_use_stops_with_startup_failure():
    """BOOT-CAUSE-08：ポートが使われていれば、終了コード 3 で止まる。"""
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        # 引数は、このテストが決めた値だけ
        done = subprocess.run(  # noqa: S603
            [sys.executable, "-m", "qata_server", "--port", str(port)],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            env=os.environ | {"QATA_AGENT_URL": "", "PYTHONIOENCODING": "utf-8"},
        )
    assert done.returncode == 3
    assert "error while attempting to bind on address" in done.stderr


def test_unreadable_key_names_stop_before_listening(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    """KEY-CAUSE-05：キーの名前の一覧を読めなければ、待ち受ける前に止まる。"""
    started: list[bool] = []

    def unreadable() -> tuple[str, ...]:
        raise KeyNamesError("JSON として読めない")

    def fake_run(app: object, **kwargs: Any) -> None:
        started.append(True)

    monkeypatch.setattr(entry, "key_names", unreadable)
    monkeypatch.setattr(entry.uvicorn, "run", fake_run)
    monkeypatch.delenv("QATA_AGENT_URL", raising=False)
    with pytest.raises(SystemExit) as info:
        entry.main([])
    assert info.value.code == 2
    assert capsys.readouterr().err == (
        "qata-server: キーの名前の一覧（contracts/schemas/key-name.schema.json）"
        "を読めない：JSON として読めない\n"
    )
    assert started == []
