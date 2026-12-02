"""REST の作る・直す・名前を直すを、本文の形で断るとき。

図や表は docs/design/rest-write.md（REST-JSON・REST-RESP-05・REST-WSEQ-02）。
"""

from __future__ import annotations

from typing import Any

import pytest

from qata_server.errors import QataError

from .helpers import SHOT, build, op
from .write_helpers import BASE_PATH, doc, path, refused, tool

OPS = b'"operations":[{"operation":"take_screenshot","arguments":{}}]'
NOT_JSON = "本文を JSON として読めない"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("method", "content", "detail"),
    [
        pytest.param("POST", b"", NOT_JSON, id="REST-JSON-01-empty"),
        pytest.param("POST", b"{", NOT_JSON, id="REST-JSON-01"),
        pytest.param("PUT", b'{"name": "\xff"}', NOT_JSON, id="REST-JSON-01-utf8"),
        pytest.param("PATCH", b"[" * 100_000, NOT_JSON, id="REST-JSON-01-deep"),
        pytest.param(
            "POST",
            b'{"name":"N","description":"\\ud800",' + OPS + b"}",
            NOT_JSON,
            id="REST-JSON-02",
        ),
        pytest.param(
            "PUT",
            b'{"name":"W","\\udfff":1,' + OPS + b"}",
            NOT_JSON,
            id="REST-JSON-02-key",
        ),
        pytest.param(
            "PATCH", b'{"name":"a\\ud800"}', NOT_JSON, id="REST-JSON-02-rename"
        ),
        pytest.param(
            "POST", b"[]", "本文は、JSON のオブジェクトにする", id="REST-JSON-03"
        ),
        pytest.param(
            "PUT", b"null", "本文は、JSON のオブジェクトにする", id="REST-JSON-03-put"
        ),
        pytest.param(
            "PATCH",
            b'"N"',
            "本文は、JSON のオブジェクトにする",
            id="REST-JSON-03-patch",
        ),
        pytest.param(
            "PATCH",
            b'{"name":"N","SECRET9":1}',
            "本文の欄は、name だけにする",
            id="REST-JSON-05",
        ),
        pytest.param(
            "PATCH",
            b'{"new_name":"N"}',
            "本文の欄は、name だけにする",
            id="REST-JSON-05-new-name",
        ),
        pytest.param("PATCH", b"{}", "本文には欄 name が要る", id="REST-JSON-06"),
        pytest.param(
            "PATCH", b'{"name":1}', "name は、文字で渡す", id="REST-JSON-07-type"
        ),
        pytest.param(
            "PATCH",
            b'{"name":"a/b"}',
            "name は、1〜64 文字で、前後に空白を置かず、制御文字と / を入れない",
            id="REST-JSON-07",
        ),
    ],
)
async def test_body_shape(method: str, content: bytes, detail: str):
    """REST-WSEQ-02、REST-WCAUSE-02：本文の形の誤りは 400（番号は id）。"""
    url = BASE_PATH if method == "POST" else path("W")
    assert await refused(method, url, content=content) == (
        400,
        "invalid_arguments",
        detail,
    )


@pytest.mark.anyio
@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"operations": [SHOT]}, id="no-name"),
        pytest.param(doc("N", op("jump")), id="unknown-operation"),
        pytest.param(doc("N", op("wait", milliseconds=0)), id="range"),
        pytest.param(
            doc("N", op("wait", milliseconds={"parameter": "ms"})), id="reference"
        ),
        pytest.param(doc("N", extra=1), id="unknown-field"),
    ],
)
async def test_procedure_shape_is_the_same_as_the_tool(body: dict[str, Any]):
    """REST-JSON-04、REST-RESP-05：detail は、保存のツールと同じ。"""
    for method, url, name in (
        ("POST", BASE_PATH, "create_procedure"),
        ("PUT", path("N"), "update_procedure"),
    ):
        with pytest.raises(QataError) as info:
            await tool(build(), name, body)
        expected = (400, info.value.code, info.value.message)
        assert await refused(method, url, body) == expected
