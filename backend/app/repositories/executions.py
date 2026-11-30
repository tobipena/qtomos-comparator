"""Persistencia de originales y resultados validados, en la colección compartida del piloto."""
from hashlib import sha256
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb

from app.db.connection import connection
from app.domain.models import ValidatedTomography
from app.domain.errors import ValidationProblem

# Listados livianos: no transfieren originales ni los 216 conteos por cada fila.
SUMMARY = """id, filename, display_name, description, uploaded_at,
    sha256, octet_length(original_bytes) AS byte_size, normalized_json->>'circuit_label' AS circuit_label,
    normalized_json->>'mode' AS mode, normalized_json->>'endian' AS endian,
    normalized_json->'acquisition_interval' AS acquisition_interval,
    normalized_json->'original_metadata'->'device' AS device"""


def check_jsonb_strings(document) -> None:
    pending = [(document, "$")]
    while pending:
        value, path = pending.pop()
        if isinstance(value, dict):
            for key, child in value.items():
                if "\x00" in key:
                    raise ValidationProblem("unsupported_database_value", path, "PostgreSQL JSONB no admite el carácter nulo U+0000 en claves.")
                pending.append((child, f"{path}.{key}"))
        elif isinstance(value, list):
            pending.extend((child, f"{path}[{index}]") for index, child in enumerate(value))
        elif isinstance(value, str) and "\x00" in value:
            raise ValidationProblem("unsupported_database_value", path, "PostgreSQL JSONB no admite el carácter nulo U+0000; el archivo no se guardó ni se modificó.")


def save_execution(result: ValidatedTomography, filename: str, display_name: str, description: str) -> tuple[dict, bool]:
    check_jsonb_strings(result.original_document)
    digest = sha256(result.original_bytes).hexdigest()
    try:
        with connection() as conn:
            inserted = conn.execute(f"""INSERT INTO tomography.executions (
                id, sha256, filename, display_name, description, original_bytes,
                original_json, normalized_json, expanded_zeros, warnings
            ) VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s)
            ON CONFLICT ON CONSTRAINT executions_sha256_unique DO NOTHING
            RETURNING {SUMMARY}""", (
                uuid4(), digest, filename, display_name, description, result.original_bytes,
                result.original_bytes.decode("utf-8-sig"), Jsonb(result.normalized), Jsonb(result.expanded_zeros), Jsonb(result.warnings),
            )).fetchone()
            if inserted:
                return inserted, True
            # Consulta separada en READ COMMITTED: ve la fila que otra transacción
            # acaba de confirmar mientras INSERT esperaba por la restricción única.
            existing = conn.execute(f"SELECT {SUMMARY} FROM tomography.executions WHERE sha256=%s", (digest,)).fetchone()
            if existing is None:
                raise RuntimeError("No se encontró el registro después de resolver el duplicado.")
            return existing, False
    except (psycopg.errors.NumericValueOutOfRange, psycopg.errors.UntranslatableCharacter,
            psycopg.errors.InvalidTextRepresentation) as error:
        raise ValidationProblem("unsupported_database_value", "$", "El JSON contiene un valor que PostgreSQL JSONB no puede representar. No se guardó ni se corrigió el archivo.") from error


def list_executions(limit: int, offset: int) -> dict:
    with connection() as conn:
        # Conteo y página comparten instantánea aun si entra una carga concurrente.
        # Un solo SELECT devuelve el total incluso cuando la página está vacía.
        row = conn.execute(f"""SELECT
            (SELECT count(*) FROM tomography.executions) AS total,
            COALESCE((SELECT jsonb_agg(page ORDER BY uploaded_at DESC, id DESC)
                FROM (SELECT {SUMMARY} FROM tomography.executions
                    ORDER BY uploaded_at DESC, id DESC LIMIT %s OFFSET %s) AS page), '[]'::jsonb) AS items""",
            (limit, offset)).fetchone()
        return {**row, "limit": limit, "offset": offset}


def get_execution(execution_id: UUID) -> dict | None:
    with connection() as conn:
        return conn.execute(f"""SELECT {SUMMARY}, original_json, normalized_json AS normalized,
            expanded_zeros, warnings FROM tomography.executions WHERE id=%s""",
            (execution_id,)).fetchone()


def get_original(execution_id: UUID) -> bytes | None:
    with connection() as conn:
        row = conn.execute("SELECT original_bytes FROM tomography.executions WHERE id=%s", (execution_id,)).fetchone()
        return bytes(row["original_bytes"]) if row else None
