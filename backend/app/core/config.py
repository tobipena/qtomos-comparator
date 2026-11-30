"""Configuración general del servidor."""
import os

VERSION = "0.1.0"

# Son direcciones del frontend, no de la API. CORS no sustituye autenticación.
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173"
    ).split(",")
    if origin.strip()
]
