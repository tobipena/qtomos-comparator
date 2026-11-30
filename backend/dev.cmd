@echo off
setlocal
pushd "%~dp0"
if errorlevel 1 exit /b 1

if not exist ".venv\Scripts\python.exe" (
    echo Falta el entorno Python. Segui la instalacion inicial del README.
    popd
    exit /b 1
)
if not exist ".env" (
    echo Falta .env. Copia .env.example a .env antes de iniciar.
    popd
    exit /b 1
)

".venv\Scripts\python.exe" -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --env-file .env
set "server_exit_code=%errorlevel%"
popd
exit /b %server_exit_code%
