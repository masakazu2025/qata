import argparse

import pytest

from qata_server.settings import (
    DEFAULT_AGENT_URL,
    DEFAULT_PORT,
    Settings,
    agent_url,
    parse_args,
    port,
)


def test_引数を省くと既定のポートと既定の呼ぶ先になる() -> None:
    assert parse_args([]) == Settings(DEFAULT_PORT, DEFAULT_AGENT_URL)
    assert (DEFAULT_PORT, DEFAULT_AGENT_URL) == (8100, "http://127.0.0.1:8101")


def test_ポートと呼ぶ先を引数で変えられる() -> None:
    assert parse_args(
        ["--port", "9000", "--agent-url", "http://10.0.0.5:9001/"]
    ) == Settings(9000, "http://10.0.0.5:9001")


@pytest.mark.parametrize("value", ["1", "65535"])
def test_ポートの境界は通る(value: str) -> None:
    assert port(value) == int(value)


@pytest.mark.parametrize("value", ["0", "65536", "-1", "abc", ""])
def test_ポートの範囲の外は断る(value: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        port(value)


@pytest.mark.parametrize(
    "value",
    [
        "ftp://h",
        "h:80",
        "http://",
        "http://h:99999",
        "http://h:x",
        "http://u:p@h",
        "http://u@h",
        "http://h?x=1",
        "http://h/?",
        "http://h#f",
        "http://h/path",
    ],
)
def test_呼ぶ先の_URL_の誤りは断り入れた値を文に載せない(value: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError) as caught:
        agent_url(value)
    message = str(caught.value)
    for secret in ("u:p", "x=1", "path", "99999"):
        assert secret not in message


def test_呼ぶ先の_URL_は_https_とホスト名も受ける() -> None:
    assert agent_url("https://pc-01:8101") == "https://pc-01:8101"
