"""Conexiones cortas y transacciones; nunca registrar URL ni contraseñas."""
from contextlib import contextmanager
import os

import psycopg
from psycopg.rows import dict_row


class DatabaseUnavailable(Exception):
    pass


@contextmanager
def connection():
    url = os.getenv("DATABASE_URL", "")
    if not url:
        raise DatabaseUnavailable
    try:
        with psycopg.connect(url, row_factory=dict_row, connect_timeout=3, prepare_threshold=None) as conn:
            conn.isolation_level = psycopg.IsolationLevel.READ_COMMITTED
            conn.execute("SET LOCAL statement_timeout = '10s'")
            yield conn
    except (psycopg.OperationalError, psycopg.InterfaceError, psycopg.errors.UndefinedTable,
            psycopg.errors.InvalidSchemaName, psycopg.errors.InsufficientPrivilege,
            psycopg.errors.QueryCanceled) as error:
        raise DatabaseUnavailable from error
