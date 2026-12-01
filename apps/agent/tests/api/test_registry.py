"""api/ のファイルを並べて読む登録の表（docs/adr/0012）。"""

from __future__ import annotations

import types
from collections.abc import Iterator

import pytest
from fastapi.routing import APIRoute

from qata_agent import api


def test_routers_are_read_from_files_in_name_order():
    """api/ のファイルの router を、ファイルの名前の順に集める。"""
    paths = [
        [route.path for route in router.routes if isinstance(route, APIRoute)]
        for router in api.routers()
    ]
    assert paths == [["/key-press"], ["/screenshot"], ["/tap"]]


def test_file_without_router_stops(monkeypatch: pytest.MonkeyPatch):
    """router を置き忘れたファイルがあれば、起動のときに止まる。"""

    def iter_modules(path: object) -> Iterator[types.SimpleNamespace]:
        yield types.SimpleNamespace(name="forgotten")

    def import_module(name: str) -> types.ModuleType:
        return types.ModuleType(name)

    monkeypatch.setattr(api.pkgutil, "iter_modules", iter_modules)
    monkeypatch.setattr(api.importlib, "import_module", import_module)
    with pytest.raises(TypeError, match=r"qata_agent\.api\.forgotten に router"):
        api.routers()
