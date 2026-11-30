from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from starlette.concurrency import run_in_threadpool

from app.core.access import require_pilot
from app.domain.upload_metadata import validate_upload_metadata
from app.services import executions as service
from .uploads import read_upload

router = APIRouter(prefix="/api/executions", tags=["Ejecuciones guardadas"], dependencies=[Depends(require_pilot)])


@router.post("", summary="Validar y guardar una ejecución; devolver la existente si es duplicada",
    openapi_extra={"requestBody": {"required": True, "content": {
        "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
    }}}, responses={201: {"description": "Guardada"}, 200: {"description": "Ya existente"}})
async def upload_execution(request: Request, response: Response,
    filename: str = "", display_name: str = "", description: str = "",
) -> dict:
    # Rechazar metadatos inválidos antes de recibir el archivo.
    validate_upload_metadata(filename, display_name, description)
    raw = await read_upload(request, filename)
    record, created = await run_in_threadpool(service.upload_execution, raw, filename, display_name, description)
    response.status_code = 201 if created else 200
    return {"stored": True, "created": created,
            "message": "Ejecución guardada." if created else "Este archivo ya estaba cargado.",
            "execution": record}


@router.get("")
def executions(limit: Annotated[int, Query(ge=1, le=100)] = 20,
               offset: Annotated[int, Query(ge=0)] = 0) -> dict:
    return service.list_executions(limit, offset)


@router.get("/{execution_id}")
def execution(execution_id: UUID) -> dict:
    record = service.get_execution(execution_id)
    if record is None:
        raise HTTPException(404, detail={"code": "not_found", "message": "Ejecución no encontrada."})
    return record


@router.get("/{execution_id}/original")
def original(execution_id: UUID) -> Response:
    raw = service.get_original(execution_id)
    if raw is None:
        raise HTTPException(404, detail={"code": "not_found", "message": "Ejecución no encontrada."})
    return Response(raw, media_type="application/json", headers={
        "Content-Disposition": f'attachment; filename="{execution_id}.json"',
    })
