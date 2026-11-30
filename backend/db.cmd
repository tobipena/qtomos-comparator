@echo off
setlocal
pushd "%~dp0"
if errorlevel 1 exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Falta el entorno Python. Segui la instalacion inicial del README.
    popd
    exit /b 1
)
".venv\Scripts\python.exe" manage_db.py %*
set "db_exit_code=%errorlevel%"
popd
exit /b %db_exit_code%
