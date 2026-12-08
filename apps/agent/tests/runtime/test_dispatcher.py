import logging

import pytest

from qata_agent.core.feature import Feature
from qata_agent.core.problem import InvalidArgumentsError, UnknownFunctionError
from qata_agent.runtime.dispatcher import Dispatcher
from qata_agent.runtime.registry import load_features
from tests.conftest import EchoArguments, Recorder


def make(recorder: Recorder) -> Dispatcher:
    return Dispatcher({"echo": Feature("echo", EchoArguments, recorder.run)})


def test_CALL_SEQ_01_実行する機能の名前をログに一行出して機能を実行する(
    recorder: Recorder, caplog: pytest.LogCaptureFixture
) -> None:
    """CALL-SEQ-01"""
    caplog.set_level(logging.INFO)
    make(recorder).dispatch("echo", {"value": 3})
    assert recorder.calls == [EchoArguments(value=3)]
    lines = [r.getMessage() for r in caplog.records if "execute" in r.getMessage()]
    assert lines == ["execute function=echo"]


def test_CALL_RULE_05_知らない機能の名前は機能を呼ばずログも出さずに断る(
    recorder: Recorder, caplog: pytest.LogCaptureFixture
) -> None:
    """CALL-RULE-05"""
    caplog.set_level(logging.INFO)
    with pytest.raises(UnknownFunctionError):
        make(recorder).dispatch("no_such_function", {})
    assert recorder.calls == []
    assert "execute" not in caplog.text


def test_CALL_RULE_06_引数が合わなければ機能を呼ばずログも出さずに断る(
    recorder: Recorder, caplog: pytest.LogCaptureFixture
) -> None:
    """CALL-RULE-06"""
    caplog.set_level(logging.INFO)
    with pytest.raises(InvalidArgumentsError) as e:
        make(recorder).dispatch("echo", {"value": "secret-text"})
    assert recorder.calls == []
    assert "execute" not in caplog.text
    assert "secret-text" not in e.value.detail


def test_登録の表にスクリーンショットの機能がある() -> None:
    assert "take_screenshot" in load_features()


def test_CALL_RULE_05_外した四つの機能の名前は知らない機能として断る() -> None:
    """CALL-RULE-05"""
    features = load_features()
    dispatcher = Dispatcher(features)
    for name in ("list_directory", "get_file_info", "read_file", "write_file"):
        assert name not in features
        with pytest.raises(UnknownFunctionError):
            dispatcher.dispatch(name, {})
