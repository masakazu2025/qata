from __future__ import annotations

from typing import Any

import pytest

from qata_server import __main__ as entry


def test_defaults():
    args = entry.parse_args([], environ={})
    assert args.port == 8100
    assert args.agent_url == "http://127.0.0.1:8000"


def test_port_and_agent_url_can_be_changed():
    args = entry.parse_args(
        ["--port", "8123", "--agent-url", "http://127.0.0.1:8001/"], environ={}
    )
    assert args.port == 8123
    assert args.agent_url == "http://127.0.0.1:8001"


def test_agent_url_from_environment():
    environ = {"QATA_AGENT_URL": "http://192.0.2.5:8000"}
    assert entry.parse_args([], environ=environ).agent_url == "http://192.0.2.5:8000"
    # 引数のほうが勝つ
    args = entry.parse_args(["--agent-url", "http://127.0.0.1:8001"], environ=environ)
    assert args.agent_url == "http://127.0.0.1:8001"


@pytest.mark.parametrize(
    "argv", [["--port", "0"], ["--port", "70000"], ["--agent-url", "127.0.0.1:8000"]]
)
def test_rejects_bad_values(argv: list[str]):
    with pytest.raises(SystemExit):
        entry.parse_args(argv, environ={})


def test_listens_on_loopback_only(monkeypatch: pytest.MonkeyPatch):
    seen: dict[str, Any] = {}

    def fake_run(app: object, **kwargs: Any) -> None:
        seen.update(kwargs)

    monkeypatch.setattr(entry.uvicorn, "run", fake_run)
    monkeypatch.delenv("QATA_AGENT_URL", raising=False)
    entry.main(["--port", "8123"])
    assert seen == {"host": "127.0.0.1", "port": 8123}
