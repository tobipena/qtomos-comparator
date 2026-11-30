"""Migraciones explícitas: no modificar el esquema al iniciar cada API."""
from hashlib import sha256
from pathlib import Path

import psycopg
from psycopg import sql

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


def migrate(admin_url: str, app_role: str = "tomografia_app") -> list[str]:
    applied = []
    with psycopg.connect(admin_url, connect_timeout=3, prepare_threshold=None) as conn:
        # Serializa dos migradores sin afectar otras bases.
        conn.execute("SELECT pg_advisory_xact_lock(27012026)")
        conn.execute("CREATE SCHEMA IF NOT EXISTS tomography")
        conn.execute("REVOKE ALL ON SCHEMA tomography FROM PUBLIC")
        conn.execute("""CREATE TABLE IF NOT EXISTS tomography.schema_migrations (
            version text PRIMARY KEY, sha256 text NOT NULL,
            applied_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        for path in sorted(MIGRATIONS.glob("*.sql")):
            raw = path.read_bytes()
            checksum = sha256(raw).hexdigest()
            previous = conn.execute("SELECT sha256 FROM tomography.schema_migrations WHERE version = %s", (path.name,)).fetchone()
            if previous:
                if previous[0] != checksum:
                    raise RuntimeError(f"La migración aplicada {path.name} cambió; crear otra migración, no editar la anterior.")
                continue
            conn.execute(raw.decode("utf-8"), prepare=False)
            conn.execute("INSERT INTO tomography.schema_migrations (version, sha256) VALUES (%s, %s)", (path.name, checksum))
            applied.append(path.name)
        conn.execute(sql.SQL("GRANT USAGE ON SCHEMA tomography TO {}").format(sql.Identifier(app_role)))
        conn.execute(sql.SQL("GRANT SELECT, INSERT ON tomography.executions TO {}").format(sql.Identifier(app_role)))
    return applied
