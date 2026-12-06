"""契約（openapi.yaml）の code・状態コードと、コードの表が合っているか。"""

import re
from pathlib import Path

import yaml

from qata_agent.core.problem import Code, QataError, to_problem

OPENAPI = Path(__file__).parents[3] / "contracts" / "qata-agent" / "openapi.yaml"


def contract_codes() -> dict[str, int]:
    description = yaml.safe_load(OPENAPI.read_text(encoding="utf-8"))["info"][
        "description"
    ]
    rows = re.findall(r"^\s*\|\s*([a-z_]+)\s*\|\s*(\d{3})\s*\|", description, re.M)
    return {code: int(status) for code, status in rows}


def test_契約の_code_と状態コードがコードの表と同じ() -> None:
    expected = contract_codes()
    assert expected  # 契約から読めている
    actual = {code.value: to_problem(_error(code)).status for code in Code}
    assert actual == expected


def _error(code: Code) -> QataError:
    error = QataError("x")
    error.code = code
    return error
