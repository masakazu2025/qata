"""os-boundary.md の Windows API の行を、モックの戻り値で確かめる。"""

import ctypes
import sys
from typing import Any

import pytest

from qata_agent.core.screen import ScreenState

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows だけ")

if sys.platform == "win32":
    from qata_agent.windows import session
    from qata_agent.windows.screen_state import SessionInfo, classify
    from qata_agent.windows.session import read_session_info

UNLOCK = 1


def _returns(value: object) -> Any:
    def fake(*_args: object) -> object:
        return value

    return fake


def _fake_query(level: int, calls: list[str]) -> Any:
    """Level を指定した WTSINFOEX を返す _query の代わり。"""
    info = session._WtsInfoExW()  # pyright: ignore[reportPrivateUsage]  ctypes の構造体を組み立てて渡す
    info.Level = level
    keep = [info]

    def query(_h: Any, _s: Any, _c: Any, buffer: Any, _size: Any) -> int:
        buffer._obj.value = ctypes.addressof(keep[0])
        return 1

    def free(_p: Any) -> None:
        calls.append("free")

    return query, free


def test_WTSQuerySessionInformationWがFALSEなら値は読めなかったとして警告を出す(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """os-boundary: WTSQuerySessionInformationW 失敗する"""
    monkeypatch.setattr(session, "_query", _returns(0))
    with caplog.at_level("WARNING"):
        info = read_session_info()
    assert (info.user_name, info.connect_state, info.session_flags) == (
        None,
        None,
        None,
    )
    assert "WTSQuerySessionInformationW が失敗した" in caplog.text


def test_Levelが1でなければ値は読めなかったとして警告を出しメモリを一度だけ放す(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """os-boundary: WTSQuerySessionInformationW Level が 1 でない"""
    calls: list[str] = []
    query, free = _fake_query(2, calls)
    monkeypatch.setattr(session, "_query", query)
    monkeypatch.setattr(session, "_free", free)
    with caplog.at_level("WARNING"):
        info = read_session_info()
    assert info.user_name is None
    assert info.session_flags is None
    assert calls == ["free"]
    assert "Level が 1 でない" in caplog.text


def test_OpenInputDesktopが開けなければ入力のデスクトップの名前はNoneになる(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """os-boundary: OpenInputDesktop 開けない"""
    monkeypatch.setattr(session, "_open_input_desktop", _returns(None))
    assert read_session_info().input_desktop is None


def test_GetUserObjectInformationWがFALSEならデスクトップの名前はNoneで警告を出す(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """os-boundary: GetUserObjectInformationW 名前を読めない"""
    monkeypatch.setattr(session, "_get_object_info", _returns(0))
    with caplog.at_level("WARNING"):
        info = read_session_info()
    assert info.own_desktop is None
    assert info.input_desktop is None
    assert "GetUserObjectInformationW が失敗した" in caplog.text


@pytest.mark.parametrize(
    ("input_desktop", "expected"),
    [
        pytest.param("Default", ScreenState.AVAILABLE, id="名前が同じ"),
        pytest.param("Winlogon", ScreenState.LOCKED, id="名前が別"),
    ],
)
def test_SessionFlagsが不明な値でもデスクトップの名前で見分ける(
    input_desktop: str, expected: ScreenState
) -> None:
    """os-boundary: SessionFlags が不明（WTS_SESSIONSTATE_UNKNOWN）"""
    info = SessionInfo("u", 0, -1, input_desktop, "Default")
    assert classify(info) is expected


def test_SessionFlagsが逆の値でロックしていないのにロック中と読むとロック中になる() -> (
    None
):
    """os-boundary: Windows 7 系の逆の値。デスクトップの名前でも防げない向き"""
    info = SessionInfo("u", 0, 0, "Default", "Default")
    assert classify(info) is ScreenState.LOCKED
    assert UNLOCK != 0
