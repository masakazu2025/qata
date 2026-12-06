"""撮る処理を差し替えて、Windows の画面がなくても確かめるもの。"""

import io
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from qata_agent.windows import screen
from qata_agent.windows.screen import WindowsScreen


def test_ImageGrabがOSErrorを返したら握りつぶさずそのまま投げる(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """os-boundary: ImageGrab デスクトップのないセッションなど"""

    def fail(**_kw: Any) -> Image.Image:
        raise OSError("screen grab failed")

    monkeypatch.setattr(screen.ImageGrab, "grab", fail)
    with pytest.raises(OSError, match="screen grab failed"):
        WindowsScreen().capture_png()


def _grab_small(**_kw: Any) -> Image.Image:
    return Image.new("RGB", (4, 3))


def test_撮った画像はファイルに書かずメモリの中のPNGで返す(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """受け入れ条件 9。ファイルに書くコードに変えると落ちる"""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TMP", str(tmp_path))
    monkeypatch.setenv("TEMP", str(tmp_path))
    monkeypatch.setattr(screen.ImageGrab, "grab", _grab_small)
    targets: list[object] = []
    original = Image.Image.save

    def spy(self: Image.Image, fp: Any, *args: Any, **kwargs: Any) -> None:
        targets.append(fp)
        original(self, fp, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "save", spy)

    png = WindowsScreen().capture_png()

    assert Image.open(io.BytesIO(png)).size == (4, 3)
    assert [type(t) for t in targets] == [io.BytesIO]
    assert list(tmp_path.iterdir()) == []
