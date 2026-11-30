"""PostgreSQL local del proyecto: sin servicios globales ni contraseñas en consola."""
import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys

from dotenv import dotenv_values, load_dotenv, set_key
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app.db.migrations import migrate

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT / ".local" / "postgres"
DATA = LOCAL / "data"
SETTINGS = LOCAL / "settings.json"
ENV_FILE = ROOT / ".env"
ADMIN_ENV_FILE = ROOT / ".env.db"
APP_ROLE = "tomografia_app"
ADMIN_ROLE = "tomografia_admin"
DB_NAME = "tomografia"
PORT = 55432


def pg_binary_dir() -> Path:
    configured = os.getenv("PG_BIN")
    found = shutil.which("pg_ctl")
    candidate = Path(configured) if configured else (Path(found).parent if found else Path("C:/Program Files/PostgreSQL/16/bin"))
    if not (candidate / "pg_ctl.exe").exists():
        raise RuntimeError("No se encontró PostgreSQL. Configurá PG_BIN con la carpeta bin de tu instalación.")
    return candidate


def pg_run(binary: str, args: list[str], *, check=True) -> subprocess.CompletedProcess:
    # En Windows un proceso servidor puede heredar tuberías capturadas y dejar
    # esperando al lanzador. La salida va a un archivo local, no a PIPE.
    LOCAL.mkdir(parents=True, exist_ok=True)
    with (LOCAL / "commands.log").open("a", encoding="utf-8") as output:
        return subprocess.run([str(pg_binary_dir() / (binary + ".exe")), *args],
            check=check, stdout=output, stderr=output, stdin=subprocess.DEVNULL, timeout=90,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)


def is_running() -> bool:
    return DATA.exists() and pg_run("pg_ctl", ["-D", str(DATA), "status"], check=False).returncode == 0


def read_settings() -> dict:
    if not SETTINGS.exists():
        raise RuntimeError("Falta preparar la base local: ejecutá db.cmd setup.")
    return json.loads(SETTINGS.read_text(encoding="utf-8"))


def conninfo(settings, database=DB_NAME, admin=False):
    return make_conninfo(host="127.0.0.1", port=PORT, dbname=database,
        user=ADMIN_ROLE if admin else APP_ROLE,
        password=settings["admin_password" if admin else "app_password"])


def start() -> None:
    if not (DATA / "PG_VERSION").exists():
        raise RuntimeError("Falta preparar la base local: ejecutá db.cmd setup.")
    if not is_running():
        with socket.socket() as check_port:
            try:
                check_port.bind(("127.0.0.1", PORT))
            except OSError:
                raise RuntimeError(f"El puerto {PORT} está ocupado por otro proceso; no se lo modificó.") from None
        pg_run("pg_ctl", ["-D", str(DATA), "-l", str(LOCAL / "postgres.log"), "-w", "start"])
    print(f"PostgreSQL del proyecto iniciado en 127.0.0.1:{PORT}.")


def setup() -> None:
    pg_binary_dir()
    LOCAL.mkdir(parents=True, exist_ok=True)
    if not SETTINGS.exists():
        if DATA.exists():
            raise RuntimeError("Hay un directorio de datos sin configuración propia; no se sobrescribió.")
        if dotenv_values(ENV_FILE).get("DATABASE_URL"):
            raise RuntimeError(".env ya apunta a una base. No se cambió: usá migrate para esa base o una configuración local separada.")
        settings = {"admin_password": secrets.token_urlsafe(32), "app_password": secrets.token_urlsafe(32),
                    "pilot_token": secrets.token_urlsafe(32)}
        SETTINGS.write_text(json.dumps(settings), encoding="utf-8")
    settings = read_settings()
    if not (DATA / "PG_VERSION").exists():
        password_file = LOCAL / "init-password.txt"
        password_file.write_text(settings["admin_password"], encoding="utf-8")
        try:
            pg_run("initdb", ["-D", str(DATA), "-U", ADMIN_ROLE, "--pwfile", str(password_file),
                "--auth=scram-sha-256", "--encoding=UTF8", "--locale=C"])
        finally:
            password_file.unlink(missing_ok=True)
        with (DATA / "postgresql.conf").open("a", encoding="utf-8") as config:
            config.write(f"\n# Instancia local exclusiva de tomografia-web\nlisten_addresses = '127.0.0.1'\nport = {PORT}\n")
    start()
    # Solo opera en nuestra instancia y base; nunca elimina bases ni roles.
    with psycopg.connect(conninfo(settings, database="postgres", admin=True), autocommit=True, connect_timeout=3) as conn:
        if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (APP_ROLE,)).fetchone():
            conn.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT PASSWORD {}").format(
                sql.Identifier(APP_ROLE), sql.Literal(settings["app_password"])))
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname=%s", (DB_NAME,)).fetchone():
            conn.execute(sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8'").format(sql.Identifier(DB_NAME), sql.Identifier(ADMIN_ROLE)))
        conn.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(DB_NAME)))
        conn.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(DB_NAME), sql.Identifier(APP_ROLE)))
    admin_url = conninfo(settings, admin=True)
    values = {"DATABASE_URL": conninfo(settings),
              "DATABASE_APP_ROLE": APP_ROLE, "PILOT_ACCESS_TOKEN": settings["pilot_token"]}
    if not ENV_FILE.exists():
        shutil.copyfile(ROOT / ".env.example", ENV_FILE)
    existing = dotenv_values(ENV_FILE)
    for key in ("DATABASE_URL", "DATABASE_APP_ROLE"):
        if existing.get(key) and existing[key] != values[key]:
            raise RuntimeError(f"{key} ya tiene otra configuración; no se sobrescribió.")
    for key, value in values.items():
        if not existing.get(key):
            set_key(str(ENV_FILE), key, value)
    admin_existing = dotenv_values(ADMIN_ENV_FILE).get("DATABASE_ADMIN_URL")
    if admin_existing and admin_existing != admin_url:
        raise RuntimeError(".env.db ya apunta a otra base de administración; no se sobrescribió.")
    if not admin_existing:
        set_key(str(ADMIN_ENV_FILE), "DATABASE_ADMIN_URL", admin_url)
    applied = migrate(admin_url, APP_ROLE)
    print("Base tomografia preparada. Credenciales guardadas en backend/.env (no compartir ni versionar).")
    print("Migraciones nuevas: " + (", ".join(applied) or "ninguna; esquema actualizado"))


def test_database() -> int:
    start()
    settings = read_settings()
    test_name = "tomografia_test"
    with psycopg.connect(conninfo(settings, database="postgres", admin=True), autocommit=True, connect_timeout=3) as conn:
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname=%s", (test_name,)).fetchone():
            conn.execute(sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8'").format(sql.Identifier(test_name), sql.Identifier(ADMIN_ROLE)))
        conn.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(test_name)))
        conn.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(test_name), sql.Identifier(APP_ROLE)))
    admin = conninfo(settings, database=test_name, admin=True)
    migrate(admin, APP_ROLE)
    env = {**os.environ, "TEST_ADMIN_URL": admin, "DATABASE_URL": conninfo(settings, database=test_name),
           "DATABASE_APP_ROLE": APP_ROLE, "PILOT_ACCESS_TOKEN": secrets.token_urlsafe(32)}
    print("Pruebas en tomografia_test; no se borra ni modifica la base de demostración.", flush=True)
    return subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests_db", "-v"], cwd=ROOT, env=env).returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["setup", "start", "stop", "status", "migrate", "test"], nargs="?", default="start")
    args = parser.parse_args()
    load_dotenv(ENV_FILE)
    try:
        if args.action == "setup":
            setup()
        elif args.action == "start":
            start()
        elif args.action == "stop":
            if is_running():
                pg_run("pg_ctl", ["-D", str(DATA), "-m", "fast", "-w", "stop"])
            print("PostgreSQL del proyecto detenido. Los datos permanecen en disco.")
        elif args.action == "status":
            print("PostgreSQL del proyecto: " + ("iniciado" if is_running() else "detenido"))
        elif args.action == "test":
            return test_database()
        else:
            load_dotenv(ADMIN_ENV_FILE)
            admin = os.getenv("DATABASE_ADMIN_URL", "")
            if not admin:
                raise RuntimeError("Falta DATABASE_ADMIN_URL para migraciones.")
            applied = migrate(admin, os.getenv("DATABASE_APP_ROLE", APP_ROLE))
            print("Migraciones nuevas: " + (", ".join(applied) or "ninguna; esquema actualizado"))
        return 0
    except (RuntimeError, psycopg.Error, subprocess.SubprocessError, OSError) as error:
        # Las excepciones de conexión pueden incluir datos sensibles: no volcarlas.
        if isinstance(error, RuntimeError):
            print(str(error))
        elif isinstance(error, subprocess.CalledProcessError):
            print("Falló una operación PostgreSQL local. Revisá backend/.local/postgres/commands.log y postgres.log.")
        else:
            print(f"No se pudo completar la operación ({type(error).__name__}). Revisá inicio, configuración y permisos locales.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
