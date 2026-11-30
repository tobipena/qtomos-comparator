"""Recepción HTTP limitada; no guarda ni interpreta mediciones."""
from fastapi import Request
from starlette.requests import ClientDisconnect

from app.domain.errors import ValidationProblem
from app.domain.validation import MAX_FILE_BYTES, size_problem, validate_filename


async def read_upload(request: Request, filename: str) -> bytes:
    validate_filename(filename)
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type not in ("application/json", "application/octet-stream"):
        raise ValidationProblem("unsupported_media_type", "$", "Enviar los bytes del archivo como application/json o application/octet-stream; no multipart.", 415)
    if request.headers.get("content-encoding", "identity").lower() != "identity":
        raise ValidationProblem("unsupported_encoding", "$", "Enviar el archivo sin compresión.", 415)
    raw = await read_limited_file(request)
    return raw


async def read_limited_file(request: Request) -> bytes:
    body = bytearray()
    try:
        async for chunk in request.stream():
            # No confiar en Content-Length: contar lo realmente recibido.
            if len(body) + len(chunk) > MAX_FILE_BYTES:
                raise size_problem()
            body.extend(chunk)
    except ClientDisconnect:
        raise ValidationProblem("incomplete_upload", "$", "La transferencia del archivo se interrumpió.", 400) from None
    return bytes(body)


