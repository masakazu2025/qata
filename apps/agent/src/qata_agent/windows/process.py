"""コマンドを実行する。CommandPort の Windows の実装（Popen とジョブオブジェクト）。

docs/design/command.md。シェルを通さず、argv を Windows の決まりで引用して渡す。
中断した状態で起こし、ジョブに入れてから動かすので、子孫もジョブに入る（時間切れでは
ジョブごと止める）。標準出力と標準エラー出力は別のスレッドで並行して読む。
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import threading
import time
from ctypes import wintypes
from typing import IO

from ..core.command import (
    MAX_OUTPUT_BYTES,
    TIMEOUT_SECONDS,
    CommandOutput,
)

_CREATE_NO_WINDOW = 0x08000000
_CREATE_SUSPENDED = 0x00000004
_PROCESS_ACCESS = 0x0001 | 0x0100 | 0x0800  # TERMINATE | SET_QUOTA | SUSPEND_RESUME
_CHUNK = 64 * 1024
_READER_GRACE_SECONDS = 2.0  # 本体が終わってから、パイプを持つ子孫を待つ長さ


class _Sink:
    """一本のパイプから読んだ分。上限を超えた分は捨てて、切ったことを残す。"""

    def __init__(self, limit: int) -> None:
        self.data = bytearray()
        self.truncated = False
        self._limit = limit

    def add(self, chunk: bytes) -> None:
        room = self._limit - len(self.data)
        if len(chunk) > room:
            self.truncated = True
        if room > 0:
            self.data += chunk[:room]


def _drain(stream: IO[bytes], sink: _Sink) -> None:
    # 上限を超えても読み続ける。読まないと、本体がパイプに書けずに止まる
    read1 = getattr(stream, "read1", stream.read)
    while chunk := read1(_CHUNK):
        sink.add(chunk)


class WindowsCommandRunner:
    def __init__(
        self,
        timeout: float = TIMEOUT_SECONDS,
        limit: int = MAX_OUTPUT_BYTES,
        grace: float = _READER_GRACE_SECONDS,
    ) -> None:
        self._timeout = timeout
        self._limit = limit
        self._grace = grace

    def run(self, argv: list[str], cwd: str | None) -> CommandOutput:
        if cwd is not None and not os.path.isdir(cwd):  # CMD-SEQ-03
            raise NotADirectoryError(20, "cwd is not a directory")
        job = _Job()
        try:
            proc = subprocess.Popen(  # noqa: S603  シェルを通さず、呼ぶ側が決めた argv を渡す機能
                argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=cwd,
                creationflags=_CREATE_NO_WINDOW | _CREATE_SUSPENDED,
            )  # CMD-SEQ-04、CMD-SEQ-05。見つからなければここで FileNotFoundError
        except BaseException:
            job.close()
            raise
        try:
            job.adopt(proc.pid)  # 動かす前にジョブへ入れる
        except BaseException:
            proc.kill()
            proc.wait()
            for s in (proc.stdout, proc.stderr):
                if s is not None:
                    s.close()
            job.close()
            raise
        return self._wait(proc, job)

    def _wait(self, proc: subprocess.Popen[bytes], job: _Job) -> CommandOutput:
        assert proc.stdout is not None  # noqa: S101  PIPE で起こした
        assert proc.stderr is not None  # noqa: S101  PIPE で起こした
        out, err = _Sink(self._limit), _Sink(self._limit)
        readers = [
            threading.Thread(target=_drain, args=(proc.stdout, out), daemon=True),
            threading.Thread(target=_drain, args=(proc.stderr, err), daemon=True),
        ]
        for t in readers:
            t.start()
        try:
            try:
                proc.wait(timeout=self._timeout)
            except subprocess.TimeoutExpired as e:  # CMD-RES-03、CMD-RES-04
                job.terminate()
                proc.wait()
                _join_until(readers, self._grace)
                raise TimeoutError("time limit exceeded") from e
            # CMD-RES-02。残った子孫が持つパイプは、二本合わせて猶予の間だけ待つ
            _join_until(readers, self._grace)
        finally:
            job.close()
        return CommandOutput(
            exit_code=proc.returncode,  # 符号なしのまま（CMD-EXIT）
            stdout=bytes(out.data),
            stderr=bytes(err.data),
            stdout_truncated=out.truncated,
            stderr_truncated=err.truncated,
        )


def _join_until(threads: list[threading.Thread], seconds: float) -> None:
    deadline = time.monotonic() + seconds
    for t in threads:
        t.join(max(0.0, deadline - time.monotonic()))


class _Job:
    """子孫まで一度に止めるためのジョブ。閉じても、中のプロセスは止めない。"""

    def __init__(self) -> None:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateJobObjectW.restype = wintypes.HANDLE
        k.CreateJobObjectW.argtypes = (wintypes.LPVOID, wintypes.LPCWSTR)
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
        k.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
        k.CloseHandle.argtypes = (wintypes.HANDLE,)
        self._k = k
        self._handle = k.CreateJobObjectW(None, None)
        if not self._handle:
            raise ctypes.WinError(ctypes.get_last_error())

    def adopt(self, pid: int) -> None:
        """中断している pid をジョブに入れ、動かし始める。"""
        k = self._k
        process = k.OpenProcess(_PROCESS_ACCESS, False, pid)
        if not process:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            if not k.AssignProcessToJobObject(self._handle, process):
                raise ctypes.WinError(ctypes.get_last_error())
            ntdll = ctypes.WinDLL("ntdll")
            ntdll.NtResumeProcess.argtypes = (wintypes.HANDLE,)
            if ntdll.NtResumeProcess(process) != 0:  # 動かせなければ起動の失敗
                raise OSError("could not resume the process")
        finally:
            k.CloseHandle(process)

    def terminate(self) -> None:
        self._k.TerminateJobObject(self._handle, 1)

    def close(self) -> None:
        self._k.CloseHandle(self._handle)
