import logging

import pytest

from qata_agent.runtime import log


def test_ログは一件を一行にし文脈を後ろに並べる() -> None:
    record = logging.LogRecord("n", logging.INFO, "f", 1, "a\nb", None, None)
    with log.context(operation="take_screenshot", code="x"):
        line = log.Formatter().format(record)
    assert "\n" not in line
    assert line.endswith("a\\nb operation=take_screenshot code=x")


def test_使えない文脈のkeyは断る() -> None:
    with pytest.raises(ValueError, match="bad"), log.context(bad="1"):
        pass
