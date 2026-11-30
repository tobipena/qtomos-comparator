"""Reglas de los textos que acompañan una carga."""
from .errors import ValidationProblem


def checked_text(value: str, path: str, maximum: int) -> str:
    if not value.strip() or len(value) > maximum or any(ord(char) < 32 for char in value):
        raise ValidationProblem("invalid_upload_metadata", path, f"{path} debe tener entre 1 y {maximum} caracteres, sin caracteres de control.")
    return value


def checked_description(value: str) -> str:
    if len(value) > 1000 or any(ord(char) < 32 and char not in "\n\r\t" for char in value):
        raise ValidationProblem("invalid_upload_metadata", "description", "La descripción admite hasta 1000 caracteres, incluidos saltos de línea, sin caracteres de control inválidos.")
    return value


def validate_upload_metadata(filename: str, display_name: str, description: str) -> None:
    checked_text(filename, "filename", 255)
    checked_text(display_name or filename, "display_name", 200)
    checked_description(description)
