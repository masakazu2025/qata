"""Problem Details（application/problem+json）の応答。

形は contracts/schemas/problem.schema.json。

HTTP で返すところ（app.py・loopback.py・browser_guard.py・rest/）が使う。
"""

from __future__ import annotations

from collections.abc import Mapping

from starlette.responses import JSONResponse


def problem_response(
    status: int,
    code: str,
    title: str,
    *,
    detail: str = "",
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    """detail は、呼んだ側が送った値を入れないもの。空なら欄を出さない。"""
    body: dict[str, object] = {
        "type": "about:blank",
        "title": title,
        "status": int(status),
        "code": str(code),
    }
    if detail:
        body["detail"] = detail
    return JSONResponse(
        body,
        status_code=status,
        media_type="application/problem+json",
        headers=headers,
    )
