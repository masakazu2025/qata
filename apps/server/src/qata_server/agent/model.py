"""qata-agent の応答を読み分ける（I/O なし）。

契約は contracts/qata-agent/openapi.yaml。
読み分けは docs/design/call-agent.md の RESP-RULE。
"""

from __future__ import annotations

import json
import re
from typing import Any, cast

from qata_server.errors import AgentBadResponseError, AgentProblemError

_CODE = re.compile(r"^[a-z][a-z0-9_]*$")
_IMAGE_KEYS = {"type", "mime_type", "data"}
_PROBLEM_MIN_STATUS = 400
_OK_STATUS = 200


def _bad(reason: str) -> AgentBadResponseError:
    return AgentBadResponseError(f"qata-agent の応答が契約の形に合わない（{reason}）")


def is_image(value: object) -> bool:
    """結果の中で画像と分かる形か（type が image の object）。"""
    if not isinstance(value, dict):
        return False
    return cast("dict[str, Any]", value).get("type") == "image"


def _check_image(value: dict[str, Any]) -> None:
    ok = (
        set(value) == _IMAGE_KEYS
        and value["mime_type"] == "image/png"
        and isinstance(value["data"], str)
    )
    if not ok:
        raise _bad("画像の形が違う")


def _load_object(body: bytes, what: str) -> dict[str, Any]:
    try:
        data: object = json.loads(body)
    except ValueError:
        raise _bad(f"{what}が JSON として読めない") from None
    if not isinstance(data, dict):
        raise _bad(f"{what}が object でない")
    return cast("dict[str, Any]", data)


def _problem(status: int, body: bytes) -> AgentProblemError:
    data = _load_object(body, f"状態コード {status} の本文")
    code = data.get("code")
    detail = data.get("detail", "")
    if not (isinstance(code, str) and _CODE.match(code) and isinstance(detail, str)):
        raise _bad(f"状態コード {status} の本文に code がない")
    return AgentProblemError(detail, code)


def read_result(status: int, body: bytes) -> object:
    """成功なら result の値を返す。

    Problem Details は AgentProblemError、
    それ以外の誤りは AgentBadResponseError を投げる。
    """
    if status >= _PROBLEM_MIN_STATUS:
        raise _problem(status, body)
    if status != _OK_STATUS:
        raise _bad(f"状態コード {status}")
    data = _load_object(body, "成功の本文")
    if set(data) != {"result"}:
        raise _bad("成功の本文が result だけの object でない")
    result: object = data["result"]
    items: list[object] = (
        cast("list[object]", result) if isinstance(result, list) else [result]
    )
    for item in items:
        if is_image(item):
            _check_image(cast("dict[str, Any]", item))
    return data["result"]
