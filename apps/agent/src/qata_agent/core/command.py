"""コマンドを実行する部品の形。Windows の実装は windows/process.py。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

TIMEOUT_SECONDS = 30
MAX_OUTPUT_BYTES = 1024 * 1024


@dataclass(frozen=True)
class CommandOutput:
    """終わったコマンドの結果。出力は読んだままのバイト列（上限で切った分まで）。"""

    exit_code: int
    stdout: bytes
    stderr: bytes
    stdout_truncated: bool
    stderr_truncated: bool


class CommandPort(Protocol):
    """シェルを通さずにコマンドを起動し、終わるのを待つ Windows の部品。"""

    def run(self, argv: list[str], cwd: str | None) -> CommandOutput:
        """argv で起動し、終わったら終了コード（符号なし）と出力を返す。

        標準入力は空で閉じ、ウィンドウは出さない。argv[0] が見つからなければ
        FileNotFoundError、cwd がフォルダでなければ NotADirectoryError、上限の時間を
        超えたらプロセスと子孫を止めて TimeoutError、ほかの理由で起動できなければ
        OSError を投げる。
        """
        ...
