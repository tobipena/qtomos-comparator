"""Datos producidos por la validación de una tomografía."""
from dataclasses import dataclass
from hashlib import sha256


@dataclass
class ValidatedTomography:
    # Los originales se conservan en memoria sin reserializar ni modificar.
    # El repositorio puede persistirlos; validar por sí solo no guarda una ejecución.
    original_bytes: bytes
    original_document: dict
    normalized: dict
    expanded_zeros: dict[str, list[str]]
    warnings: list[dict]

    def response(self) -> dict:
        return {
            "valid": True,
            "stored": False,
            "byte_size": len(self.original_bytes),
            "sha256": sha256(self.original_bytes).hexdigest(),
            "expanded_zeros": self.expanded_zeros,
            "warnings": self.warnings,
            "normalized": self.normalized,
        }


