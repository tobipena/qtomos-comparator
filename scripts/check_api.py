"""Prueba HTTP de la API local iniciada. No requiere librerías externas."""
import json
import sys
from urllib.request import Request, urlopen


def check(base_url: str) -> dict:
    expected = {"status": "ok", "service": "tomografia-api", "version": "0.1.0"}
    allowed = "http://127.0.0.1:5173"
    with urlopen(Request(f"{base_url}/api/health", headers={"Origin": allowed}), timeout=10) as response:
        assert response.status == 200
        assert "application/json" in response.headers.get("Content-Type", "")
        payload = json.load(response)
        assert payload == expected, payload
        assert response.headers.get("Access-Control-Allow-Origin") == allowed
    with urlopen(Request(f"{base_url}/api/health", headers={"Origin": "https://untrusted.example"}), timeout=10) as response:
        assert response.headers.get("Access-Control-Allow-Origin") is None
    with urlopen(f"{base_url}/openapi.json", timeout=10) as response:
        schema = json.load(response)
        assert "/api/health" in schema["paths"]
        assert schema["info"]["version"] == payload["version"]
    return {"api_url": base_url, "health": payload, "http_json": "passed", "cors_allowed": "passed", "cors_other_origin": "passed", "openapi": "passed"}


if __name__ == "__main__":
    print(json.dumps(check(sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8000"), indent=2))
