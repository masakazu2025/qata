import pytest

from qata_agent.core.command import CommandOutput
from qata_agent.core.problem import (
    CommandNotFoundError,
    CommandStartFailedError,
    CommandTimedOutError,
    InvalidPathError,
    NoSuchDirectoryError,
)
from qata_agent.features.run_command import FEATURE, RunCommandArguments, run_command


class FakeRunner:
    def __init__(self, result: CommandOutput | Exception) -> None:
        self.result = result
        self.calls: list[tuple[list[str], str | None]] = []

    def run(self, argv: list[str], cwd: str | None) -> CommandOutput:
        self.calls.append((argv, cwd))
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def _out(
    code: int = 0, out: bytes = b"", err: bytes = b"", *, cut: bool = False
) -> CommandOutput:
    return CommandOutput(code, out, err, cut, False)


def _run(runner: FakeRunner, **kw: object) -> dict[str, object]:
    args = RunCommandArguments.model_validate({"argv": ["reg", "query"], **kw})
    return run_command(args, runner)


def test_CMD_SEQ_01_argvとcwdをそのまま渡し結果を返す() -> None:
    """CMD-SEQ-01"""
    r = FakeRunner(_out(0, b"ok", b"e"))
    got = _run(r, cwd="C:\\work")
    assert r.calls == [(["reg", "query"], "C:\\work")]
    assert got == {
        "exit_code": 0,
        "stdout": "ok",
        "stderr": "e",
        "stdout_truncated": False,
        "stderr_truncated": False,
    }


@pytest.mark.parametrize("cwd", ["work", "", "C:", "C:\\a\0b"])
def test_CMD_SEQ_02_絶対パスでないcwdは起動せずに断る(cwd: str) -> None:
    """CMD-SEQ-02。確かめを外すと起動して落ちる"""
    r = FakeRunner(_out())
    with pytest.raises(InvalidPathError):
        _run(r, cwd=cwd)
    assert r.calls == []


@pytest.mark.parametrize(
    "bad",
    [
        {"argv": []},
        {"argv": ["a\0b"]},
        {"argv": ["C:\\app\\run.bat"]},  # CMD-SEQ-09
        {"argv": ["RUN.CMD", "x"]},  # CMD-SEQ-09
        {"argv": ["run.bat. "]},  # CMD-SEQ-09。末尾の . と空白は Windows が落とす
        {"argv": "reg"},
        {"argv": [1]},
        {"argv": ["a"], "cwd": None},
        {"argv": ["a"], "extra": 1},
    ],
)
def test_CMD_SEQ_02_形の誤ったargvとcwdと余計な欄は断る(bad: dict[str, object]) -> None:
    """CMD-SEQ-02、CMD-SEQ-09"""
    with pytest.raises(ValueError, match=r"argv|cwd|extra"):
        FEATURE.arguments.model_validate(bad)


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (NotADirectoryError(), NoSuchDirectoryError),  # CMD-SEQ-03
        (FileNotFoundError(), CommandNotFoundError),  # CMD-SEQ-04
        (PermissionError(), CommandStartFailedError),  # CMD-SEQ-05
        (OSError(), CommandStartFailedError),  # CMD-SEQ-05
        (TimeoutError(), CommandTimedOutError),  # CMD-SEQ-06
    ],
)
def test_起動と待ちの失敗を契約のコードの例外にする(
    error: Exception, expected: type[Exception]
) -> None:
    """CMD-SEQ-03、CMD-SEQ-04、CMD-SEQ-05、CMD-SEQ-06"""
    with pytest.raises(expected):
        _run(FakeRunner(error))


def test_CMD_SEQ_05_起動の失敗の文にargvを載せない() -> None:
    """CMD-SEQ-05。秘密の入りうる引数を文に出さない"""
    with pytest.raises(CommandStartFailedError) as e:
        _run(FakeRunner(OSError("secret-token")), cwd="C:\\w")
    assert "secret" not in e.value.detail


def test_CMD_SEQ_01_終了コードは0以外でも成功で符号なしのまま返す() -> None:
    """CMD-SEQ-01"""
    got = _run(FakeRunner(_out(0xC0000005)))
    assert got["exit_code"] == 3221225477


def test_CMD_OUT_01_cp932で読み改行は変えない() -> None:
    """CMD-OUT-01"""
    got = _run(FakeRunner(_out(0, "日本語\r\nA\n".encode("cp932"))))
    assert got["stdout"] == "日本語\r\nA\n"


def test_CMD_OUT_03_読めないバイトは置き換えて断らない() -> None:
    """CMD-OUT-03。errors=replace を外すと落ちる"""
    got = _run(FakeRunner(_out(0, b"a\x81", b"\x81 ")))
    assert got["stdout"] == "a\ufffd"
    assert got["stderr"] == "\ufffd "


def test_CMD_OUT_02_切ったことを返す() -> None:
    """CMD-OUT-02"""
    got = _run(FakeRunner(CommandOutput(0, b"x", b"", True, False)))
    assert got["stdout_truncated"] is True
    assert got["stderr_truncated"] is False


def test_CMD_OUT_04_切った境目の読めないバイトも置き換えて切ったことを返す() -> None:
    """CMD-OUT-04"""
    cut = "あ".encode("cp932")[:1]
    got = _run(FakeRunner(CommandOutput(0, b"a" + cut, b"", True, False)))
    assert got["stdout"] == "a\ufffd"
    assert got["stdout_truncated"] is True
