@echo off
chcp 65001 >nul
if exist "%~dp0lab2_vault\run.py" (
    cd /d "%~dp0lab2_vault"
) else (
    cd /d "%~dp0"
)

if not exist ".venv\Scripts\python.exe" goto no_venv
if not exist ".env" copy ".env.example" ".env" >nul

echo [1/2] Applying Alembic migrations...
".venv\Scripts\alembic.exe" upgrade head
if errorlevel 1 goto migration_err

echo.
echo [2/2] Starting Vault server...
echo   - Admin UI:           http://127.0.0.1:8000/admin
echo   - GraphQL Playground: http://127.0.0.1:8000/graphql
echo   - Swagger UI (REST):  http://127.0.0.1:8000/docs
echo.
echo Press Ctrl+C to stop.
echo.

".venv\Scripts\python.exe" run.py
goto end

:no_venv
echo [ERROR] .venv not found. Run: py -3.13 -m venv .venv ^&^& .venv\Scripts\pip install -r requirements.txt
goto end

:migration_err
echo [ERROR] Alembic migration failed.

:end
echo.
pause
