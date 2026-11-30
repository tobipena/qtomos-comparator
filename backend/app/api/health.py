"""Estado del proceso API; no comprueba PostgreSQL."""
from typing import Literal
from fastapi import APIRouter
from pydantic import BaseModel
from app.core.config import VERSION

router = APIRouter()


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str


@router.get("/api/health", response_model=HealthResponse, tags=["Estado"])
def health() -> HealthResponse:
    """Comprueba que la API responde; no prueba base de datos ni cálculo científico."""
    return HealthResponse(status="ok", service="tomografia-api", version=VERSION)
