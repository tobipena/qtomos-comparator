"""Acceso compartido del piloto. Las cuentas individuales se incorporan en E07."""
import os
import secrets
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False, scheme_name="Acceso del piloto")


def require_pilot(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    expected = os.getenv("PILOT_ACCESS_TOKEN", "")
    if len(expected) < 32:
        raise HTTPException(503, detail={"code": "pilot_not_configured", "message": "Falta configurar el acceso del piloto en el backend."})
    if credentials is None or not secrets.compare_digest(credentials.credentials.encode(), expected.encode()):
        raise HTTPException(401, detail={"code": "unauthorized", "message": "Ingresá una credencial válida del piloto."}, headers={"WWW-Authenticate": "Bearer"})
