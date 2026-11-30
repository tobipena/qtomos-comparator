"""Casos de uso de ejecuciones, independientes del transporte HTTP."""
from uuid import UUID

from app.domain.upload_metadata import validate_upload_metadata
from app.domain.validation import validate_tomography
from app.repositories import executions as repository


def upload_execution(raw: bytes, filename: str, display_name: str, description: str) -> tuple[dict, bool]:
    validate_upload_metadata(filename, display_name, description)
    result = validate_tomography(raw, filename)
    return repository.save_execution(result, filename, display_name or filename, description)


def list_executions(limit: int, offset: int) -> dict:
    return repository.list_executions(limit, offset)


def get_execution(execution_id: UUID) -> dict | None:
    return repository.get_execution(execution_id)


def get_original(execution_id: UUID) -> bytes | None:
    return repository.get_original(execution_id)
