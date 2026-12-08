@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Виртуальное окружение .venv не найдено.
    echo Создайте его: py -3.13 -m venv .venv ^&^& .\.venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo [INFO] Создан файл .env из .env.example
)

echo [1/2] Применение миграций Alembic...
".venv\Scripts\alembic.exe" upgrade head
if errorlevel 1 (
    echo [ERROR] Ошибка при применении миграций.
    pause
    exit /b 1
)

echo.
echo [2/2] Запуск сервера Vault...
echo   - Админ-панель:       http://127.0.0.1:8000/admin
echo   - GraphQL Playground: http://127.0.0.1:8000/graphql
echo   - Swagger UI (REST):  http://127.0.0.1:8000/docs
echo.
echo Для остановки нажмите Ctrl+C.
echo.

".venv\Scripts\python.exe" run.py
echo.
pause
