"""アプリの口が契約（ルートの contracts/qata-agent/openapi.yaml）とそろっているか。"""

from __future__ import annotations

from typing import Any

import yaml

from qata_agent.app import create_app

from .conftest import CONTRACTS

METHODS = {"get", "put", "post", "delete", "patch", "head", "options", "trace"}
# FastAPI が足す、画面から試すための口。契約の外
FRAMEWORK_PATHS = {"/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"}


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


def test_same_operations():
    assert operations(app_openapi()).keys() == operations(contract()).keys()


def test_same_operation_ids_and_response_types():
    actual = operations(app_openapi())
    for key, expected in operations(contract()).items():
        op = actual[key]
        assert op["operationId"] == expected["operationId"]
        assert op["responses"].keys() == expected["responses"].keys()
        for status, response in expected["responses"].items():
            assert (
                op["responses"][status]["content"].keys() == response["content"].keys()
            ), (key, status)


def test_routes_outside_contract_are_framework_only():
    app = create_app()
    paths = {getattr(route, "path", "") for route in app.routes}
    assert paths - set(contract()["paths"]) <= FRAMEWORK_PATHS
