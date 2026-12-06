"""契約（contracts/）と、コードの表・応答の形が合っているか。"""

import json
import re
from pathlib import Path
from typing import Any

import yaml
from jsonschema.validators import Draft202012Validator

from qata_server.agent.model import read_result
from qata_server.errors import Code
from qata_server.mcp import answers
from qata_server.mcp.tools.call_agent import DESCRIPTION, NAME
from qata_server.settings import DEFAULT_AGENT_URL, DEFAULT_PORT
from tests.conftest import PNG

CONTRACTS = Path(__file__).parents[3] / "contracts"
MCP_MD = (CONTRACTS / "qata-server" / "mcp.md").read_text(encoding="utf-8")
OPENAPI = yaml.safe_load(
    (CONTRACTS / "qata-agent" / "openapi.yaml").read_text(encoding="utf-8")
)


def test_ツールの名前と_qata_server_自身の_code_が契約と同じ() -> None:
    assert f"`{NAME}`" in MCP_MD
    for code in Code:
        assert f"`{code.value}`" in MCP_MD


def test_既定のポートと呼ぶ先が契約と同じ() -> None:
    assert f"http://127.0.0.1:{DEFAULT_PORT}/mcp" in MCP_MD
    assert f"`{DEFAULT_AGENT_URL}`" in MCP_MD
    assert OPENAPI["servers"][0]["url"] == DEFAULT_AGENT_URL


def test_description_に契約が挙げる機能が書いてある() -> None:
    functions = re.findall(r"^\s*\* (\w+)：", OPENAPI["info"]["description"], re.M)
    assert functions
    for name in functions:
        assert name in DESCRIPTION


def test_契約の_Image_の例が_ImageContent_になる() -> None:
    components: Any = OPENAPI["components"]
    validator = Draft202012Validator(
        {"$ref": "#/components/schemas/CallResult", "components": components}
    )
    body = {"result": [PNG, {"x": 1}]}
    validator.validate(body)  # pyright: ignore[reportUnknownMemberType]  契約の成功の形
    result = read_result(200, json.dumps(body).encode())
    assert [c.type for c in answers.success(result).content] == ["image", "text"]
