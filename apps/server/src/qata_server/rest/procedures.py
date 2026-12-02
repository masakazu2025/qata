"""手順の REST：一覧・中身・再生（docs/design/rest-api.md）。

受け取った値を確かめて、MCP のツールと同じ ProcedureService の関数を呼ぶ
（docs/adr/0020）。契約は contracts/qata-server/openapi.yaml。
"""

from __future__ import annotations

import base64
import logging
from collections.abc import Mapping
from typing import Annotated, Any, Protocol

from fastapi import APIRouter, Depends, Request
from starlette.responses import JSONResponse, Response

from .. import log
from ..procedures.lookup import parse_run_body
from ..procedures.model import Procedure, RunResult, Summary, list_document
from ..procedures.plan import RunStoppedError
from .answers import NOT_DELIVERED, answer
from .body import ensure_json_content_type, read_json
from .disconnect import run_while_connected

logger = logging.getLogger(__name__)


class Procedures(Protocol):
    async def list(self) -> list[Summary]: ...

    async def get(self, name: str) -> Procedure: ...

    async def run(
        self, name: str, values: Mapping[str, Any] | None = None
    ) -> RunResult: ...


def get_procedures(request: Request) -> Procedures:
    """組み立て（app.py）が app.state に置いた中身。"""
    return request.app.state.procedures


Service = Annotated[Procedures, Depends(get_procedures)]

router = APIRouter()


@router.get("/api/procedures")
async def list_procedures(procedures: Service) -> Response:
    async def handle() -> Response:
        found = await procedures.list()
        logger.info("REST が結果を返した")
        return JSONResponse(list_document(found))

    return await answer("list_procedures", handle)


@router.get("/api/procedures/{name}")
async def get_procedure(name: str, procedures: Service) -> Response:
    async def handle() -> Response:
        procedure = await procedures.get(name)
        logger.info("REST が結果を返した")
        return JSONResponse(procedure.as_document())

    return await answer("get_procedure", handle, name)


@router.post("/api/procedures/{name}/runs")
async def run_procedure(name: str, request: Request, procedures: Service) -> Response:
    async def handle() -> Response:
        # 確かめる順：Content-Type → 本文の形 → 再生中から先は run()（REST-CHECK）
        ensure_json_content_type(request.headers)
        values = parse_run_body(read_json(await request.body()))
        try:
            result = await run_while_connected(
                request.receive, lambda: procedures.run(name, values)
            )
        except RunStoppedError as stopped:
            with log.add_context(code=stopped.reason):
                logger.info("REST が再生の結果を返した（outcome=stopped）")
            return JSONResponse(_stopped_document(stopped))
        if result is None:  # 切れた。止めたことは、再生がログに出している
            return Response(status_code=NOT_DELIVERED)
        logger.info("REST が再生の結果を返した（outcome=completed）")
        return JSONResponse(_completed_document(result))

    return await answer("run_procedure", handle, name)


def _completed_document(result: RunResult) -> dict[str, Any]:
    return {
        "outcome": "completed",
        "procedure_name": result.name,
        "operation_count": result.operation_count,
        "images": [
            {"media_type": "image/png", "data": base64.b64encode(png).decode("ascii")}
            for png in result.images
        ],
    }


def _stopped_document(stopped: RunStoppedError) -> dict[str, Any]:
    body: dict[str, Any] = {
        "outcome": "stopped",
        # 道筋の一段目が、再生した手順
        "procedure_name": stopped.frames[0].procedure,
        "operation_count": stopped.operation_count,
        "stopped_at": [
            {
                "procedure_name": one.procedure,
                "operation_number": one.number,
                "operation": one.operation,
            }
            for one in stopped.frames
        ],
        "code": str(stopped.reason),
    }
    if stopped.detail:
        body["detail"] = stopped.detail
    return body
