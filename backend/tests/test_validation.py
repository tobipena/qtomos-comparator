"""Casos del contrato 0.2 con muestras reales y alteraciones aisladas."""
import copy
import json
from pathlib import Path
import unittest

from fastapi.testclient import TestClient
from starlette.requests import Request

from app.main import app
from app.api.uploads import read_limited_file
from app.domain.validation import MAX_FILE_BYTES, ValidationProblem, validate_tomography

FIXTURES = Path(__file__).parent / "fixtures"
HISTORICAL = (FIXTURES / "ghz-historico.json").read_bytes()
SIM = (FIXTURES / "ghz-sim-run_1.json").read_bytes()
CONSTRUCTED = (FIXTURES / "tomografia-actual-construida.json").read_bytes()


def encode(data):
    return json.dumps(data, ensure_ascii=False).encode("utf-8")


class ValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()

    def post(self, content, filename="ejecucion.json", **kwargs):
        return self.client.post("/api/tomographies/validate", params={"filename": filename}, content=content, headers={"Content-Type": "application/octet-stream"}, **kwargs)

    def reject(self, content, code, path=None, status=422):
        response = self.post(content)
        self.assertEqual(response.status_code, status, response.text)
        data = response.json()
        self.assertFalse(data["valid"])
        self.assertFalse(data["stored"])
        self.assertNotIn("contract_version", data)
        self.assertEqual(data["error"]["code"], code, data)
        if path:
            self.assertEqual(data["error"]["path"], path)
        self.assertTrue(data["error"]["message"])

    def test_real_historical_accepted_without_inventing_mode(self):
        response = self.post(HISTORICAL)
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertNotIn("source_format", data)
        self.assertIsNone(data["normalized"]["mode"])
        self.assertEqual(data["expanded_zeros"], {})
        self.assertEqual(data["normalized"]["measurements"]["XXX"]["counts"]["000"], 201)
        self.assertEqual(data["sha256"], "97261f60ae42694267aa5b6876f2c42bf94f3e991b608e7594206ad6f00a3d37")

    def test_real_sim_expands_exactly_46_zeros_and_preserves_every_value(self):
        result = validate_tomography(SIM, "ghz.json")
        data = self.post(SIM).json()
        self.assertTrue(data["valid"])
        self.assertNotIn("profile", data)
        self.assertEqual(sum(map(len, data["expanded_zeros"].values())), 46)
        self.assertEqual(result.original_bytes, SIM)
        self.assertEqual(result.original_document, json.loads(SIM))
        self.assertEqual(data["sha256"], "7a4eba7bf1b563e38864c231f55e7e335574f42c591c9388b4ce7ad326cd9dd6")
        original = json.loads(SIM)
        self.assertEqual(len(data["normalized"]["measurements"]), 27)
        for base, entry in data["normalized"]["measurements"].items():
            self.assertEqual(len(entry["counts"]), 8)
            self.assertEqual(sum(entry["counts"].values()), 1024)
            for key, value in entry["counts"].items():
                self.assertEqual(value, original["measurements"][base]["counts"].get(key, 0))
            self.assertEqual(entry["qasm"], original["measurements"][base]["qasm"])

    def test_constructed_current_maps_to_same_216_historical_values(self):
        historical = self.post(HISTORICAL).json()["normalized"]
        current = self.post(CONSTRUCTED).json()["normalized"]
        self.assertEqual(current["original_metadata"]["example_kind"], "constructed_format_fixture_not_acquired")
        for base in historical["measurements"]:
            self.assertEqual(historical["measurements"][base]["counts"], current["measurements"][base]["counts"])

    def test_complete_dense_qpu_and_sim_accepted(self):
        for mode in ("qpu", "sim"):
            with self.subTest(mode=mode):
                doc = json.loads(CONSTRUCTED)
                doc["metadata"]["mode"] = mode
                data = self.post(encode(doc)).json()
                self.assertTrue(data["valid"])
                self.assertEqual(data["expanded_zeros"], {})

    def test_missing_base_rejected(self):
        doc = json.loads(SIM)
        del doc["measurements"]["XYZ"]
        self.reject(encode(doc), "missing_base", "measurements.XYZ")

    def test_extra_and_lowercase_bases_rejected(self):
        for base in ("III", "xxx"):
            with self.subTest(base=base):
                doc = json.loads(HISTORICAL)
                doc["measurements"][base] = doc["measurements"]["XXX"]
                self.reject(encode(doc), "invalid_base", f"measurements.{base}")

    def test_empty_bases_rejected_in_both_formats(self):
        for raw in (HISTORICAL, SIM):
            with self.subTest(format="historical" if raw == HISTORICAL else "current"):
                doc = json.loads(raw)
                doc["measurements"]["XXX"] = {}
                self.reject(encode(doc), "empty_base")
        doc = json.loads(SIM)
        doc["measurements"]["XXX"]["counts"] = {}
        self.reject(encode(doc), "empty_base")

    def test_omissions_in_historical_or_qpu_rejected(self):
        historical = json.loads(HISTORICAL)
        del historical["measurements"]["XXX"]["001"]
        self.reject(encode(historical), "missing_outcome", "measurements.XXX.001")
        qpu = json.loads(SIM)
        qpu["metadata"]["mode"] = "qpu"
        self.reject(encode(qpu), "missing_outcome", "measurements.XXX.counts.001")

    def test_deleting_positive_sim_count_is_not_treated_as_zero(self):
        doc = json.loads(SIM)
        del doc["measurements"]["XXX"]["counts"]["000"]
        self.reject(encode(doc), "sparse_shots_mismatch", "measurements.XXX.counts")

    def test_sparse_requires_shots_equality_even_in_other_dense_bases(self):
        doc = json.loads(SIM)
        doc["measurements"]["XYZ"]["counts"]["000"] += 1
        self.reject(encode(doc), "sparse_shots_mismatch", "measurements.XYZ.counts")

    def test_dense_shots_mismatch_is_warning_not_rescaling(self):
        for raw in (HISTORICAL, CONSTRUCTED):
            with self.subTest(format=raw == HISTORICAL):
                doc = json.loads(raw)
                doc["metadata"]["shots"] = 512
                data = self.post(encode(doc)).json()
                self.assertTrue(data["valid"])
                self.assertEqual(len(data["warnings"]), 27)
                self.assertEqual(data["normalized"]["measurements"]["XXX"]["counts"]["000"], 201)

    def test_shots_need_not_be_1024(self):
        doc = json.loads(SIM)
        doc["metadata"]["shots"] = 2048
        for base in doc["measurements"].values():
            base["counts"] = {key: count * 2 for key, count in base["counts"].items()}
        self.assertEqual(self.post(encode(doc)).status_code, 200)

    def test_bad_result_keys_rejected(self):
        for key in ("00", "0000", "abc", "8"):
            with self.subTest(key=key):
                doc = json.loads(SIM)
                doc["measurements"]["XXX"]["counts"][key] = 0
                self.reject(encode(doc), "invalid_outcome")

    def test_count_types_are_strict(self):
        for value in (-1, 1.5, 1.0, "12", True, False, None, [], {}):
            with self.subTest(value=value):
                doc = json.loads(HISTORICAL)
                doc["measurements"]["XXX"]["000"] = value
                self.reject(encode(doc), "invalid_count", "measurements.XXX.000")

    def test_explicit_zero_accepted_but_all_zero_base_rejected(self):
        doc = json.loads(HISTORICAL)
        doc["measurements"]["XXX"]["001"] = 0
        self.assertEqual(self.post(encode(doc)).status_code, 200)
        doc["measurements"]["XXX"] = {key: 0 for key in doc["measurements"]["XXX"]}
        self.reject(encode(doc), "zero_total", "measurements.XXX")

    def test_invalid_qubits_shots_and_enum_types(self):
        cases = {
            "qubits": ([2, 4, "3", True, 3.0, None, {}], "invalid_qubits"),
            "shots": ([0, -1, "1024", True, 1024.0, None, []], "invalid_shots"),
            "endian": (["other", None, {}, []], "invalid_endian"),
            "mode": (["draw", None, {}, []], "invalid_mode"),
        }
        for field, (values, code) in cases.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    doc = json.loads(CONSTRUCTED)
                    doc["metadata"][field] = value
                    self.reject(encode(doc), code, f"metadata.{field}")

    def test_required_metadata_and_labels(self):
        for field, code in (("qubits", "invalid_qubits"), ("shots", "invalid_shots"), ("endian", "invalid_endian"), ("mode", "invalid_mode"), ("circuit_name", "identity_format")):
            with self.subTest(field=field):
                doc = json.loads(CONSTRUCTED)
                del doc["metadata"][field]
                self.reject(encode(doc), code)
        for field, raw in (("state", HISTORICAL), ("circuit_name", SIM)):
            for value in ("", "  ", None, 3):
                with self.subTest(field=field, value=value):
                    doc = json.loads(raw)
                    doc["metadata"][field] = value
                    self.reject(encode(doc), "invalid_label")

    def test_both_identity_labels_rejected_even_if_equal(self):
        doc = json.loads(SIM)
        doc["metadata"]["state"] = "ghz"
        self.reject(encode(doc), "identity_format")

    def test_mixed_base_structures_rejected(self):
        doc = json.loads(CONSTRUCTED)
        doc["measurements"]["XXX"] = doc["measurements"]["XXX"]["counts"]
        self.reject(encode(doc), "mixed_format")
        doc = json.loads(CONSTRUCTED)
        doc["measurements"]["XXX"]["000"] = 1
        self.reject(encode(doc), "mixed_format")

    def test_dates_optional_and_unknown_not_invented(self):
        for raw in (HISTORICAL, SIM):
            with self.subTest(format=raw == HISTORICAL):
                doc = json.loads(raw)
                for key in ("timestamps", "start-timestamp", "end-timestamp"):
                    doc["metadata"].pop(key, None)
                for entry in doc["measurements"].values():
                    entry.pop("timestamps", None)
                data = self.post(encode(doc)).json()
                self.assertTrue(data["valid"])
                self.assertIsNone(data["normalized"]["acquisition_interval"])

    def test_bad_dates_and_intervals_in_metadata_and_bases(self):
        invalid = [None, {}, {"start": "2026-11-27T10:00:00Z"},
                   {"start": "2026-11-27T10:00:00", "end": "2026-11-27T11:00:00Z"},
                   {"start": "2026-02-30T10:00:00Z", "end": "2026-11-27T11:00:00Z"},
                   {"start": "2026-11-27T12:00:00Z", "end": "2026-11-27T11:00:00Z"}]
        for location in ("metadata", "base"):
            for interval in invalid:
                with self.subTest(location=location, interval=interval):
                    doc = json.loads(SIM)
                    target = doc["metadata"] if location == "metadata" else doc["measurements"]["XXX"]
                    target["timestamps"] = interval
                    self.reject(encode(doc), "expected_object" if interval is None else "invalid_interval")
        historical = json.loads(HISTORICAL)
        del historical["metadata"]["end-timestamp"]
        self.reject(encode(historical), "invalid_interval", "metadata.end-timestamp")

    def test_interval_order_compares_instants_across_timezones(self):
        doc = json.loads(SIM)
        doc["metadata"]["timestamps"] = {"start": "2026-11-27T10:00:00-03:00", "end": "2026-11-27T13:01:00Z"}
        self.assertEqual(self.post(encode(doc)).status_code, 200)

    def test_mixed_date_aliases_rejected(self):
        doc = json.loads(SIM)
        doc["metadata"]["start-timestamp"] = "2026-11-27T10:00:00Z"
        self.reject(encode(doc), "mixed_format")
        doc = json.loads(HISTORICAL)
        doc["metadata"]["timestamps"] = {}
        self.reject(encode(doc), "mixed_format")

    def test_known_text_fields_are_checked(self):
        for field in ("qasm", "native"):
            for location in ("metadata", "base"):
                with self.subTest(field=field, location=location):
                    doc = json.loads(SIM)
                    target = doc["metadata"] if location == "metadata" else doc["measurements"]["XXX"]
                    target[field] = {"not": "text"}
                    self.reject(encode(doc), "invalid_text")

    def test_auxiliary_metadata_and_reported_fidelity_remain_only_data(self):
        doc = json.loads(SIM)
        doc["metadata"]["fidelity"] = 0.99
        doc["metadata"]["device"] = {"name": "declarado"}
        doc["measurements"]["XXX"]["note"] = ["extra"]
        before = copy.deepcopy(doc)
        result = validate_tomography(encode(doc), "test.json")
        self.assertEqual(result.original_document, before)
        self.assertEqual(result.normalized["original_metadata"], before["metadata"])
        self.assertEqual(result.normalized["measurements"]["XXX"]["note"], ["extra"])
        self.assertNotIn("fidelity", result.normalized)

    def test_non_json_documents_and_extra_root_fields(self):
        for raw in (b"[]", b"null", b"true", b'"text"'):
            with self.subTest(raw=raw):
                self.reject(raw, "expected_object")
        for doc in ({}, {"counts": {"000": 1024}}, {**json.loads(HISTORICAL), "extra": 1}):
            with self.subTest(root=list(doc)):
                self.reject(encode(doc), "root_fields")
        doc = json.loads(HISTORICAL)
        doc["metadata"] = []
        self.reject(encode(doc), "expected_object", "metadata")

    def test_duplicate_keys_at_root_metadata_and_counts_rejected(self):
        cases = [b'{"metadata":{},"metadata":{},"measurements":{}}',
                 b'{"metadata":{"qubits":3,"qubits":2},"measurements":{}}',
                 b'{"metadata":{},"measurements":{"XXX":{"000":1,"000":2}}}']
        for raw in cases:
            with self.subTest(raw=raw):
                self.reject(raw, "duplicate_key")

    def test_nonfinite_numbers_including_overflow_rejected_anywhere(self):
        for token in (b"NaN", b"Infinity", b"-Infinity", b"1e999"):
            with self.subTest(token=token):
                self.reject(b'{"metadata":{"extra":' + token + b'},"measurements":{}}', "nonfinite_number")

    def test_syntax_trailing_text_and_comments_rejected(self):
        for raw in (b"", b"{", HISTORICAL + b"{}", b"// comment\n" + HISTORICAL):
            with self.subTest(raw=raw[:15]):
                self.reject(raw, "invalid_json")

    def test_encoding_and_invalid_unicode_escape(self):
        self.reject(b"\xff\xfe", "invalid_encoding")
        self.reject(b'{"metadata":{"state":"\\ud800"},"measurements":{}}', "invalid_unicode")
        self.assertEqual(self.post(b"\xef\xbb\xbf" + HISTORICAL).status_code, 200)

    def test_excessive_nesting_returns_validation_error_not_crash(self):
        doc = json.loads(HISTORICAL)
        nested = "dato"
        for _ in range(63):
            nested = [nested]
        doc["metadata"]["extra"] = nested
        self.reject(encode(doc), "json_too_deep")
        doc["metadata"]["extra"] = nested[0]
        self.assertEqual(self.post(encode(doc)).status_code, 200)

    def test_file_extension(self):
        for filename in ("", "data.txt", "data.json.zip"):
            with self.subTest(filename=filename):
                response = self.post(HISTORICAL, filename)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["error"]["code"], "file_extension")
        self.assertEqual(self.post(HISTORICAL, "DATA.JSON").status_code, 200)

    def test_one_mib_boundary_in_bytes_including_utf8(self):
        doc = json.loads(HISTORICAL)
        doc["metadata"]["note"] = "á" * 100
        raw = encode(doc)
        boundary = raw + b" " * (MAX_FILE_BYTES - len(raw))
        self.assertEqual(self.post(boundary).status_code, 200)
        self.reject(boundary + b" ", "file_too_large", status=413)
        with self.assertRaises(ValidationProblem) as error:
            validate_tomography(boundary + b" ", "test.json")
        self.assertEqual(error.exception.status, 413)

    def test_original_bytes_hash_not_canonicalized(self):
        first = self.post(HISTORICAL).json()
        second = self.post(HISTORICAL + b"\n").json()
        self.assertNotEqual(first["sha256"], second["sha256"])
        self.assertEqual(first["normalized"], second["normalized"])
        self.assertFalse(first["stored"])

    def test_api_transport_and_preflight(self):
        for content_type, expected in (("application/json; charset=utf-8", 200), ("text/plain", 415), ("multipart/form-data; boundary=demo", 415)):
            with self.subTest(content_type=content_type):
                response = self.client.post("/api/tomographies/validate?filename=test.json", content=HISTORICAL, headers={"Content-Type": content_type})
                self.assertEqual(response.status_code, expected, response.text)
        compressed = self.client.post("/api/tomographies/validate?filename=test.json", content=HISTORICAL, headers={"Content-Type": "application/json", "Content-Encoding": "gzip"})
        self.assertEqual(compressed.status_code, 415)
        preflight = self.client.options("/api/tomographies/validate", headers={"Origin": "http://127.0.0.1:5173", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"})
        self.assertEqual(preflight.status_code, 200)
        self.assertEqual(preflight.headers["access-control-allow-origin"], "http://127.0.0.1:5173")
        schema = self.client.get("/openapi.json").json()
        self.assertIn("/api/tomographies/validate", schema["paths"])
        self.assertEqual(self.client.get("/api/health").status_code, 200)


class StreamingTests(unittest.IsolatedAsyncioTestCase):
    async def test_limit_stops_reading_without_content_length(self):
        reads = 0

        async def receive():
            nonlocal reads
            reads += 1
            if reads > 17:
                self.fail("Se siguió leyendo después de superar 1 MiB")
            return {"type": "http.request", "body": b"x" * 65536, "more_body": True}

        request = Request({"type": "http", "headers": []}, receive)
        with self.assertRaises(ValidationProblem) as error:
            await read_limited_file(request)
        self.assertEqual(error.exception.status, 413)
        self.assertEqual(reads, 17)

    async def test_multiple_chunks_preserve_exact_bytes(self):
        chunks = iter([SIM[:100], SIM[100:1000], SIM[1000:]])

        async def receive():
            chunk = next(chunks, b"")
            return {"type": "http.request", "body": chunk, "more_body": bool(chunk)}

        request = Request({"type": "http", "headers": []}, receive)
        self.assertEqual(await read_limited_file(request), SIM)

    async def test_interrupted_upload_is_not_validated_as_complete(self):
        async def receive():
            return {"type": "http.disconnect"}

        with self.assertRaises(ValidationProblem) as error:
            await read_limited_file(Request({"type": "http", "headers": []}, receive))
        self.assertEqual(error.exception.code, "incomplete_upload")
        self.assertEqual(error.exception.status, 400)


if __name__ == "__main__":
    unittest.main()
