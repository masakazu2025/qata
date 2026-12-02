"""手順の REST：作る・直す・名前を直す・消す（docs/design/rest-write.md）。

受け取った値を確かめて、MCP のツールと同じ ProcedureService の関数を呼ぶ
（docs/adr/0022）。契約は contracts/qata-server/openapi.yaml。
"""

from __future__ import annotations

import logging
from http import HTTPStatus
from typing import Annotated, Protocol

from fastapi import APIRouter, Depends, Request
from starlette.responses import JSONResponse, Response

from ..operations.key_names import key_names
from ..procedures.lookup import parse_procedure_body, parse_rename_body
from ..procedures.model import Procedure, Summary
from .answers import answer
from .body import ensure_json_content_type, read_document

logger = logging.getLogger(__name__)


class ProcedureWrites(Protocol):
    async def create(self, procedure: Procedure) -> None: ...

    async def update(self, procedure: Procedure) -> None: ...

    async def rename_and_read(self, name: str, new_name: str) -> Procedure: ...

    async def delete(self, name: str) -> None: ...


def get_writes(request: Request) -> ProcedureWrites:
    """組み立て（app.py）が app.state に置いた中身。"""
    return request.app.state.procedures


Service = Annotated[ProcedureWrites, Depends(get_writes)]

router = APIRouter()


@router.post("/api/procedures")
async def create_procedure(request: Request, procedures: Service) -> Response:
    async def handle() -> Response:
        procedure = parse_procedure_body(
            "create_procedure", await _document(request), key_names()
        )
        await procedures.create(procedure)
        return _saved(procedure.summary(), HTTPStatus.CREATED)

    return await answer("create_procedure", handle)


@router.put("/api/procedures/{name}")
async def update_procedure(
    name: str, request: Request, procedures: Service
) -> Response:
    async def handle() -> Response:
        # 確かめる順：Content-Type → 本文の形 → 名前の一致 → 先は update()（REST-PUT）
        procedure = parse_procedure_body(
            "update_procedure",
            await _document(request),
            key_names(),
            path_name=name,
        )
        await procedures.update(procedure)
        return _saved(procedure.summary())

    return await answer("update_procedure", handle, name)


@router.patch("/api/procedures/{name}")
async def rename_procedure(
    name: str, request: Request, procedures: Service
) -> Response:
    async def handle() -> Response:
        new_name = parse_rename_body(await _document(request))
        renamed = await procedures.rename_and_read(name, new_name)
        return _saved(renamed.summary())

    return await answer("rename_procedure", handle, name)


@router.delete("/api/procedures/{name}")
async def delete_procedure(name: str, procedures: Service) -> Response:
    # 本文と Content-Type は見ない（REST-DEL-05）
    async def handle() -> Response:
        await procedures.delete(name)
        logger.info("REST が結果を返した")
        return Response(status_code=HTTPStatus.NO_CONTENT)

    return await answer("delete_procedure", handle, name)


async def _document(request: Request) -> object:
    ensure_json_content_type(request.headers)
    return read_document(await request.body())


def _saved(summary: Summary, status: HTTPStatus = HTTPStatus.OK) -> Response:
    logger.info("REST が結果を返した")
    return JSONResponse(summary.as_document(), status_code=status)
