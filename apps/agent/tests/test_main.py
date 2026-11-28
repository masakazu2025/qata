from __future__ import annotations

import pytest

from qata_agent import __main__ as cli


def test_default_port():
    assert cli.parse_args([]).port == 8000


def test_port_can_be_changed():
    assert cli.parse_args(["--port", "8123"]).port == 8123


@pytest.mark.parametrize("value", ["0", "65536", "abc"])
def test_invalid_port(value):
    with pytest.raises(SystemExit):
        cli.parse_args(["--port", value])


def test_listens_only_on_loopback(monkeypatch):
    seen = {}
    monkeypatch.setattr(cli.uvicorn, "run", lambda app, **kwargs: seen.update(kwargs))
    cli.main(["--port", "8123"])
    assert seen == {"host": "127.0.0.1", "port": 8123}
