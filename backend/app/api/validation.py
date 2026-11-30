"""Ruta pública de validación sin persistencia."""
from typing import Annotated
from fastapi import APIRouter, Query, Request

from app.domain.validation import validate_tomography
from .uploads import read_upload

router = APIRouter()


@router.post(
    "/api/tomographies/validate",
    tags=["Tomografías"],
    summary="Validar una tomografía completa sin guardarla",
    responses={
        400: {"description": "Transferencia incompleta"},
        413: {"description": "Archivo mayor que 1 MiB"},
        415: {"description": "Tipo de cuerpo o compresión no admitidos"},
        422: {"description": "Archivo fuera del contrato 0.2; error con code, path y message"},
    },
    openapi_extra={"requestBody": {
        "required": True,
        "description": "Bytes UTF-8 del archivo original, sin envolver ni reserializar. Nombre en filename. Máximo 1 MiB. No multipart.",
        "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
    }},
)
async def validate_file(
    request: Request,
    filename: Annotated[str, Query(description="Nombre del archivo, con extensión .json")] = "",
) -> dict:
    raw = await read_upload(request, filename)
    return validate_tomography(raw, filename).response()
