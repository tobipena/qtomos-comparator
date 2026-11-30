from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api.validation import router as validation_router
from .domain.errors import ValidationProblem
from .db.connection import DatabaseUnavailable
from .api.executions import router as executions_router
from .api.health import router as health_router
from .core.config import CORS_ORIGINS, VERSION

app = FastAPI(title="API de tomografía cuántica", version=VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.middleware("http")
async def prevent_private_caching(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/executions"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(DatabaseUnavailable)
async def database_unavailable(_request, _error):
    return JSONResponse(status_code=503, content={"detail": {
        "code": "database_unavailable", "message": "La base de datos no está disponible. Verificá su inicio y las migraciones."
    }})


@app.exception_handler(ValidationProblem)
async def validation_error(_request, error: ValidationProblem):
    return JSONResponse(
        status_code=error.status,
        content={"valid": False, "stored": False, "error": error.as_dict()},
    )


app.include_router(validation_router)
app.include_router(executions_router)
app.include_router(health_router)
