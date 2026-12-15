@echo off
setlocal
cd /d "%~dp0"
docker compose down
if errorlevel 1 (
    echo No se pudieron detener los servicios. Revisa Docker Desktop.
    pause
    exit /b 1
)
echo Servicios detenidos. Los volumenes de datos se conservan.
pause
