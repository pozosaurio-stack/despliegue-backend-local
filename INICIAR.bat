@echo off
setlocal
cd /d "%~dp0"
echo [1/3] Revisando Docker y la configuracion...
docker info >nul 2>&1
if errorlevel 1 goto sin_motor
docker compose version
if errorlevel 1 goto sin_compose
if not exist ".env" copy ".env.example" ".env" >nul
docker compose config --quiet
if errorlevel 1 goto error
echo [2/3] Construyendo la imagen e iniciando los tres servicios...
echo El primer inicio requiere internet y puede tardar varios minutos.
docker compose up --build -d --wait --wait-timeout 240
if errorlevel 1 goto diagnostico
docker compose ps
echo [3/3] Ejecutando pruebas sobre un producto temporal...
docker compose exec -T backend python /pruebas/verificar.py
if errorlevel 1 goto diagnostico
echo.
for /f "delims=" %%A in ('docker compose port backend 8000') do (
    echo Inventario: http://%%A/
    echo API: http://%%A/docs
    start "" "http://%%A/"
)
for /f "delims=" %%A in ('docker compose port pgadmin 8080') do echo pgAdmin: http://%%A/
echo Consulta los accesos de demostracion en .env o en docs\Informe.md.
echo Puedes cerrar esta ventana. Los servicios permanecen activos.
pause
exit /b 0
:sin_motor
echo Abre Docker Desktop con contenedores Linux. Espera que termine de iniciar.
goto error
:sin_compose
echo Instala una version reciente de Docker Desktop que incluya Docker Compose.
goto error
:diagnostico
docker compose ps -a
docker compose logs --tail 20
:error
echo No se completo el inicio. Revisa el mensaje anterior y el docs\Informe.md.
pause
exit /b 1
