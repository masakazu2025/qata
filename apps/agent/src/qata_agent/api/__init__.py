"""HTTP のパス。操作ごとに一つのファイルを置く。

このフォルダのファイルは、どれも router（APIRouter）を一つ持つ。
routers() がフォルダのファイルを並べて読み、それを登録の表にする。
パスを一つ足すのは、ファイルを一つ足すだけ（docs/adr/0012）。
"""

from __future__ import annotations

import importlib
import pkgutil

from fastapi import APIRouter


def routers() -> list[APIRouter]:
    """このフォルダのファイルの router を、ファイルの名前の順に並べる。"""
    found: list[APIRouter] = []
    names = sorted(info.name for info in pkgutil.iter_modules(__path__))
    for name in names:
        module = importlib.import_module(f"{__name__}.{name}")
        router = getattr(module, "router", None)
        if not isinstance(router, APIRouter):
            raise TypeError(f"{module.__name__} に router（APIRouter）がない")
        found.append(router)
    return found
