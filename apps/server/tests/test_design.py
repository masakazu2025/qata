"""設計の図や表（docs/design/）の番号と、テストがそろっているか（docs/adr/0006）。"""

from __future__ import annotations

import re
from pathlib import Path

SERVER = Path(__file__).resolve().parents[1]
DESIGN = SERVER / "docs" / "design"
TESTS = SERVER / "tests"

ID = re.compile(
    r"\b(?:EP|SHOT|KEY|TAP|AGT|BOOT|LOG|PROC|RUN|STORE|PLAY|WAIT|CALL|VAL|REST|GUARD|WEB|PTBL)-[A-Z]+-\d{2}\b"
)


def design_ids() -> set[str]:
    return {
        found
        for path in DESIGN.glob("*.md")
        for found in ID.findall(path.read_text(encoding="utf-8"))
    }


def ids_in_tests() -> set[str]:
    me = Path(__file__).resolve()
    return {
        found
        for path in TESTS.rglob("*.py")
        if path.resolve() != me
        for found in ID.findall(path.read_text(encoding="utf-8"))
    }


def test_design_has_ids():
    assert len(design_ids()) > 0


def test_every_design_id_is_tested():
    missing = design_ids() - ids_in_tests()
    assert not missing, f"テストから指されていない番号：{sorted(missing)}"


def test_tests_point_only_to_existing_ids():
    unknown = ids_in_tests() - design_ids()
    assert not unknown, f"図や表にない番号：{sorted(unknown)}"
