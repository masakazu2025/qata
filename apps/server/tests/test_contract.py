"""契約（ルートの contracts/）とそろっているか。

図や表は docs/design/take-screenshot.md と docs/design/agent-client.md。
"""

from __future__ import annotations

import json
import re
from typing import Any

import pytest
import yaml
from jsonschema.protocols import Validator

from qata_server.errors import Code
from qata_server.mcp.tools.operations import press_key_tool, tap_screen_tool
from qata_server.mcp.tools.screenshot import TAKE_SCREENSHOT, TAKE_SCREENSHOT_TOOL

from .conftest import CONTRACTS, problem


def mcp_contract() -> str:
    return (CONTRACTS / "qata-server" / "mcp.md").read_text(encoding="utf-8")


def agent_contract() -> dict[str, Any]:
    text = (CONTRACTS / "qata-agent" / "openapi.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(text)


def json_blocks(text: str) -> list[Any]:
    return [json.loads(block) for block in re.findall(r"```json\n(.*?)```", text, re.S)]


def test_tool_name_and_input_schema_match_contract():
    """SHOT-LIST-01、SHOT-LIST-02：道具の名前と inputSchema が、契約のとおり。"""
    text = mcp_contract()
    heading = f"### `{TAKE_SCREENSHOT}`"
    assert heading in text
    # 契約に道具や例が足されても落ちないよう、take_screenshot の節の中の
    # inputSchema（type が object のもの）だけを見る
    section = re.split(r"\n#{2,3} ", text.split(heading, 1)[1], maxsplit=1)[0]
    schemas = [b for b in json_blocks(section) if b.get("type") == "object"]
    assert schemas == [TAKE_SCREENSHOT_TOOL.input_schema]


def test_contract_error_codes_exist():
    """SHOT-CAUSE-01、SHOT-CAUSE-03、SHOT-CAUSE-04：契約の code は、すべて返せる。"""
    text = mcp_contract()
    table = text.split("## エラーの code", 1)[1]
    # 見出しの行（| `code` | どんなとき |）は除く
    codes = set(re.findall(r"^\| `([a-z_]+)` \|", table, re.M)) - {"code"}
    # 契約に code が足されても落ちないよう、
    # 契約の code がすべて Code にあることだけを見る
    assert codes
    assert codes <= {str(code) for code in Code}


def test_codes_follow_problem_code_pattern():
    """SHOT-FORM-02：一行目の code は、Problem の code と同じ書き方。"""
    schema = json.loads(
        (CONTRACTS / "schemas" / "problem.schema.json").read_text(encoding="utf-8")
    )
    pattern = re.compile(schema["properties"]["code"]["pattern"])
    for code in Code:
        assert pattern.fullmatch(code), code


def test_agent_screenshot_operation():
    """AGT-SEQ-01、AGT-SEQ-02：qata-agent の口は、200 が PNG、ほかが Problem。"""
    op = agent_contract()["paths"]["/screenshot"]["get"]
    # qata-agent に型が足されても落ちないよう、使う型があることだけを見る
    assert "image/png" in op["responses"]["200"]["content"]
    assert "application/problem+json" in op["responses"]["default"]["content"]


def test_press_key_input_schema_matches_contract():
    """KEY-LIST-02：press_key の inputSchema は契約の形で、enum が key-name の一覧。"""
    text = mcp_contract()
    heading = "### `press_key`"
    assert heading in text
    section = re.split(r"\n#{2,3} ", text.split(heading, 1)[1], maxsplit=1)[0]
    [schema] = [b for b in json_blocks(section) if b.get("type") == "object"]
    # 契約は enum を写さず、key-name.schema.json を指す（置き場所の印が入っている）
    key_names_file = CONTRACTS / "schemas" / "key-name.schema.json"
    names = json.loads(key_names_file.read_text(encoding="utf-8"))["enum"]
    schema["properties"]["key"]["enum"] = names
    assert schema == press_key_tool().input_schema


def test_agent_key_press_operation():
    """AGT-SEQ-04、AGT-PRESS-01、AGT-PRESS-06

    qata-agent の口は POST /key-press で、key を送り、200 が key、503 が Problem。
    """
    op = agent_contract()["paths"]["/key-press"]["post"]
    body = op["requestBody"]["content"]["application/json"]["schema"]
    assert body["required"] == ["key"]
    assert body["additionalProperties"] is False
    ok = op["responses"]["200"]["content"]["application/json"]["schema"]
    assert ok["required"] == ["key"]
    assert ok["additionalProperties"] is False
    assert "application/problem+json" in op["responses"]["503"]["content"]


def test_tap_screen_input_schema_matches_contract():
    """TAP-LIST-02

    tap_screen の inputSchema は、契約の screen-position.schema.json と同じ形。
    mcp.md は形を写さず、そのファイルを指す。
    """
    text = mcp_contract()
    heading = "### `tap_screen`"
    assert heading in text
    section = re.split(r"\n#{2,3} ", text.split(heading, 1)[1], maxsplit=1)[0]
    assert "screen-position.schema.json" in section
    schema = json.loads(
        (CONTRACTS / "schemas" / "screen-position.schema.json").read_text(
            encoding="utf-8"
        )
    )
    for note in ("$schema", "$id", "title", "description"):
        schema.pop(note)
    assert schema == tap_screen_tool().input_schema


def test_agent_tap_operation():
    """AGT-SEQ-05、AGT-TAP-01、AGT-TAP-06、AGT-TAP-09

    qata-agent の口は POST /tap で、画面の位置を送り、200 が位置、400・503 が Problem。
    """
    op = agent_contract()["paths"]["/tap"]["post"]
    position = "../schemas/screen-position.schema.json"
    body = op["requestBody"]["content"]["application/json"]["schema"]
    assert body == {"$ref": position}
    ok = op["responses"]["200"]["content"]["application/json"]["schema"]
    assert ok == {"$ref": position}
    for status in ("400", "503"):
        assert "application/problem+json" in op["responses"][status]["content"]


@pytest.mark.parametrize(
    "body",
    [
        problem("screenshot_failed", 503, "画面がロックされている"),
        problem("input_failed", 503, "画面がロックされている"),
        problem("position_out_of_screen", 400, "受け付ける範囲は 0 ≤ x < 1920"),
        problem("not_found", 404),
    ],
)
def test_fake_agent_problems_follow_contract(
    body: dict[str, Any], problem_validator: Validator
):
    """AGT-COMB-08、AGT-COMB-12：偽の qata-agent のエラーが、契約の形になっている。"""
    problem_validator.validate(body)
