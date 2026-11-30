"""Contrato de entrada 0.2. No accede a red, disco, SDK ni base de datos."""
from datetime import datetime
from itertools import product
import json
import math
from typing import Any

from .errors import ValidationProblem
from .models import ValidatedTomography

MAX_FILE_BYTES = 1_048_576
MAX_JSON_DEPTH = 64
BASES = tuple("".join(letters) for letters in product("XYZ", repeat=3))
OUTCOMES = tuple(f"{value:03b}" for value in range(8))


def validate_filename(filename: str) -> None:
    if not filename or not filename.lower().endswith(".json"):
        raise ValidationProblem("file_extension", "filename", "El archivo debe tener extensión .json.")


def size_problem() -> ValidationProblem:
    return ValidationProblem("file_too_large", "$", "El archivo supera 1 MiB (1.048.576 bytes).", 413)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            # El decodificador todavía no conoce el camino del objeto contenedor.
            raise ValidationProblem("duplicate_key", "$", f"Clave repetida: {key}.")
        result[key] = value
    return result


def _nonfinite(value: str) -> None:
    raise ValidationProblem("nonfinite_number", "$", f"Número no admitido en JSON: {value}.")


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        _nonfinite(value)
    return number


def _check_json_values(document: Any) -> None:
    # JSON permite escapes; un surrogate aislado no es texto Unicode válido.
    pending = [(document, 1)]
    while pending:
        value, depth = pending.pop()
        if isinstance(value, (dict, list)) and depth > MAX_JSON_DEPTH:
            raise ValidationProblem("json_too_deep", "$", "El JSON supera 64 niveles de objetos o listas anidados.")
        if isinstance(value, dict):
            pending.extend((child, depth + 1) for child in value.keys())
            pending.extend((child, depth + 1) for child in value.values())
        elif isinstance(value, list):
            pending.extend((child, depth + 1) for child in value)
        elif isinstance(value, str):
            try:
                value.encode("utf-8")
            except UnicodeEncodeError:
                raise ValidationProblem("invalid_unicode", "$", "Hay un escape Unicode inválido en el JSON.") from None


def _object(value: Any, path: str) -> dict:
    if not isinstance(value, dict):
        raise ValidationProblem("expected_object", path, f"{path} debe ser un objeto JSON.")
    return value


def _interval(value: Any, path: str, start_key: str = "start", end_key: str = "end") -> dict:
    value = _object(value, path)
    parsed = {}
    for key in (start_key, end_key):
        date = value.get(key)
        try:
            if not isinstance(date, str) or "T" not in date.upper():
                raise ValueError
            parsed[key] = datetime.fromisoformat(date.replace("z", "Z"))
            if parsed[key].utcoffset() is None:
                raise ValueError
        except (ValueError, OverflowError):
            raise ValidationProblem("invalid_interval", f"{path}.{key}", "Se requieren inicio y fin ISO 8601 con zona horaria.") from None
    if parsed[end_key] < parsed[start_key]:
        raise ValidationProblem("invalid_interval", path, "El fin del intervalo es anterior al inicio.")
    return {"start": value[start_key], "end": value[end_key]}


def _known_fields(data: dict, path: str, layout: str) -> dict | None:
    for field in ("qasm", "native"):
        if field in data and not isinstance(data[field], str):
            raise ValidationProblem("invalid_text", f"{path}.{field}", f"{field} debe ser texto; no se ejecutará su contenido.")
    legacy_dates = "start-timestamp" in data or "end-timestamp" in data
    if (layout == "historical" and "timestamps" in data) or (layout == "current" and legacy_dates):
        raise ValidationProblem("mixed_format", path, "El archivo mezcla convenciones de fechas históricas y actuales.")
    if "timestamps" in data:
        return _interval(data["timestamps"], f"{path}.timestamps")
    if legacy_dates:
        return _interval(data, path, "start-timestamp", "end-timestamp")
    return None


def validate_tomography(raw: bytes, filename: str) -> ValidatedTomography:
    validate_filename(filename)
    if len(raw) > MAX_FILE_BYTES:
        raise size_problem()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValidationProblem("invalid_encoding", "$", "El archivo debe estar codificado en UTF-8.") from None
    try:
        document = json.loads(text, object_pairs_hook=_unique_object, parse_constant=_nonfinite, parse_float=_finite_float)
    except json.JSONDecodeError as error:
        raise ValidationProblem("invalid_json", "$", f"JSON inválido en línea {error.lineno}, columna {error.colno}.") from None
    except (ValueError, RecursionError):
        raise ValidationProblem("invalid_json", "$", "JSON inválido: número o anidamiento excesivo.") from None
    _check_json_values(document)
    document = _object(document, "$")
    if set(document) != {"metadata", "measurements"}:
        raise ValidationProblem("root_fields", "$", "La raíz debe contener únicamente metadata y measurements.")
    metadata = _object(document["metadata"], "metadata")
    measurements = _object(document["measurements"], "measurements")

    if ("state" in metadata) == ("circuit_name" in metadata):
        raise ValidationProblem("identity_format", "metadata", "Debe existir solo state (histórico) o circuit_name (actual), sin mezclar ambos.")
    layout = "historical" if "state" in metadata else "current"
    label_field = "state" if layout == "historical" else "circuit_name"
    label = metadata[label_field]
    if not isinstance(label, str) or not label.strip():
        raise ValidationProblem("invalid_label", f"metadata.{label_field}", "La etiqueta del circuito debe ser texto no vacío.")
    if type(metadata.get("qubits")) is not int or metadata["qubits"] != 3:
        raise ValidationProblem("invalid_qubits", "metadata.qubits", "Se requieren tomografías de tres qubits (entero 3).")
    shots = metadata.get("shots")
    if type(shots) is not int or shots <= 0:
        raise ValidationProblem("invalid_shots", "metadata.shots", "shots debe ser un entero positivo.")
    if metadata.get("endian") not in ("big", "little"):
        raise ValidationProblem("invalid_endian", "metadata.endian", "endian debe ser big o little.")
    mode = metadata.get("mode")
    if (layout == "current" or "mode" in metadata) and mode not in ("sim", "qpu"):
        raise ValidationProblem("invalid_mode", "metadata.mode", "El modo debe ser sim o qpu; draw no es una tomografía.")
    interval = _known_fields(metadata, "metadata", layout)

    missing_bases = sorted(set(BASES) - set(measurements))
    extra_bases = sorted(set(measurements) - set(BASES))
    if missing_bases:
        base = missing_bases[0]
        raise ValidationProblem("missing_base", f"measurements.{base}", f"Falta la base {base}; se requieren las 27 bases.")
    if extra_bases:
        base = extra_bases[0]
        raise ValidationProblem("invalid_base", f"measurements.{base}", f"Base no admitida: {base}.")

    normalized_bases, expanded, totals = {}, {}, {}
    for base in BASES:
        path = f"measurements.{base}"
        entry = _object(measurements[base], path)
        if not entry:
            raise ValidationProblem("empty_base", path, f"La base {base} está vacía.")
        if (layout == "current") != ("counts" in entry):
            raise ValidationProblem("mixed_format", path, "El archivo mezcla bases directas y bases con counts.")
        if layout == "current" and set(entry).intersection(OUTCOMES):
            raise ValidationProblem("mixed_format", path, "Una base no puede mezclar counts y resultados directos.")
        counts_path = f"{path}.counts" if layout == "current" else path
        counts = _object(entry["counts"], counts_path) if layout == "current" else entry
        if not counts:
            raise ValidationProblem("empty_base", counts_path, f"La base {base} está vacía.")
        extra = sorted(set(counts) - set(OUTCOMES))
        if extra:
            raise ValidationProblem("invalid_outcome", f"{counts_path}.{extra[0]}", f"Resultado no admitido en {base}: {extra[0]}.")
        missing = sorted(set(OUTCOMES) - set(counts))
        if missing and not (layout == "current" and mode == "sim"):
            raise ValidationProblem("missing_outcome", f"{counts_path}.{missing[0]}", f"Falta el resultado {missing[0]} en {base}; este formato requiere ocho resultados explícitos.")
        for outcome, count in counts.items():
            if type(count) is not int or count < 0:
                raise ValidationProblem("invalid_count", f"{counts_path}.{outcome}", f"Valor inválido en {base}/{outcome}: debe ser un entero no negativo, no booleano ni decimal.")
        totals[base] = sum(counts.values())
        if totals[base] == 0:
            raise ValidationProblem("zero_total", counts_path, f"La base {base} no contiene valores positivos.")
        if missing:
            expanded[base] = missing
        auxiliary = {}
        if layout == "current":
            _known_fields(entry, path, layout)
            auxiliary = {key: value for key, value in entry.items() if key != "counts"}
        normalized_bases[base] = {**auxiliary, "counts": {key: counts.get(key, 0) for key in OUTCOMES}}

    # Si una base usa omisiones, el documento entero debe cumplir el perfil sim.
    warnings = []
    for base, total in totals.items():
        if total != shots:
            path = f"measurements.{base}" + (".counts" if layout == "current" else "")
            if expanded:
                raise ValidationProblem("sparse_shots_mismatch", path, f"El perfil sim compacto exige suma igual a shots en cada base: {base} suma {total}, shots={shots}.")
            warnings.append({"code": "shots_mismatch", "path": path, "message": f"{base} suma {total}, distinto de shots={shots}. Se conserva sin reescalar; interpretación pendiente."})

    normalized = {
        "circuit_label": label,
        "qubits": 3,
        "shots": shots,
        "endian": metadata["endian"],
        "mode": mode,
        "acquisition_interval": interval,
        "original_metadata": metadata,
        "measurements": normalized_bases,
    }
    return ValidatedTomography(raw, document, normalized, expanded, warnings)
