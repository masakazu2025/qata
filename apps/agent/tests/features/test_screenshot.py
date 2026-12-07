import pytest

from qata_agent.core.feature import Image
from qata_agent.core.problem import (
    FileAccessDeniedError,
    FileWriteFailedError,
    InvalidPathError,
    NoSuchDirectoryError,
    PathIsDirectoryError,
    ScreenshotFailedError,
)
from qata_agent.features.screenshot import (
    FEATURE,
    TakeScreenshotArguments,
    take_screenshot,
)

PNG = b"\x89PNG-bytes"
PATH = "C:\\evidence\\a.png"


class FakeScreen:
    """撮る呼び出しの数を数える。画面の状態を読む口は持たない（呼べば落ちる）。"""

    def __init__(self, capture: bytes | Exception = PNG) -> None:
        self.capture = capture
        self.captures = 0

    def capture_png(self) -> bytes:
        self.captures += 1
        if isinstance(self.capture, Exception):
            raise self.capture
        return self.capture


class FakeWriter:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[tuple[str, bytes]] = []

    def write(self, path: str, data: bytes) -> None:
        self.calls.append((path, data))
        if self.error:
            raise self.error


def _args(**kw: object) -> TakeScreenshotArguments:
    return TakeScreenshotArguments.model_validate(kw)


def test_SHOT_COMB_01_撮れたら画面の状態を読まずに画像をそのまま返す() -> None:
    """SHOT-COMB-01、SHOT-SEQ-01"""
    screen, writer = FakeScreen(), FakeWriter()
    assert take_screenshot(_args(), screen, writer) == Image("image/png", PNG)
    assert screen.captures == 1
    assert writer.calls == []  # save_path がなければ書く部品に触れない


def test_SHOT_COMB_04_save_pathがあれば返すのと同じバイト列を一度だけ書く() -> None:
    """SHOT-COMB-04、SHOT-SEQ-05。撮り直す・別に作ると落ちる"""
    screen, writer = FakeScreen(), FakeWriter()
    image = take_screenshot(_args(save_path=PATH), screen, writer)
    assert image == Image("image/png", PNG)
    assert writer.calls == [(PATH, PNG)]
    assert screen.captures == 1


@pytest.mark.parametrize("path", ["a.png", "\\a.png", "", "C:\\a\0.png"])
def test_SHOT_SEQ_04_絶対パスでないsave_pathは撮らずに断る(path: str) -> None:
    """SHOT-SEQ-04"""
    screen, writer = FakeScreen(), FakeWriter()
    with pytest.raises(InvalidPathError):
        take_screenshot(_args(save_path=path), screen, writer)
    assert (screen.captures, writer.calls) == (0, [])


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (FileNotFoundError(), NoSuchDirectoryError),
        (IsADirectoryError(), PathIsDirectoryError),
        (PermissionError(), FileAccessDeniedError),
        (OSError("x"), FileWriteFailedError),
    ],
)
def test_SHOT_SEQ_06_書けなかったら画像を返さずファイルのエラーで断る(
    error: Exception, expected: type[Exception]
) -> None:
    """SHOT-SEQ-06。書けない失敗を握りつぶして画像を返すと落ちる"""
    with pytest.raises(expected):
        take_screenshot(_args(save_path=PATH), FakeScreen(), FakeWriter(error))


def test_SHOT_COMB_03_撮る処理が例外なら書かず撮れなかったとして断る() -> None:
    """SHOT-COMB-03、SHOT-SEQ-03"""
    writer = FakeWriter()
    with pytest.raises(ScreenshotFailedError) as e:
        take_screenshot(_args(save_path=PATH), FakeScreen(capture=OSError("x")), writer)
    assert e.value.detail == "画面を撮れなかった（OSError）"
    assert writer.calls == []


def test_引数はsave_pathだけで文字列以外とほかの欄は断る() -> None:
    for bad in ({"no_such_argument": 1}, {"save_path": 1}, {"save_path": None}):
        with pytest.raises(ValueError, match=r"no_such_argument|save_path"):
            FEATURE.arguments.model_validate(bad)
    assert isinstance(FEATURE.arguments.model_validate({}), TakeScreenshotArguments)
