@echo off
setlocal
cd /d "%~dp0"
echo Construyendo la referencia de una etapa...
docker build -f Dockerfile.simple -t inventario-backend:simple .
if errorlevel 1 goto error
echo Construyendo la version de dos etapas...
docker compose build backend
if errorlevel 1 goto error
echo.
docker image ls inventario-backend
for /f %%S in ('docker image inspect inventario-backend:simple --format "{{.Size}}"') do set "SIMPLE=%%S"
for /f %%M in ('docker image inspect inventario-backend:local --format "{{.Size}}"') do set "MULTI=%%M"
if not defined SIMPLE goto error
if not defined MULTI goto error
powershell.exe -NoProfile -Command "$s=[double]$env:SIMPLE; $m=[double]$env:MULTI; 'Una etapa = {0:N2} MiB   Dos etapas = {1:N2} MiB   Reduccion = {2:N2} %%' -f ($s/1MB),($m/1MB),(100*($s-$m)/$s)"
if errorlevel 1 goto error
pause
exit /b 0
:error
echo No se completo la comparacion. Revisa Docker Desktop y la conexion.
pause
exit /b 1
