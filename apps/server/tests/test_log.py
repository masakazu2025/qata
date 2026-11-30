"""ログの形と文脈。図や表は docs/design/logging.md（LOG-FORM）。"""

from __future__ import annotations

import io
import logging
import re
from collections.abc import Callable

import pytest

from qata_server import log

LINE = re.compile(
    r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3} "
    r"(?P<level>[A-Z]+) qata-server (?P<name>\S+) (?P<rest>.*)$"
)

logger = logging.getLogger("qata_server.test")

Lines = Callable[[], list[str]]


def parsed(log_lines: Lines) -> list[re.Match[str]]:
    found = [LINE.fullmatch(line) for line in log_lines()]
    assert all(found), log_lines()
    return [m for m in found if m]


def only_line(log_lines: Lines) -> re.Match[str]:
    found = parsed(log_lines)
    assert len(found) == 1
    return found[0]


def test_line_without_context(log_lines: Lines):
    """LOG-FORM-01、LOG-FORM-03：時刻・レベル・アプリ・ロガー・文の一行。文で終わる。"""
    logger.info("ツールが呼ばれた")
    found = only_line(log_lines)
    assert found["level"] == "INFO"
    assert found["name"] == "qata_server.test"
    assert found["rest"] == "ツールが呼ばれた"


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        pytest.param(
            {"code": "agent_error", "operation": "take_screenshot"},
            "operation=take_screenshot code=agent_error",
            id="LOG-FORM-02",
        ),
        pytest.param(
            {"run": "r1", "step": 3, "procedure": "p1", "operation": "key"},
            "operation=key procedure=p1 step=3 run=r1",
            id="LOG-FORM-02-all",
        ),
    ],
)
def test_context_follows_the_message(
    log_lines: Lines, values: dict[str, object], expected: str
):
    """LOG-FORM-02：文脈は文のあとに、決めた順の key=value で並べる。"""
    with log.add_context(**values):
        logger.warning("x")
    assert only_line(log_lines)["rest"] == f"x {expected}"


def test_newlines_become_one_line(log_lines: Lines):
    """LOG-FORM-04：文の改行も、例外のスタックも、一行にする。"""
    try:
        raise RuntimeError("中の様子")
    except RuntimeError:
        with log.add_context(code="internal_error"):
            logger.exception("一行目\r\n二行目")
    rest = only_line(log_lines)["rest"]
    assert rest.startswith("一行目\\r\\n二行目 code=internal_error\\nTraceback")
    assert rest.endswith("RuntimeError: 中の様子")


def test_context_is_restored(log_lines: Lines):
    """LOG-FORM-05：入れ子では内側が勝ち、抜けると元に戻る。"""
    with log.add_context(operation="outer", code="a"):
        with log.add_context(code="b"):
            logger.info("in")
        logger.info("out")
    logger.info("none")
    assert [m["rest"] for m in parsed(log_lines)] == [
        "in operation=outer code=b",
        "out operation=outer code=a",
        "none",
    ]


def test_unknown_context_name_is_refused():
    """LOG-FORM-06：決めた五つのほかの名前は、作る側の誤りとして断る。"""
    with pytest.raises(ValueError, match="user"), log.add_context(user="x"):
        pass


def test_setup_twice_keeps_one_handler():
    """LOG-FORM-07：何度 setup しても、一件は一行だけ出る。"""
    first, second = io.StringIO(), io.StringIO()
    log.setup(stream=first)
    log.setup(stream=second)
    logger.info("once")
    assert first.getvalue() == ""
    assert len(second.getvalue().splitlines()) == 1


@pytest.mark.parametrize(
    ("name", "level"),
    [
        pytest.param("uvicorn.error", logging.INFO, id="LOG-FORM-08"),
        pytest.param("uvicorn.access", logging.INFO, id="LOG-FORM-08-access"),
        pytest.param("mcp.server.lowlevel", logging.WARNING, id="LOG-FORM-08-mcp"),
    ],
)
def test_outside_loggers_use_the_same_line(log_lines: Lines, name: str, level: int):
    """LOG-FORM-08：uvicorn と MCP の SDK のログも、同じ一行の形で出す。"""
    with log.add_context(operation="take_screenshot"):
        logging.getLogger(name).log(level, "x\ny")
    found = only_line(log_lines)
    assert found["name"] == name
    assert found["rest"] == "x\\ny operation=take_screenshot"


@pytest.mark.parametrize(
    ("name", "level"),
    [
        pytest.param("mcp.server.lowlevel", logging.INFO, id="LOG-FORM-08-mcp-info"),
        pytest.param("uvicorn.error", logging.DEBUG, id="LOG-FORM-08-debug"),
    ],
)
def test_outside_loggers_below_their_level_are_quiet(
    log_lines: Lines, name: str, level: int
):
    """LOG-FORM-08：uvicorn は info から、MCP の SDK は warning から出す。"""
    logging.getLogger(name).log(level, "x")
    assert log_lines() == []


def test_outside_exception_is_one_line(log_lines: Lines):
    """LOG-FORM-08、LOG-FORM-04：uvicorn が出す例外のスタックも一行にする。"""
    try:
        raise RuntimeError("口の外")
    except RuntimeError:
        logging.getLogger("uvicorn.error").exception("Exception in ASGI application")
    rest = only_line(log_lines)["rest"]
    assert rest.startswith("Exception in ASGI application\\nTraceback")
