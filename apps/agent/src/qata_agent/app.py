"""FastAPI を組み立てる。登録の表・ディスパッチャー・エンドポイントをつなぐ。"""

from __future__ import annotations

from collections.abc import Mapping

from fastapi import FastAPI

from .core.feature import Feature
from .runtime.dispatcher import Dispatcher
from .runtime.registry import load_features
from .server.call import build_router


def create_app(features: Mapping[str, Feature] | None = None) -> FastAPI:
    table = load_features() if features is None else features
    app = FastAPI(title="qata-agent", docs_url=None, redoc_url=None, openapi_url=None)
    app.include_router(build_router(Dispatcher(table)))
    return app
