import json

from mcp.types import ImageContent, TextContent

from qata_server.errors import AgentProblemError
from qata_server.mcp import answers
from tests.conftest import PNG


def test_CONV_RULE_01_画像は_ImageContent_一つにする() -> None:
    """CONV-RULE-01"""
    result = answers.success(PNG)
    assert result.content == [
        ImageContent(type="image", data=PNG["data"], mime_type="image/png")
    ]
    assert not result.is_error


def test_CONV_RULE_02_画像でない値は_JSON_の文字にする() -> None:
    """CONV-RULE-02"""
    value = {"ok": True, "名前": "あ", "nested": PNG}
    [block] = answers.success(value).content
    assert isinstance(block, TextContent)
    assert json.loads(block.text) == value
    assert "あ" in block.text  # \u エスケープにしない


def test_CONV_RULE_02_文字や_null_も_JSON_の文字にする() -> None:
    """CONV-RULE-02"""
    texts = [answers.success(v).content[0] for v in ("abc", None, 3, False)]
    assert [t.text for t in texts if isinstance(t, TextContent)] == [
        '"abc"',
        "null",
        "3",
        "false",
    ]


def test_CONV_RULE_03_配列は要素ごとに画像か文字にして並べる() -> None:
    """CONV-RULE-03"""
    content = answers.success([PNG, {"a": 1}, PNG]).content
    assert [type(c) for c in content] == [ImageContent, TextContent, ImageContent]


def test_CONV_RULE_04_空の配列は_content_が空() -> None:
    """CONV-RULE-04"""
    assert answers.success([]).content == []


def test_失敗は_isError_で一行目が_code_二行目から説明() -> None:
    """CALL-SEQ-02"""
    result = answers.failure(
        AgentProblemError("ロック中\n二行目", "screen_unavailable")
    )
    assert result.is_error
    [block] = result.content
    assert isinstance(block, TextContent)
    assert block.text.split("\n", 1) == ["screen_unavailable", "ロック中\n二行目"]
