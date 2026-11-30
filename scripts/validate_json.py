"""Envía un archivo real a la API local, sin modificar sus bytes ni guardarlo."""
import argparse
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="Ruta del archivo JSON")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    try:
        raw = args.file.read_bytes()
    except OSError as error:
        print(f"No se pudo leer el archivo: {error}")
        return 1
    url = args.api_url.rstrip("/") + "/api/tomographies/validate?" + urlencode({"filename": args.file.name})
    request = Request(url, data=raw, headers={"Content-Type": "application/octet-stream"}, method="POST")
    try:
        with urlopen(request, timeout=15) as response:
            result = json.load(response)
            # Mostrar un resumen; la API devuelve además las 27 bases normalizadas.
            summary = {key: value for key, value in result.items() if key != "normalized"}
            summary["bases"] = len(result["normalized"]["measurements"])
            print(json.dumps(summary, ensure_ascii=False, indent=2))
            return 0
    except HTTPError as error:
        print(f"HTTP {error.code}")
        print(error.read().decode("utf-8", errors="replace"))
        return 1
    except (URLError, TimeoutError):
        print("No se pudo consultar la API. Iniciala con backend/dev.cmd y verificá su dirección.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
