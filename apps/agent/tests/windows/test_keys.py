"""キーの名前から送る値。仕様書は docs/spec/agent/functions/press-key.md。"""

from __future__ import annotations

import json
from typing import Any

import pytest

from qata_agent.app import create_app
from qata_agent.windows.keys import SCAN_CODES, ScanCode

from ..conftest import CONTRACTS


def contract_names() -> list[str]:
    path = CONTRACTS / "schemas" / "key-name.schema.json"
    schema: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    names: list[str] = schema["enum"]
    return names


def test_names_are_the_contract_enum():
    """変換表の名前の組が、契約の key-name.schema.json の enum と同じ。"""
    names = contract_names()
    assert len(names) == len(set(names)) == 91
    assert set(SCAN_CODES) == set(names)


def test_app_request_schema_lists_the_contract_enum():
    """アプリが出す本文の形も、key の enum が契約と同じ。"""
    body = create_app().openapi()["paths"]["/key-press"]["post"]["requestBody"]
    schema = body["content"]["application/json"]["schema"]
    assert body["required"] is True
    assert schema["required"] == ["key"]
    assert schema["additionalProperties"] is False
    assert set(schema["properties"]["key"]["enum"]) == set(contract_names())


def test_every_name_has_its_own_key():
    """名前が違えば、送る値（位置と拡張の印）も違う。"""
    assert len(set(SCAN_CODES.values())) == len(SCAN_CODES)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        pytest.param("KeyA", ScanCode(0x1E), id="KeyA"),
        pytest.param("KeyQ", ScanCode(0x10), id="KeyQ"),
        pytest.param("KeyZ", ScanCode(0x2C), id="KeyZ"),
        pytest.param("Digit1", ScanCode(0x02), id="Digit1"),
        pytest.param("Digit0", ScanCode(0x0B), id="Digit0"),
        pytest.param("F1", ScanCode(0x3B), id="F1"),
        pytest.param("F5", ScanCode(0x3F), id="F5"),
        pytest.param("F11", ScanCode(0x57), id="F11"),
        pytest.param("F12", ScanCode(0x58), id="F12"),
        pytest.param("F13", ScanCode(0x64), id="F13"),
        pytest.param("F23", ScanCode(0x6E), id="F23"),
        pytest.param("F24", ScanCode(0x76), id="F24"),
        pytest.param("Numpad0", ScanCode(0x52), id="Numpad0"),
        pytest.param("Numpad1", ScanCode(0x4F), id="Numpad1"),
        pytest.param("NumpadDecimal", ScanCode(0x53), id="NumpadDecimal"),
        pytest.param("NumpadAdd", ScanCode(0x4E), id="NumpadAdd"),
        pytest.param("NumpadSubtract", ScanCode(0x4A), id="NumpadSubtract"),
        pytest.param("NumpadMultiply", ScanCode(0x37), id="NumpadMultiply"),
        pytest.param("NumpadEnter", ScanCode(0x1C, True), id="NumpadEnter"),
        pytest.param("NumpadDivide", ScanCode(0x35, True), id="NumpadDivide"),
        pytest.param("Enter", ScanCode(0x1C), id="Enter"),
        pytest.param("Tab", ScanCode(0x0F), id="Tab"),
        pytest.param("Space", ScanCode(0x39), id="Space"),
        pytest.param("Backspace", ScanCode(0x0E), id="Backspace"),
        pytest.param("Escape", ScanCode(0x01), id="Escape"),
        pytest.param("Insert", ScanCode(0x52, True), id="Insert"),
        pytest.param("Delete", ScanCode(0x53, True), id="Delete"),
        pytest.param("Home", ScanCode(0x47, True), id="Home"),
        pytest.param("End", ScanCode(0x4F, True), id="End"),
        pytest.param("PageUp", ScanCode(0x49, True), id="PageUp"),
        pytest.param("PageDown", ScanCode(0x51, True), id="PageDown"),
        pytest.param("ArrowUp", ScanCode(0x48, True), id="ArrowUp"),
        pytest.param("ArrowDown", ScanCode(0x50, True), id="ArrowDown"),
        pytest.param("ArrowLeft", ScanCode(0x4B, True), id="ArrowLeft"),
        pytest.param("ArrowRight", ScanCode(0x4D, True), id="ArrowRight"),
    ],
)
def test_scan_code(name: str, expected: ScanCode):
    """名前から、位置のスキャンコードと拡張の印を決める。"""
    assert SCAN_CODES[name] == expected


def test_only_e0_keys_are_extended():
    """拡張の印は、E0 の付くキーにだけ付ける。"""
    extended = {name for name, scan in SCAN_CODES.items() if scan.extended}
    assert extended == {
        "NumpadEnter",
        "NumpadDivide",
        "Insert",
        "Delete",
        "Home",
        "End",
        "PageUp",
        "PageDown",
        "ArrowUp",
        "ArrowDown",
        "ArrowLeft",
        "ArrowRight",
    }
