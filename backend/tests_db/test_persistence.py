"""Pruebas contra PostgreSQL real, exclusivamente en tomografia_test."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
from threading import Barrier
from unittest.mock import patch
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient
import psycopg
from psycopg.conninfo import conninfo_to_dict

from app.main import app
from app.db.migrations import migrate
from app.domain.validation import validate_tomography

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
HISTORICAL = (FIXTURES / "ghz-historico.json").read_bytes()
SIM = (FIXTURES / "ghz-sim-run_1.json").read_bytes()


class PersistenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.admin_url = os.getenv("TEST_ADMIN_URL", "")
        cls.app_url = os.getenv("DATABASE_URL", "")
        if not cls.admin_url or not cls.app_url:
            raise RuntimeError("Ejecutá db.cmd test para preparar la base exclusiva de pruebas.")
        for url in (cls.admin_url, cls.app_url):
            if conninfo_to_dict(url).get("dbname") != "tomografia_test":
                raise RuntimeError("Las pruebas de escritura solo se permiten en tomografia_test.")

        cls.guard = psycopg.connect(cls.admin_url, autocommit=True)
        if not cls.guard.execute("SELECT pg_try_advisory_lock(27012027)").fetchone()[0]:
            cls.guard.close()
            raise RuntimeError("Ya hay otra suite de persistencia ejecutándose.")
        if cls.guard.execute("SELECT count(*) FROM tomography.executions").fetchone()[0]:
            cls.guard.close()
            raise RuntimeError("tomografia_test contiene filas previas; revisarlas antes de ejecutar. No se borraron.")

    @classmethod
    def tearDownClass(cls):
        cls.guard.close()

    def setUp(self):
        self.created_ids = set()
        self.token = secrets.token_urlsafe(32)
        self.environment = patch.dict(os.environ, {"PILOT_ACCESS_TOKEN": self.token})
        self.environment.start()
        self.client = TestClient(app)
        self.headers = {"Authorization": "Bearer " + self.token}

    def tearDown(self):
        self.client.close()
        self.environment.stop()
        # Solo ids creados por esta prueba, exclusivamente en tomografia_test.
        with psycopg.connect(self.admin_url) as conn:
            conn.execute("DELETE FROM tomography.executions WHERE id = ANY(%s::uuid[])", (list(self.created_ids),))

    def upload(self, raw=HISTORICAL, **metadata):
        response = self.client.post("/api/executions", content=raw,
            params={"filename": "ghz.json", "display_name": "GHZ histórico", "description": "Muestra de prueba identificada", **metadata},
            headers={**self.headers, "Content-Type": "application/octet-stream"})
        if response.status_code == 201:
            self.created_ids.add(response.json()["execution"]["id"])
        return response

    def listing(self):
        response = self.client.get("/api/executions", headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_declared_device_is_listed_without_inference(self):
        raw = json.loads(HISTORICAL)
        raw["metadata"]["device"] = {"name": "Equipo declarado de prueba", "verified": False}
        saved = self.upload(json.dumps(raw).encode()).json()["execution"]
        self.assertEqual(saved["device"], raw["metadata"]["device"])
        self.assertEqual(self.listing()["items"][0]["device"], saved["device"])
        self.assertEqual(self.client.get(f"/api/executions/{saved['id']}", headers=self.headers).json()["device"], saved["device"])
        unknown = self.upload(SIM).json()["execution"]
        self.assertIsNone(unknown["device"])

    def test_round_trip_bytes_jsonb_normalized_and_metadata(self):
        for raw, name in ((HISTORICAL, "Histórico"), (SIM, "Simulación")):
            with self.subTest(name=name):
                response = self.upload(raw, display_name=name)
                self.assertEqual(response.status_code, 201, response.text)
                saved = response.json()
                self.assertTrue(saved["created"])
                execution = saved["execution"]
                identifier = execution["id"]
                self.assertEqual(execution["sha256"], sha256(raw).hexdigest())
                self.assertEqual(execution["byte_size"], len(raw))
                self.assertEqual(execution["display_name"], name)
                detail = self.client.get(f"/api/executions/{identifier}", headers=self.headers).json()
                result = validate_tomography(raw, "test.json")
                self.assertEqual(detail["original_json"], json.loads(raw))
                self.assertEqual(detail["normalized"], result.normalized)
                self.assertEqual(detail["expanded_zeros"], result.expanded_zeros)
                self.assertEqual(detail["warnings"], result.warnings)
                self.assertIn("uploaded_at", detail)
                original = self.client.get(f"/api/executions/{identifier}/original", headers=self.headers)
                self.assertEqual(original.status_code, 200)
                self.assertEqual(original.content, raw)
                self.assertEqual(original.headers["cache-control"], "no-store")
                with psycopg.connect(self.admin_url) as conn:
                    row = conn.execute("SELECT original_bytes, original_json, normalized_json FROM tomography.executions WHERE id=%s", (identifier,)).fetchone()
                self.assertEqual(bytes(row[0]), raw)
                self.assertEqual(row[1], json.loads(raw))
                self.assertEqual(row[2], result.normalized)
        self.assertEqual(self.listing()["total"], 2)

    def test_duplicate_renamed_keeps_identity_and_initial_metadata(self):
        first = self.upload().json()["execution"]
        second = self.upload(filename="renombrado.json", display_name="Otro nombre", description="Otro comentario")
        self.assertEqual(second.status_code, 200, second.text)
        body = second.json()
        self.assertFalse(body["created"])
        self.assertEqual(body["message"], "Este archivo ya estaba cargado.")
        self.assertEqual(body["execution"], first)
        self.assertEqual(self.listing()["total"], 1)

    def test_different_bytes_same_filename_create_new_record(self):
        first = self.upload().json()["execution"]
        second = self.upload(HISTORICAL + b"\n")
        self.assertEqual(second.status_code, 201, second.text)
        self.assertNotEqual(second.json()["execution"]["id"], first["id"])
        self.assertEqual(self.listing()["total"], 2)

    def test_eight_concurrent_duplicates_create_exactly_one_record(self):
        barrier = Barrier(8)

        def send(index):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                response = client.post("/api/executions", content=SIM,
                    params={"filename": f"copia-{index}.json", "display_name": f"Carga {index}"},
                    headers={**self.headers, "Content-Type": "application/octet-stream"})
                return response.status_code, response.json()

        with ThreadPoolExecutor(max_workers=8) as pool:
            responses = list(pool.map(send, range(8)))
        self.created_ids.update(body["execution"]["id"] for status, body in responses if status == 201)
        self.assertEqual(sorted(status for status, _ in responses), [200] * 7 + [201], responses)
        self.assertEqual(len({body["execution"]["id"] for _, body in responses}), 1)
        self.assertEqual(sum(body["created"] for _, body in responses), 1)
        self.assertEqual(len({body["execution"]["display_name"] for _, body in responses}), 1)
        self.assertEqual(self.listing()["total"], 1)

    def test_invalid_json_and_oversize_do_not_insert(self):
        bad = json.loads(SIM)
        del bad["measurements"]["XYZ"]
        for raw, expected in ((json.dumps(bad).encode(), 422), (HISTORICAL + b" " * 1048576, 413)):
            with self.subTest(status=expected):
                response = self.upload(raw)
                self.assertEqual(response.status_code, expected, response.text)
                self.assertEqual(self.listing()["total"], 0)

    def test_missing_or_wrong_access_denied_for_every_persisted_route(self):
        identifier = self.upload().json()["execution"]["id"]
        for token in (None, "incorrecta"):
            for method, path in (("POST", "/api/executions"), ("GET", "/api/executions"),
                                 ("GET", f"/api/executions/{identifier}"), ("GET", f"/api/executions/{identifier}/original")):
                with self.subTest(token=token, method=method, path=path):
                    headers = {} if token is None else {"Authorization": "Bearer " + token}
                    response = self.client.request(method, path, headers=headers)
                    self.assertEqual(response.status_code, 401)
                    self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(self.listing()["total"], 1)

    def test_missing_config_fails_closed_and_unavailable_db_returns_503(self):
        with patch.dict(os.environ, {"PILOT_ACCESS_TOKEN": ""}):
            self.assertEqual(self.client.get("/api/executions", headers=self.headers).status_code, 503)
        for url in ("", "host=127.0.0.1 port=1 dbname=missing user=invalid password=do-not-echo"):
            with self.subTest(configured=bool(url)), patch.dict(os.environ, {"DATABASE_URL": url}):
                response = self.client.get("/api/executions", headers=self.headers)
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("do-not-echo", response.text)

    def test_shared_collection_and_unknown_identifier(self):
        first = self.upload().json()["execution"]["id"]
        self.assertEqual(self.upload().status_code, 200)
        self.assertEqual(self.listing()["items"][0]["id"], first)
        for suffix in ("", "/original"):
            self.assertEqual(self.client.get(f"/api/executions/{uuid4()}{suffix}", headers=self.headers).status_code, 404)

    def test_database_role_keeps_only_read_insert_permissions(self):
        identifier = self.upload().json()["execution"]["id"]
        with psycopg.connect(self.app_url, autocommit=True) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM tomography.executions").fetchone()[0], 1)
            for statement in ("DELETE FROM tomography.executions WHERE id=%s", "UPDATE tomography.executions SET display_name='alterado' WHERE id=%s"):
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    conn.execute(statement, (identifier,))
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute("CREATE TABLE tomography.not_allowed(id int)")
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute("SELECT * FROM tomography.schema_migrations")
            self.assertFalse(conn.execute("SELECT rolsuper FROM pg_roles WHERE rolname=current_user").fetchone()[0])
            self.assertFalse(conn.execute("SELECT has_schema_privilege('public', 'tomography', 'USAGE')").fetchone()[0])

    def test_database_unique_constraint_and_original_hash_are_enforced(self):
        identifier = self.upload().json()["execution"]["id"]
        with psycopg.connect(self.admin_url, autocommit=True) as conn:
            with self.assertRaises(psycopg.errors.UniqueViolation):
                conn.execute("""INSERT INTO tomography.executions
                    SELECT %s, sha256, filename, display_name, description, uploaded_at,
                    original_bytes, original_json, normalized_json, expanded_zeros, warnings FROM tomography.executions WHERE id=%s""", (uuid4(), identifier))
            with self.assertRaises(psycopg.errors.CheckViolation):
                conn.execute("UPDATE tomography.executions SET sha256=%s WHERE id=%s", ("0" * 64, identifier))

    def test_pagination_order_and_out_of_range_page(self):
        self.upload(HISTORICAL)
        self.upload(SIM)
        response = self.client.get("/api/executions?limit=1&offset=0", headers=self.headers).json()
        self.assertEqual(response["total"], 2)
        self.assertEqual(len(response["items"]), 1)
        self.assertEqual(response["items"][0]["mode"], "sim")
        self.assertNotIn("original_bytes", response["items"][0])
        empty = self.client.get("/api/executions?limit=1&offset=100", headers=self.headers).json()
        self.assertEqual(empty["total"], 2)
        self.assertEqual(empty["items"], [])
        self.assertEqual(self.client.get("/api/executions?limit=101", headers=self.headers).status_code, 422)

    def test_transaction_commits_across_new_clients(self):
        record = self.upload().json()["execution"]
        with TestClient(app) as new_client:
            response = new_client.get(f"/api/executions/{record['id']}", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["sha256"], record["sha256"])

    def test_optional_dates_remain_unknown_and_upload_date_is_separate(self):
        doc = json.loads(HISTORICAL)
        del doc["metadata"]["start-timestamp"]
        del doc["metadata"]["end-timestamp"]
        record = self.upload(json.dumps(doc).encode()).json()["execution"]
        self.assertIsNone(record["acquisition_interval"])
        self.assertIsNotNone(record["uploaded_at"])
        self.assertIsNone(record["mode"])

    def test_jsonb_incompatible_values_reject_without_partial_write(self):
        doc = json.loads(HISTORICAL)
        doc["metadata"]["note"] = "con\x00nulo"
        response = self.upload(json.dumps(doc).encode())
        self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(response.json()["error"]["code"], "unsupported_database_value")
        doc["metadata"]["note"] = 0
        raw = json.dumps(doc).replace('"note": 0', '"note": 1e-20000').encode()
        response = self.upload(raw)
        self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(response.json()["error"]["code"], "unsupported_database_value")
        self.assertEqual(self.listing()["total"], 0)

    def test_original_jsonb_preserves_decimal_text_and_original_download(self):
        doc = json.loads(HISTORICAL)
        doc["metadata"]["precise"] = "number"
        decimal = "0.12345678901234567890123456789"
        raw = json.dumps(doc).replace('"precise": "number"', '"precise": ' + decimal).encode()
        response = self.upload(raw)
        self.assertEqual(response.status_code, 201, response.text)
        identifier = response.json()["execution"]["id"]
        with psycopg.connect(self.admin_url) as conn:
            self.assertEqual(conn.execute("SELECT original_json->'metadata'->>'precise' FROM tomography.executions WHERE id=%s", (identifier,)).fetchone()[0], decimal)
        self.assertEqual(self.client.get(f"/api/executions/{identifier}/original", headers=self.headers).content, raw)

    def test_migration_is_repeatable_without_losing_records(self):
        identifier = self.upload().json()["execution"]["id"]
        self.assertEqual(migrate(self.admin_url), [])
        self.assertEqual(self.listing()["total"], 1)
        self.assertEqual(self.listing()["items"][0]["id"], identifier)

    def test_untrusted_upload_labels_are_data_not_sql_and_metadata_limits(self):
        label = "x'); DROP TABLE tomography.executions; --"
        response = self.upload(display_name=label)
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["execution"]["display_name"], label)
        for metadata in ({"display_name": "x" * 201}, {"description": "\x00"}, {"filename": "x" * 256 + ".json"}):
            with self.subTest(field=list(metadata)):
                self.assertEqual(self.upload(**metadata).status_code, 422)
        self.assertEqual(self.listing()["total"], 1)

    def test_simplified_schema_api_and_optional_multiline_description(self):
        removed = {"scope_id", "provenance", "contract_version", "source_format", "profile"}
        with psycopg.connect(self.admin_url) as conn:
            columns = {row[0] for row in conn.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='tomography' AND table_name='executions'")}
        self.assertFalse(removed & columns)
        self.assertIn("description", columns)
        self.assertIn("expanded_zeros", columns)
        for raw, text in ((HISTORICAL, ""), (SIM, "Primer comentario\nSegunda línea")):
            response = self.upload(raw, description=text)
            self.assertEqual(response.status_code, 201, response.text)
            record = response.json()["execution"]
            self.assertEqual(record["description"], text)
            self.assertFalse(removed & record.keys())
            detail = self.client.get(f"/api/executions/{record['id']}", headers=self.headers).json()
            self.assertFalse(removed & detail.keys())
            self.assertEqual(detail["description"], text)
            self.assertIn("expanded_zeros", detail)
        self.assertEqual(sum(map(len, detail["expanded_zeros"].values())), 46)
        parameters = self.client.get("/openapi.json").json()["paths"]["/api/executions"]["post"]["parameters"]
        self.assertIn("description", {param["name"] for param in parameters})
        self.assertNotIn("provenance", {param["name"] for param in parameters})

    def test_authorization_header_allowed_by_cors(self):
        response = self.client.options("/api/executions", headers={
            "Origin": "http://127.0.0.1:5173", "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type"})
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
