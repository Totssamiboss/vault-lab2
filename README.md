# Vault — сервис управления пользователями и OAuth-клиентами (Лабораторная работа №2)

Костяк backend-сервиса **Vault** на Python: слой данных на SQLAlchemy 2.x с версионированными миграциями Alembic, базовая аутентификация по JWT (HS256), безопасное хэширование и проверка стойкости паролей (Argon2id + pepper + zxcvbn), schema-first GraphQL API на Ariadne с директивами прав доступа, журнал аудита и веб-интерфейсы администратора и пользователя.

## Основные возможности

- **REST-аутентификация (`/auth/*`):** регистрация (`POST /auth/register`), вход (`POST /auth/login`) с защитой от перечисления пользователей (`401 Invalid credentials`), профиль текущего пользователя (`GET /auth/me`).
- **Защита паролей:** оценка энтропии через `zxcvbn` (порог `score >= 3` с учётом email пользователя), минимальная длина и хэширование **Argon2id** с солью и глобальным `PASSWORD_PEPPER` из `.env`.
- **JWT (HS256):** подпись и проверка access-токенов со стандартными claims (`sub`, `iat`, `exp`, `jti`, `typ`), мгновенная блокировка доступа при деактивации пользователя.
- **Schema-first GraphQL (`/graphql/`):** SDL-схема, резолверы, единый контекст запроса (с гарантированным закрытием сессии БД) и декларативные директивы `@isAuthenticated`, `@isAdmin`.
- **Аудит событий (`audit_events`):** единый сервис записи бизнес-событий (`user.created`, `user.login.success`, `user.login.failure`, `user.disabled`, `client.created`) с блокировкой случайного логирования секретов.
- **Веб-интерфейсы:** панель администратора (`/admin/`) и личный кабинет пользователя (`/account/`) на vanilla JS + GraphQL / REST.

## Технологии и библиотеки

- **FastAPI** — асинхронный веб-фреймворк (REST `/auth/*`, `/health`, монтирование статики и GraphQL)
- **Uvicorn** — ASGI-сервер
- **Ariadne** + **graphql-core** — schema-first GraphQL API и GraphiQL Explorer
- **SQLAlchemy 2.x** — ORM в аннотированном стиле (`Mapped` / `mapped_column`)
- **Alembic** — миграции схемы БД
- **argon2-cffi** — хэширование паролей алгоритмом Argon2id
- **zxcvbn** — оценка стойкости паролей
- **python-jose** — выпуск и валидация JWT (HS256)
- **pydantic-settings** — валидация конфигурации из переменных окружения и `.env`
- **SQLite** — база данных для локальной разработки
- **pytest** + **httpx** — модульные и интеграционные тесты

## Установка

1. Клонируйте репозиторий и перейдите в директорию проекта:
   ```bash
   git clone https://github.com/Totssamiboss/vault-lab2.git lab1_vault
   cd lab1_vault
   ```
2. Создайте и активируйте виртуальное окружение (рекомендуется Python 3.13):
   ```bash
   python -m venv .venv
   # Windows (PowerShell):
   .\.venv\Scripts\Activate.ps1
   # Linux / macOS:
   source .venv/bin/activate
   ```
3. Установите зависимости:
   ```bash
   pip install -r requirements.txt
   ```

## Настройка окружения

1. Скопируйте шаблон `.env.example` в `.env`:
   ```bash
   cp .env.example .env
   ```
2. Сгенерируйте надёжные случайные строки (не менее 32 символов) для `JWT_SECRET` и `PASSWORD_PEPPER`:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
3. Пример содержимого `.env` (без реальных секретов):
   ```env
   DATABASE_URL=sqlite:///./vault.db
   JWT_SECRET=replace_with_a_long_random_string
   JWT_ALGORITHM=HS256
   ACCESS_TOKEN_TTL_MIN=60
   PASSWORD_PEPPER=replace_with_another_long_random_string
   PASSWORD_MIN_LENGTH=12
   ENVIRONMENT=development
   APP_NAME=Vault
   ```

> **Безопасность репозитория:** файлы `.env`, `*.db`, `__pycache__/`, `.venv/`, `.pytest_cache/` исключены через `.gitignore` и **никогда не попадают в Git-репозиторий**.

## Запуск

1. Примените миграции базы данных:
   ```bash
   alembic upgrade head
   ```
2. (Для доступа к админ-панели) создайте учётную запись администратора:
   ```bash
   python create_admin.py
   ```
3. Запустите сервер:
   ```bash
   python run.py
   ```
4. Доступные адреса после запуска:
   - Админ-панель: `http://127.0.0.1:8000/admin/`
   - Личный кабинет (регистрация / вход / профиль): `http://127.0.0.1:8000/account/`
   - GraphQL Playground (GraphiQL): `http://127.0.0.1:8000/graphql/`
   - Swagger UI (REST API): `http://127.0.0.1:8000/docs`
   - Healthcheck: `http://127.0.0.1:8000/health`

## Тестирование

Для тестов автоматически создаётся изолированная временная база SQLite (основная `vault.db` не затрагивается):

```bash
pytest -v
```

## Структура проекта

```text
lab1_vault/
├── .gitignore          # Исключения для Git (.env, *.db, .venv, кэш)
├── .env.example        # Шаблон переменных окружения без реальных секретов
├── README.md           # Документация проекта
├── requirements.txt    # Зафиксированные зависимости Python
├── pytest.ini          # Настройки запуска pytest
├── alembic.ini         # Конфигурация Alembic
├── alembic/            # Среда и версионированные миграции БД
│   └── versions/       # Скрипты миграций (Initial tables и др.)
├── app/
│   ├── main.py         # Инициализация FastAPI, роутеры, /graphql, /admin, /account
│   ├── config.py       # Настройки приложения (pydantic-settings)
│   ├── db/             # DeclarativeBase, engine, SessionLocal, зависимость get_db
│   ├── models/         # ORM-модели SQLAlchemy 2.x (User, OAuthClient, AuditEvent)
│   ├── core/           # Хэширование Argon2id/zxcvbn, JWT (HS256), зависимости доступа
│   ├── auth/           # REST-эндпоинты /auth/*, Pydantic-схемы и общая бизнес-логика
│   ├── graphql/        # SDL-схема, резолверы, контекст запроса и директивы Ariadne
│   ├── audit/          # Константы событий и сервис записи в таблицу audit_events
│   └── static/         # SPA админ-панели (/admin/) и личного кабинета (/account/)
├── tests/              # Тесты политики паролей, REST auth-флоу и GraphQL
├── create_admin.py     # CLI-утилита создания или повышения администратора
└── run.py              # Точка запуска Uvicorn в режиме разработки
```

## Примеры работы с API

### REST (`/auth/*`)
- `POST /auth/register` — регистрация нового пользователя (`{"email", "password"}`) → возвращает `{"access_token", "token_type": "bearer"}`.
- `POST /auth/login` — вход по логину/паролю → возвращает JWT или `401 Invalid credentials`.
- `GET /auth/me` — получение данных текущего пользователя (заголовок `Authorization: Bearer <token>`).

### GraphQL (`/graphql/`)

Запрос профиля текущего пользователя (требуется заголовок `Authorization: Bearer <access_token>`):

```graphql
query {
  me {
    id
    email
    isActive
    isAdmin
  }
}
```

Ожидаемый ответ:

```json
{
  "data": {
    "me": {
      "id": "1",
      "email": "user@example.com",
      "isActive": true,
      "isAdmin": false
    }
  }
}
```
