"""アプリの口が契約（ルートの contracts/qata-agent/openapi.yaml）に合っているか。

契約に口や応答が足されても落ちないよう、アプリにあるものが契約にあるかを確かめる。
作ると決めた口は、名前を挙げて確かめる（docs/adr/0006-contract-test-direction.md）。
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

import yaml

from qata_agent.api.tap import POSITION_SCHEMA
from qata_agent.app import create_app

from .conftest import CONTRACTS

METHODS = {"get", "put", "post", "delete", "patch", "head", "options", "trace"}
# FastAPI が足す、画面から試すための口。契約の外（SHOT-ROUTE-03）
FRAMEWORK_PATHS = {"/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"}
# 設計で作ると決めたエンドポイント（SHOT-ROUTE-01・KEY-ROUTE-01・TAP-ROUTE-01）
IMPLEMENTED = {
    ("/screenshot", "get"): "getScreenshot",
    ("/key-press", "post"): "pressKey",
    ("/tap", "post"): "tap",
}


def operations(spec: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    return {
        (path, method): op
        for path, item in spec["paths"].items()
        for method, op in item.items()
        if method in METHODS
    }


def contract() -> dict[str, Any]:
    text = (CONTRACTS / "qata-agent" / "openapi.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(text)


def app_openapi() -> dict[str, Any]:
    return create_app().openapi()


def test_implemented_operations_are_in_contract_and_app():
    """SHOT-ROUTE-01・KEY-ROUTE-01・TAP-ROUTE-01：作ると決めたものが、同じ id。"""
    expected = operations(contract())
    actual = operations(app_openapi())
    for key, operation_id in IMPLEMENTED.items():
        assert expected[key]["operationId"] == operation_id, key
        assert actual[key]["operationId"] == operation_id, key


def test_app_operations_are_in_contract():
    """SHOT-ROUTE-01：アプリの口は、どれも契約にある（契約からはみ出さない）。"""
    assert operations(app_openapi()).keys() <= operations(contract()).keys()


def test_app_responses_are_in_contract():
    """SHOT-ROUTE-01：アプリの口の応答と応答の形は、どれも契約にある。"""
    expected = operations(contract())
    for key, op in operations(app_openapi()).items():
        assert op["operationId"] == expected[key]["operationId"], key
        responses = expected[key]["responses"]
        assert op["responses"].keys() <= responses.keys(), key
        for status, response in op["responses"].items():
            assert response["content"].keys() <= responses[status]["content"].keys(), (
                key,
                status,
            )


def route_paths(routes: Iterable[object]) -> set[str]:
    """道のパス。include_router で足した道は、足した router の中までたどる。"""
    paths: set[str] = set()
    for route in routes:
        path = getattr(route, "path", None)
        if isinstance(path, str):
            paths.add(path)
            continue
        router = getattr(route, "original_router", None)
        assert router is not None, f"パスの分からない道: {route!r}"
        paths |= route_paths(getattr(router, "routes", []))
    return paths


def test_routes_outside_contract_are_framework_only():
    """SHOT-ROUTE-03：契約にないパスは、FastAPI が足す口だけ。"""
    app = create_app()
    paths = route_paths(app.routes)
    assert paths - set(contract()["paths"]) <= FRAMEWORK_PATHS


def test_position_schema_is_same_as_contract():
    """TAP-BODY-11：POST /tap の本文と応答の形が、契約の screen-position に含まれる。

    契約に項目が足されても落ちないよう、実装の項目が契約にあるかだけを見る。
    """
    text = (CONTRACTS / "schemas" / "screen-position.schema.json").read_text(
        encoding="utf-8"
    )
    schema = json.loads(text)
    assert POSITION_SCHEMA["type"] == schema["type"]
    for name, spec in POSITION_SCHEMA["properties"].items():
        assert schema["properties"][name] == spec, name
    assert set(schema["required"]) <= set(POSITION_SCHEMA["required"])
