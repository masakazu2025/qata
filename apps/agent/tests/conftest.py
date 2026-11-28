from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from PIL import Image

# 契約は写さず、リポジトリのルートの contracts/ を直接読む（docs/adr/0004）
# tests/ -> apps/agent/ -> apps/ -> ルート
CONTRACTS = Path(__file__).resolve().parents[3] / "contracts"


def png_bytes(width: int = 4, height: int = 3) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), "red").save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture(scope="session")
def problem_validator() -> Draft202012Validator:
    schema: dict[str, Any] = json.loads(
        (CONTRACTS / "schemas" / "problem.schema.json").read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(
        schema, format_checker=Draft202012Validator.FORMAT_CHECKER
    )
