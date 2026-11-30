"""ログの形と文脈。docs/design/logging.md（LOG-FORM・LOG-CTX・LOG-OUT・LOG-LEVEL）。"""

from __future__ import annotations

import io
import logging
import logging.config
import re
import socket
import sys
import threading
from collections.abc import Iterator

import pytest

from qata_agent import __main__ as cli
from qata_agent import log
from qata_agent.app import create_app
from qata_agent.runner import TimedRunner
from qata_agent.windows.screenshot import ScreenshotError

from .conftest import make_client, no_logging_config, png_bytes
from .test_runner import wait_until

HEAD = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}[+-]\d{2}:\d{2} "
    r"(?P<level>[A-Z]+) qata-agent (?P<name>\S+) (?P<rest>.*)$"
)


class Lines(logging.Handler):
    """qata_agent のログを、log.Formatter の形にして集める。"""

    def __init__(self) -> None:
        super().__init__()
        self.setFormatter(log.Formatter())
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(self.format(record))


@pytest.fixture
def lines() -> Iterator[Lines]:
    handler = Lines()
    logger = logging.getLogger("qata_agent")
    old_level = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    yield handler
    logger.removeHandler(handler)
    logger.setLevel(old_level)


def record(
    message: str, *args: object, name: str = "qata_agent.x"
) -> logging.LogRecord:
    return logging.LogRecord(name, logging.WARNING, __file__, 0, message, args, None)


def test_one_line_head():
    """LOG-FORM-01：時刻（ミリ秒とタイムゾーンまで）・レベル・アプリ・ロガー・文の一行。"""
    line = log.Formatter().format(record("撮れなかった: %s", "x"))
    match = HEAD.match(line)
    assert match, line
    assert match["level"] == "WARNING"
    assert match["name"] == "qata_agent.x"
    assert match["rest"] == "撮れなかった: x"


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_newline_in_message_stays_one_line(newline: str):
    """LOG-FORM-02：文の中の改行は \\n の二文字にし、一行のまま出す。"""
    line = log.Formatter().format(record(f"一行目{newline}二行目"))
    assert "\n" not in line
    assert "\r" not in line
    assert line.endswith("一行目\\n二行目")


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\n\n"])
def test_trailing_newline_is_dropped(newline: str):
    """LOG-FORM-02：文の終わりの改行は落とし、文脈がすぐあとに続く。"""
    with log.context(operation="screenshot"):
        line = log.Formatter().format(record(f"Exception in ASGI application{newline}"))
    assert line.endswith(" Exception in ASGI application operation=screenshot")


@pytest.mark.parametrize(
    ("values", "tail"),
    [
        pytest.param({}, "文", id="none"),
        pytest.param({"operation": "screenshot"}, "文 operation=screenshot", id="one"),
        pytest.param(
            {"code": "screenshot_failed", "run": 7, "operation": "screenshot"},
            "文 operation=screenshot run=7 code=screenshot_failed",
            id="ordered",
        ),
        pytest.param({"operation": None, "step": 2}, "文 step=2", id="none-value"),
    ],
)
def test_context_follows_message_in_key_order(
    values: dict[str, str | int | None], tail: str
):
    """LOG-FORM-03：文脈は文のあとに決まった順で並べ、入っていない key は出さない。"""
    with log.context(**values):
        line = log.Formatter().format(record("文"))
    assert line.endswith(f"qata_agent.x {tail}")


def test_stack_follows_the_head_line():
    """LOG-FORM-04：スタックは一行目のあとの行に出し、一行目だけで分かるようにする。"""
    try:
        raise OSError("query failed")
    except OSError:
        rec = logging.LogRecord(
            "qata_agent.x", logging.WARNING, __file__, 0, "倒した", (), sys.exc_info()
        )
    with log.context(operation="screenshot"):
        first, *stack = log.Formatter().format(rec).split("\n")
    assert first.endswith("倒した operation=screenshot")
    assert stack[0] == "Traceback (most recent call last):"
    assert stack[-1] == "OSError: query failed"


def test_nested_context_adds_and_restores():
    """LOG-CTX-04：内側が足し（同じ key は内側が勝つ）、抜けたら外側に戻る。"""
    with log.context(operation="screenshot", run=1):
        with log.context(run=2, step=3):
            assert log.current() == {"operation": "screenshot", "step": "3", "run": "2"}
        assert log.current() == {"operation": "screenshot", "run": "1"}
    assert log.current() == {}


def test_unknown_key_is_refused():
    """LOG-CTX-05：決まった五つのほかの key は ValueError。文脈は変えない。"""
    with (
        pytest.raises(ValueError, match="使えない key: path, user"),
        log.context(user="x", path="/screenshot"),
    ):
        pass
    assert log.current() == {}


def test_route_sets_operation_for_capture_thread():
    """LOG-CTX-01・LOG-CTX-02：口で operation を入れ、撮る処理のスレッドに引き継ぐ。"""
    seen: list[dict[str, str]] = []

    def capture() -> bytes:
        seen.append(log.current())
        return png_bytes()

    res = make_client(create_app(capture)).get("/screenshot")
    assert res.status_code == 200
    assert seen == [{"operation": "screenshot"}]
    assert log.current() == {}


def test_screenshot_failed_warning_has_operation_and_code(lines: Lines):
    """LOG-CTX-03・LOG-LEVEL-01：screenshot_failed の警告に operation と code。"""

    def fail() -> bytes:
        raise ScreenshotError("画面を撮れなかった: x")

    res = make_client(create_app(fail)).get("/screenshot?token=s3cret")
    assert res.status_code == 503
    [line] = [x for x in lines.lines if " qata_agent.app " in x]
    match = HEAD.match(line)
    assert match, line
    assert match["level"] == "WARNING"
    assert match["rest"] == (
        "画面を撮れなかった: x operation=screenshot code=screenshot_failed"
    )
    assert "s3cret" not in line


def test_late_capture_warning_keeps_operation(lines: Lines):
    """LOG-CTX-02・LOG-LEVEL-03：口を出たあとに終わった撮る処理の警告にも operation。"""
    gate = threading.Event()
    finished = threading.Event()

    def capture() -> bytes:
        assert gate.wait(30)
        finished.set()
        return png_bytes()

    app = create_app(capture, capture_timeout=0.2)
    assert make_client(app).get("/screenshot").status_code == 503
    gate.set()
    assert finished.wait(5)
    runner: TimedRunner = app.state.screenshot.runner
    wait_until(lambda: runner.abandoned == 0)
    [line] = [x for x in lines.lines if " qata_agent.runner " in x]
    match = HEAD.match(line)
    assert match, line
    assert match["level"] == "WARNING"
    assert match["rest"].startswith("上限を過ぎた撮る処理が終わった")
    assert match["rest"].endswith(" operation=screenshot")


def test_main_passes_log_config(monkeypatch: pytest.MonkeyPatch):
    """LOG-OUT-01：起動すると、uvicorn に log.py の設定を渡す。"""
    seen: list[object] = []

    def run(
        server: cli.uvicorn.Server, sockets: list[socket.socket] | None = None
    ) -> None:
        seen.append(server.config.log_config)

    monkeypatch.setattr(cli.uvicorn.Server, "run", run)
    monkeypatch.setattr(cli.uvicorn.Config, "configure_logging", no_logging_config)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    cli.main(["--port", str(port)])
    assert seen == [log.config()]


LOGGERS = ["", "qata_agent", "uvicorn", "uvicorn.error", "uvicorn.access"]


@pytest.fixture
def restore_logging() -> Iterator[None]:
    """dictConfig で変えるロガーの受け手と段を、テストのあとに戻す。"""
    saved = [
        (logger, logger.handlers[:], logger.level, logger.propagate, logger.disabled)
        for logger in map(logging.getLogger, LOGGERS)
    ]
    yield
    for logger, handlers, level, propagate, disabled in saved:
        logger.handlers = handlers
        logger.propagate = propagate
        logger.disabled = disabled
        logger.setLevel(level)  # 段ごとに出すかどうかの覚えも消す


@pytest.mark.usefixtures("restore_logging")
def test_config_formats_every_logger():
    """LOG-OUT-01：設定を入れると、qata-agent と uvicorn のどのログも LOG-FORM の形。"""
    buffer = io.StringIO()
    config = log.config()
    config["handlers"]["stderr"]["stream"] = buffer
    logging.config.dictConfig(config)
    with log.context(operation="screenshot"):
        logging.getLogger("qata_agent.app").warning("撮れなかった")
        logging.getLogger("qata_agent.x").info("中身の info")
        logging.getLogger("uvicorn.error").info("待ち受ける")
        logging.getLogger("uvicorn.access").info(
            '%s - "%s %s HTTP/%s" %d', "127.0.0.1:1", "GET", "/screenshot", "1.1", 200
        )
        logging.getLogger("httpx").info("ほかのライブラリの info は出さない")
    matches = [HEAD.match(x) for x in buffer.getvalue().splitlines()]
    assert all(matches), buffer.getvalue()
    assert [(m["level"], m["name"], m["rest"]) for m in matches if m] == [
        ("WARNING", "qata_agent.app", "撮れなかった operation=screenshot"),
        ("INFO", "qata_agent.x", "中身の info operation=screenshot"),
        ("INFO", "uvicorn.error", "待ち受ける operation=screenshot"),
        (
            "INFO",
            "uvicorn.access",
            '127.0.0.1:1 - "GET /screenshot HTTP/1.1" 200 operation=screenshot',
        ),
    ]


def test_config_sends_everything_through_formatter():
    """LOG-OUT-01：qata-agent と uvicorn（アクセスのログも）を同じ形で標準エラーに。"""
    config = log.config()
    assert config["formatters"]["qata"]["()"] is log.Formatter
    assert config["handlers"]["stderr"]["stream"] == "ext://sys.stderr"
    assert config["root"]["handlers"] == ["stderr"]
    loggers = config["loggers"]
    assert loggers["qata_agent"]["level"] == "INFO"
    assert loggers["uvicorn"]["handlers"] == ["stderr"]
    assert loggers["uvicorn.access"]["handlers"] == ["stderr"]
    # root の段は変えない（ほかのライブラリの info を出さない）
    assert "level" not in config["root"]


def test_access_line_hides_query():
    """LOG-OUT-02・ERR-SECRET-01：アクセスのログも LOG-FORM の形で、? から後ろを外す"""
    rec = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        __file__,
        0,
        '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1:50000", "GET", "/screenshot?token=s3cret", "1.1", 200),
        None,
    )
    assert cli.HideQuery().filter(rec)
    match = HEAD.match(log.Formatter().format(rec))
    assert match
    assert match["name"] == "uvicorn.access"
    assert match["rest"] == '127.0.0.1:50000 - "GET /screenshot HTTP/1.1" 200'
