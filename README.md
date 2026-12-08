# Vault — Лабораторная работа №2

Костяк backend-сервиса управления пользователями и OAuth-клиентами **Vault** на Python с базовой JWT-аутентификацией, GraphQL API, аудитом событий и минимальной админ-панелью.

## Стек технологий

- **FastAPI** — асинхронный веб-фреймворк (REST-эндпоинты `/auth/*` и статика `/admin`)
- **Uvicorn** — ASGI-сервер
- **Ariadne** + **graphql-core** — schema-first GraphQL API (`/graphql`)
- **SQLAlchemy 2.x** — ORM в аннотированном стиле (`Mapped` / `mapped_column`)
- **Alembic** — версионированные миграции базы данных
- **Argon2id** (`argon2-cffi`) + **pepper** + **zxcvbn** — хэширование и проверка стойкости паролей
- **python-jose** — выпуск и проверка JWT (HS256)
- **pydantic-settings** — загрузка и валидация конфигурации из `.env`
- **pytest** + **httpx** — модульные и интеграционные тесты

## Установка

1. Перейдите в директорию проекта:
   ```bash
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
2. Задайте собственные длинные случайные строки для `JWT_SECRET` и `PASSWORD_PEPPER` в файле `.env`.

> **Важно:** файлы `.env` и `*.db` добавлены в `.gitignore` и никогда не попадают в Git-репозиторий.

## Запуск

1. Примените миграции базы данных:
   ```bash
   alembic upgrade head
   ```
2. (Опционально) Создайте администратора для входа в `/admin`:
   ```bash
   python create_admin.py
   ```
3. Запустите сервер разработки:
   ```bash
   python run.py
   ```
4. Откройте в браузере:
   - Админ-панель: `http://127.0.0.1:8000/admin/`
   - Личный кабинет (регистрация / профиль): `http://127.0.0.1:8000/account/`
   - GraphQL Playground: `http://127.0.0.1:8000/graphql/`
   - Swagger UI (REST `/auth/*`): `http://127.0.0.1:8000/docs`

## Тестирование

```bash
pytest
```

## Структура проекта

```text
lab1_vault/
├── .gitignore          # Исключения для Git (.env, *.db, .venv, кэш)
├── .env.example        # Пример конфигурации без реальных секретов
├── README.md           # Документация проекта
├── requirements.txt    # Зафиксированные зависимости Python
├── alembic.ini         # Конфигурация Alembic
├── alembic/            # Скрипты и версии миграций БД
├── app/
│   ├── main.py         # Точка входа FastAPI, роутеры, /graphql, /admin
│   ├── config.py       # Настройки приложения (pydantic-settings)
│   ├── db/             # DeclarativeBase, engine, SessionLocal, get_db
│   ├── models/         # SQLAlchemy-модели (User, OAuthClient, AuditEvent)
│   ├── core/           # Argon2id/zxcvbn, JWT (HS256), зависимости доступа
│   ├── auth/           # REST-роутер /auth/* и общая бизнес-логика
│   ├── graphql/        # SDL-схема, резолверы, контекст и директивы Ariadne
│   ├── audit/          # Константы событий и запись в таблицу audit_events
│   └── static/         # SPA администратора (/admin/) и личный кабинет (/account/)
├── tests/              # Автотесты pytest
├── create_admin.py     # Утилита создания/повышения администратора
└── run.py              # Скрипт запуска Uvicorn
```

## Пример GraphQL-запроса

Запрос текущего пользователя (требуется заголовок `Authorization: Bearer <access_token>`):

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
