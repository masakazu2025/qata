"""機能 run_command。コマンドを実行し、終了コードと出力を返す。

docs/design/command.md。シェルを通さず、合否は判断しない（終了コードが 0 以外でも
成功で返す）。出力は cp932 で読み、読めないバイトは置き換える。
"""

from __future__ import annotations

from pathlib import PureWindowsPath
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..core.command import CommandPort
from ..core.feature import Feature
from ..core.problem import (
    CommandNotFoundError,
    CommandStartFailedError,
    CommandTimedOutError,
    InvalidPathError,
    NoSuchDirectoryError,
)
from ..windows.process import WindowsCommandRunner


class RunCommandArguments(BaseModel):
    """argv は一つ以上の文字列（.bat・.cmd・NUL は断る）、cwd は文字列"""

    model_config = ConfigDict(extra="forbid", strict=True)

    argv: list[str] = Field(min_length=1)
    cwd: str | None = None

    @field_validator("argv")
    @classmethod
    def _no_nul(cls, argv: list[str]) -> list[str]:
        """NUL は Windows のコマンドラインに載らず、載せると別の文字列で切れる。"""
        if any("\0" in a for a in argv):  # CMD-SEQ-02
            raise ValueError("argv に NUL は使えない")
        # CMD-SEQ-09。cmd.exe が暗黙に通ると、引数が変わって届く
        if argv[0].rstrip(" .").lower().endswith((".bat", ".cmd")):
            raise ValueError("argv[0] に .bat・.cmd は使えない")
        return argv

    @field_validator("cwd", mode="before")
    @classmethod
    def _reject_null(cls, value: object) -> object:
        """省くのと null は別。契約は文字列だけを認める。"""
        if value is None:
            raise ValueError("cwd は文字列だけ（省くなら欄ごと省く）")
        return value


def run_command(args: RunCommandArguments, runner: CommandPort) -> dict[str, Any]:
    if args.cwd is not None and (
        "\0" in args.cwd or not PureWindowsPath(args.cwd).is_absolute()
    ):  # CMD-SEQ-02。起動しない
        raise InvalidPathError("cwd は NUL を含まない絶対パスだけを受け付ける")
    try:
        out = runner.run(args.argv, args.cwd)  # CMD-SEQ-01
    except NotADirectoryError as e:  # CMD-SEQ-03
        raise NoSuchDirectoryError("cwd のフォルダがない（ファイルを含む）") from e
    except FileNotFoundError as e:  # CMD-SEQ-04
        raise CommandNotFoundError("argv[0] のプログラムが見つからない") from e
    except TimeoutError as e:  # CMD-SEQ-06
        raise CommandTimedOutError("上限の時間を超えたので止めた") from e
    except OSError as e:  # CMD-SEQ-05
        raise CommandStartFailedError(f"起動できなかった（{type(e).__name__}）") from e
    return {  # CMD-OUT-01、CMD-OUT-02、CMD-OUT-03、CMD-OUT-04
        "exit_code": out.exit_code,
        "stdout": out.stdout.decode("cp932", errors="replace"),
        "stderr": out.stderr.decode("cp932", errors="replace"),
        "stdout_truncated": out.stdout_truncated,
        "stderr_truncated": out.stderr_truncated,
    }


FEATURE = Feature(
    name="run_command",
    arguments=RunCommandArguments,
    run=lambda args: run_command(args, WindowsCommandRunner()),
)
