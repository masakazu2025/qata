import pytest

from qata_agent.core.screen import ScreenState
from qata_agent.windows.screen_state import (
    WTS_ACTIVE,
    WTS_SESSIONSTATE_LOCK,
    SessionInfo,
    classify,
)

A = ScreenState.AVAILABLE
LOCKED = ScreenState.LOCKED
UNLOCK = 1  # ロックでない SessionFlags


def active(input_desktop: str | None, own_desktop: str | None) -> SessionInfo:
    return SessionInfo("u", WTS_ACTIVE, UNLOCK, input_desktop, own_desktop)


@pytest.mark.parametrize(
    ("info", "expected"),
    [
        pytest.param(
            SessionInfo(user_name="", connect_state=WTS_ACTIVE, session_flags=UNLOCK),
            ScreenState.LOGGED_OFF,
            id="STATE-COMB-01",
        ),
        pytest.param(
            SessionInfo(
                user_name="u", connect_state=4, session_flags=WTS_SESSIONSTATE_LOCK
            ),
            ScreenState.DISCONNECTED,
            id="STATE-COMB-02",
        ),
        pytest.param(
            SessionInfo(
                user_name="u",
                connect_state=WTS_ACTIVE,
                session_flags=WTS_SESSIONSTATE_LOCK,
            ),
            LOCKED,
            id="STATE-COMB-03",
        ),
        pytest.param(
            active("Winlogon", "Default"),
            LOCKED,
            id="STATE-COMB-04",
        ),
        pytest.param(
            active("Default", "Default"),
            A,
            id="STATE-COMB-05",
        ),
        pytest.param(
            active(None, "Default"),
            A,
            id="STATE-COMB-06",
        ),
        pytest.param(
            active("Default", None),
            A,
            id="STATE-COMB-07",
        ),
        pytest.param(SessionInfo(), A, id="STATE-COMB-08"),
    ],
)
def test_画面の状態を読んだ値の組み合わせから決める(
    info: SessionInfo, expected: ScreenState
) -> None:
    assert classify(info) is expected
