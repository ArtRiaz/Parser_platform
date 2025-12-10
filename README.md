# 🚀 Proforma Parser

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-green.svg)](https://fastapi.tiangolo.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

Интеллектуальная система парсинга проформ с AI-распознаванием полей, автоматической валидацией и интеграцией с внешними сервисами.

---

## 📋 Содержание

- [Обзор](#-обзор)
- [Архитектура](#-архитектура)
- [Основные возможности](#-основные-возможности)
- [Требования](#-требования)
- [Быстрый старт](#-быстрый-старт)
- [Установка](#-установка)
  - [Development](#development)
  - [Production](#production)
  - [Локальная разработка](#локальная-разработка-без-docker)
- [Конфигурация](#-конфигурация)
- [Использование](#-использование)
- [API Документация](#-api-документация)
- [Тестирование](#-тестирование)
- [Мониторинг](#-мониторинг)
- [Makefile команды](#-makefile-команды)
- [Структура проекта](#-структура-проекта)
- [Troubleshooting](#-troubleshooting)
- [Contributing](#-contributing)
- [License](#-license)

---

## 🎯 Обзор

**Proforma Parser** — это production-ready система для автоматической обработки проформ (Excel файлов) с использованием AI для распознавания полей, валидации данных и интеграции с внешними сервисами.

### Что делает система:

1. **📥 Принимает Excel файлы** через REST API
2. **🤖 AI-распознавание полей** с помощью Claude (Anthropic)
3. **✅ Валидация данных** (бизнес-правила, форматы, обязательные поля)
4. **🔍 Проверка контрагентов** через YouControl API
5. **📊 Нормализация данных** через Teus Space API
6. **🚚 Создание рейсов** в системе Teus Space
7. **📧 Уведомления** (Email, Slack, Webhooks)
8. **📈 Мониторинг** (Prometheus, Grafana)

---

## 🏗️ Архитектура
```
┌─────────────────┐
│   FastAPI API   │ ← REST API endpoints
└────────┬────────┘
         │
         ├─→ Excel Parser → AI Field Recognition (Claude)
         │                      │
         ├─→ Business Rules     │
         │   Validator          │
         │                      ↓
         ├─→ YouControl API  ← Contractor Verification
         │                      │
         ├─→ Teus Space API  ← Data Normalization & Trip Creation
         │                      │
         └─→ Celery Worker   ← Async Processing
                  │
                  ├─→ PostgreSQL (Data Storage)
                  ├─→ Redis (Cache & Queue)
                  └─→ Notifications (Email/Slack)

         Monitoring Stack:
         ├─→ Prometheus (Metrics)
         └─→ Grafana (Dashboards)
```

### Технологический стек:

**Backend:**
- Python 3.11+
- FastAPI (Web framework)
- SQLAlchemy 2.0 (ORM)
- Pydantic v2 (Data validation)
- Alembic (Migrations)

**AI & Processing:**
- Anthropic Claude (AI field recognition)
- OpenPyXL, Pandas (Excel parsing)
- RapidFuzz (Fuzzy matching)

**Async & Tasks:**
- Celery (Task queue)
- Redis (Broker & Cache)

**Database:**
- PostgreSQL 16 (Primary database)

**External APIs:**
- Teus Space API
- YouControl API

**Monitoring:**
- Prometheus (Metrics)
- Grafana (Visualization)
- Sentry (Error tracking)

**Infrastructure:**
- Docker & Docker Compose
- Nginx (Reverse proxy)
- Gunicorn + Uvicorn (ASGI server)

---

##  Основные возможности

###  Core Features

-  **AI-powered Field Recognition** - автоматическое распознавание полей с помощью Claude
-  **Flexible Field Mapping** - поддержка различных шаблонов проформ
-  **Multi-stage Validation** - бизнес-правила, форматы, обязательные поля
-  **Contractor Verification** - интеграция с YouControl для проверки контрагентов
-  **Data Normalization** - автоматическая нормализация через Teus Space API
-  **Async Processing** - обработка в фоне с помощью Celery
-  **Real-time Monitoring** - Prometheus + Grafana dashboards
-  **Comprehensive Testing** - 20+ unit и integration тестов
-  **Production Ready** - Docker, health checks, graceful shutdown

###  Business Features

-  Upload & Parse Excel proformas
-  AI field extraction with confidence scores
-  Business rules validation
-  Automatic trip creation in Teus Space
-  Email & Slack notifications
-  Processing analytics & reports
-  Alert management system
-  Field mapping templates

---

##  Требования

### Системные требования:

- **OS:** Linux, macOS, Windows (с WSL2 для Docker)
- **RAM:** минимум 4GB (рекомендуется 8GB+)
- **Disk:** минимум 10GB свободного места

### Программное обеспечение:

**Основное:**
- Python 3.11+
- Docker 24.0+
- Docker Compose 2.20+

**Опционально (для локальной разработки без Docker):**
- PostgreSQL 16+
- Redis 7+
- Make

### API Keys (требуются для работы):

- **Anthropic API Key** - для AI field recognition ([получить здесь](https://console.anthropic.com/))
- **Teus Space API Key** - для интеграции с Teus Space
- **YouControl API Key** - для проверки контрагентов

---

##  Быстрый старт

### Docker (рекомендуется)
```bash
# 1. Клонировать репозиторий
git clone https://github.com/your-org/proforma-parser.git
cd proforma-parser

# 2. Скопировать и настроить .env
cp .env.example .env
# Отредактировать .env - добавить API keys

# 3. Сгенерировать SECRET_KEY
make gen-secret
# Скопировать результат в .env

# 4. Запустить все сервисы
make up

# 5. Инициализировать базу данных
make db-init

# 6. Открыть в браузере
# API: http://localhost:8000
# Docs: http://localhost:8000/api/docs
# Grafana: http://localhost:3000 (admin/admin)
# Flower: http://localhost:5555
```

### Локальная разработка
```bash
# 1. Установить зависимости
make dev-install

# 2. Запустить PostgreSQL и Redis через Docker
make local-up

# 3. Применить миграции
make db-upgrade

# 4. Запустить API
make run-api

# В отдельных терминалах:
make run-celery
make run-beat
make run-flower
```

---

## 🔧 Установка

### Development

#### 1. Клонирование и настройка
```bash
# Клонировать репозиторий
git clone https://github.com/your-org/proforma-parser.git
cd proforma-parser

# Полная настройка проекта (создаст .env, установит зависимости)
make setup
```

#### 2. Конфигурация .env
```bash
# Скопировать пример
cp .env.example .env

# Отредактировать .env
nano .env

# Минимально необходимые переменные:
# - SECRET_KEY (сгенерировать: make gen-secret)
# - ANTHROPIC_API_KEY
# - TEUS_SPACE_API_KEY
# - YOUCONTROL_API_KEY
```

#### 3. Запуск через Docker
```bash
# Запустить все сервисы
make up

# Проверить статус
make ps

# Инициализировать базу данных
make db-init

# Посмотреть логи
make logs
```

#### 4. Проверка работы
```bash
# Health check
curl http://localhost:8000/health

# API docs
open http://localhost:8000/api/docs

# Grafana
open http://localhost:3000
# Login: admin / admin

# Flower (Celery monitoring)
open http://localhost:5555
```

### Production

#### 1. Подготовка окружения
```bash
# Создать production .env
cp .env.example .env.prod

# Настроить production переменные
nano .env.prod

# Важно изменить:
# - ENVIRONMENT=production
# - DEBUG=false
# - Strong SECRET_KEY
# - Production database URL
# - Production API keys
```

#### 2. Build и Deploy
```bash
# Build production images
make rebuild-prod

# Запустить production stack
make up-prod

# Применить миграции
make db-upgrade-prod

# Проверить статус
docker-compose -f docker-compose.prod.yml ps
```

#### 3. SSL и Nginx (опционально)
```bash
# Настроить SSL сертификаты
mkdir -p nginx/ssl
# Поместить сертификаты в nginx/ssl/

# Обновить nginx/nginx.conf
# Перезапустить nginx
docker-compose -f docker-compose.prod.yml restart nginx
```

### Локальная разработка (без Docker)

Для разработки без Docker (быстрее hot reload):

#### 1. Установка зависимостей
```bash
# Создать виртуальное окружение
python3.11 -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# Установить зависимости
make dev-install

# Установить pre-commit hooks
pre-commit install
```

#### 2. Запуск сервисов
```bash
# Запустить только PostgreSQL и Redis через Docker
make local-up

# Применить миграции
make db-upgrade

# Инициализировать данные
python scripts/init_db.py
```

#### 3. Запуск приложения
```bash
# Terminal 1: API
make run-api

# Terminal 2: Celery Worker
make run-celery

# Terminal 3: Celery Beat
make run-beat

# Terminal 4: Flower (опционально)
make run-flower
```

#### 4. Остановка
```bash
# Остановить PostgreSQL и Redis
make local-down
```

---

## ⚙️ Конфигурация

### Environment Variables

Все настройки хранятся в `.env` файле:

#### Application
```bash
APP_NAME=proforma-parser
ENVIRONMENT=development  # development, staging, production
DEBUG=true
LOG_LEVEL=INFO
PROJECT_NAME="Proforma Parser"
```

#### Server
```bash
HOST=0.0.0.0
PORT=8000
API_V1_PREFIX=/api/v1
WORKERS=4
```

#### Security
```bash
SECRET_KEY=your-secret-key-min-32-chars
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
CORS_ORIGINS=["http://localhost:3000","http://localhost:8000"]
```

#### Database
```bash
# Async URL for application
DATABASE_URL=postgresql+asyncpg://proforma_user:proforma_pass@localhost:5432/proforma_db

# Pool settings
DATABASE_POOL_SIZE=10
DATABASE_MAX_OVERFLOW=20
```

#### Redis
```bash
REDIS_URL=redis://localhost:6379/0
REDIS_CACHE_TTL=3600
```

#### Celery
```bash
CELERY_BROKER_URL=redis://localhost:6379/1
CELERY_RESULT_BACKEND=redis://localhost:6379/2
```

#### AI / Anthropic
```bash
ANTHROPIC_API_KEY=sk-ant-your-key
ANTHROPIC_MODEL=claude-sonnet-4-20250514
AI_MAX_RETRIES=3
AI_TIMEOUT=60
```

#### External APIs
```bash
# Teus Space
TEUS_SPACE_API_URL=https://api.teus.space
TEUS_SPACE_API_KEY=your-teus-key
TEUS_SPACE_TIMEOUT=30

# YouControl
YOUCONTROL_API_URL=https://api.youcontrol.com.ua
YOUCONTROL_API_KEY=your-youcontrol-key
YOUCONTROL_TIMEOUT=30
```

#### File Storage
```bash
UPLOAD_DIR=./uploads
MAX_UPLOAD_SIZE=10485760  # 10MB
ALLOWED_EXTENSIONS=[".xlsx",".xls"]

# S3 (optional)
S3_ENABLED=false
S3_ENDPOINT=
S3_BUCKET=
S3_ACCESS_KEY=
S3_SECRET_KEY=
```

#### Notifications
```bash
# Email
NOTIFICATION_EMAIL_ENABLED=false
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
NOTIFICATION_FROM_EMAIL=noreply@example.com

# Slack
NOTIFICATION_SLACK_ENABLED=false
SLACK_WEBHOOK_URL=
```

#### Monitoring
```bash
SENTRY_DSN=
PROMETHEUS_ENABLED=true
PROMETHEUS_PORT=9090
```

---

##  Использование

### API Endpoints

#### Upload Proforma
```bash
curl -X POST "http://localhost:8000/api/v1/proforma/upload" \
  -H "X-API-Key: your-api-key" \
  -F "file=@proforma.xlsx" \
  -F "async_processing=true" \
  -F "auto_create_trip=false"

# Response:
{
  "proforma_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "queued",
  "task_id": "abc123",
  "message": "File uploaded successfully. Processing started."
}
```

#### Get Status
```bash
curl "http://localhost:8000/api/v1/proforma/{proforma_id}/status" \
  -H "X-API-Key: your-api-key"

# Response:
{
  "proforma_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "progress": 100,
  "created_at": "2025-01-15T10:30:00Z",
  "processed_at": "2025-01-15T10:31:30Z"
}
```

#### Get Processing Result
```bash
curl "http://localhost:8000/api/v1/proforma/{proforma_id}" \
  -H "X-API-Key: your-api-key"

# Response:
{
  "proforma_id": "...",
  "status": "success",
  "trip_data": {
    "contractor_name": "Test Contractor LLC",
    "route": "Kyiv - Lviv",
    ...
  },
  "alerts": [
    {
      "field": "contractor_name",
      "severity": "warning",
      "message": "Field needs verification"
    }
  ],
  "ai_summary": "Parsed proforma for route Kyiv-Lviv...",
  "confidence_score": 85.5,
  "processing_time": 2.3
}
```

#### List Proformas
```bash
curl "http://localhost:8000/api/v1/proforma?skip=0&limit=10" \
  -H "X-API-Key: your-api-key"
```

### Python Client Example
```python
import httpx

API_URL = "http://localhost:8000/api/v1"
API_KEY = "your-api-key"

async def upload_proforma(file_path: str):
    """Upload and process proforma."""
    
    async with httpx.AsyncClient() as client:
        # Upload
        with open(file_path, "rb") as f:
            response = await client.post(
                f"{API_URL}/proforma/upload",
                files={"file": f},
                data={
                    "async_processing": "true",
                    "auto_create_trip": "false"
                },
                headers={"X-API-Key": API_KEY}
            )
        
        result = response.json()
        proforma_id = result["proforma_id"]
        print(f"Uploaded: {proforma_id}")
        
        # Check status
        response = await client.get(
            f"{API_URL}/proforma/{proforma_id}/status",
            headers={"X-API-Key": API_KEY}
        )
        
        status = response.json()
        print(f"Status: {status['status']}")
        
        return proforma_id

# Run
import asyncio
asyncio.run(upload_proforma("sample.xlsx"))
```

---

##  API Документация

### Interactive Documentation

Приложение предоставляет интерактивную документацию API:

**Swagger UI:**
- URL: http://localhost:8000/api/docs
- Интерактивное тестирование endpoints
- Автоматически генерируется из кода

**ReDoc:**
- URL: http://localhost:8000/api/redoc
- Альтернативная документация
- Более читаемый формат

### OpenAPI Schema
```bash
# Получить OpenAPI schema в JSON
curl http://localhost:8000/api/openapi.json > openapi.json
```

### Main Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/` | Root endpoint |
| POST | `/api/v1/proforma/upload` | Upload proforma |
| GET | `/api/v1/proforma/{id}` | Get proforma details |
| GET | `/api/v1/proforma/{id}/status` | Get processing status |
| GET | `/api/v1/proforma` | List proformas |
| DELETE | `/api/v1/proforma/{id}` | Delete proforma |
| POST | `/api/v1/trips` | Create trip manually |
| GET | `/api/v1/trips/{id}` | Get trip details |
| GET | `/api/v1/trips` | List trips |
| POST | `/api/v1/trips/{id}/submit` | Submit trip to Teus |
| GET | `/api/v1/alerts` | List alerts |
| GET | `/api/v1/mappings` | List field mappings |
| POST | `/api/v1/mappings` | Create field mapping |

---

## 🧪 Тестирование

### Запуск тестов
```bash
# Все тесты
make test

# Только unit-тесты
make test-unit

# Только integration-тесты
make test-integration

# С покрытием кода
make test-cov

# Watch mode (автозапуск при изменениях)
make test-watch

# Конкретный файл
pytest tests/unit/test_enums.py -v

# Конкретный тест
pytest tests/unit/test_enums.py::TestAlertSeverity::test_values -v
```

### Структура тестов
```
tests/
├── unit/                      # Unit tests
│   ├── test_enums.py
│   ├── test_schemas.py
│   └── core/
│       ├── ai/
│       └── parsers/
├── integration/               # Integration tests
│   ├── test_repositories.py
│   └── test_services.py
└── api/                      # API tests
    ├── test_proforma_endpoints.py
    └── test_health_endpoints.py
```

### Coverage Report
```bash
# Сгенерировать HTML отчет
make test-cov

# Открыть отчет
open htmlcov/index.html
```

### Fixtures

Тесты используют fixtures из `conftest.py`:

- `db_session` - тестовая база данных
- `client` - FastAPI test client
- `mock_anthropic_client` - мок для Anthropic API
- `mock_teus_client` - мок для Teus API
- `mock_youcontrol_client` - мок для YouControl API
- `sample_trip_data` - тестовые данные
- `sample_excel_file` - тестовый Excel файл

---

##  Мониторинг

### Prometheus

**URL:** http://localhost:9090

**Основные метрики:**
```promql
# Request rate
rate(http_requests_total[5m])

# Error rate
rate(http_requests_total{status=~"5.."}[5m])

# P95 response time
histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))

# Active Celery workers
celery_workers_total

# Database connections
pg_stat_database_numbackends

# Redis memory
redis_memory_used_bytes
```

**Алерты:**

- HighErrorRate - высокий процент ошибок (> 5%)
- HighResponseTime - медленные ответы (> 2s)
- APIDown - API недоступен
- NoActiveWorkers - нет Celery воркеров
- DatabaseDown - база данных недоступна
- HighMemoryUsage - высокое использование памяти

### Grafana

**URL:** http://localhost:3000  
**Login:** admin / admin (измените при первом входе!)

**Дашборды:**

1. **API Overview** - основные метрики API
   - Request rate
   - Error rate
   - Response time
   - Active requests

2. **Celery Workers** - мониторинг задач
   - Task completion rate
   - Task failure rate
   - Queue length
   - Worker status

3. **Database** - состояние PostgreSQL
   - Connections
   - Query performance
   - Locks
   - Cache hit rate

4. **System Overview** - системные метрики
   - CPU usage
   - Memory usage
   - Disk space
   - Network I/O

### Flower (Celery Monitoring)

**URL:** http://localhost:5555

**Возможности:**
- Просмотр активных задач
- История выполнения
- Worker status
- Task routing
- Real-time updates

### Sentry (Error Tracking)

Если настроен SENTRY_DSN:
```bash
# Проверить отправку ошибок
curl -X POST http://localhost:8000/api/v1/test-error
```

Ошибки автоматически отправляются в Sentry с:
- Stack trace
- Request context
- User information
- Environment details

---

##  Makefile команды

### Установка
```bash
make setup              # Полная настройка проекта (первый запуск)
make install            # Установить production зависимости
make dev-install        # Установить dev зависимости
```

### Docker - Development
```bash
make up                 # Запустить все dev-сервисы
make down               # Остановить все dev-сервисы
make restart            # Перезапустить dev-сервисы
make rebuild            # Пересобрать и запустить dev-контейнеры
make logs               # Показать логи всех сервисов
make logs-api           # Показать логи API
make logs-celery        # Показать логи Celery
make ps                 # Статус контейнеров
make stats              # Docker stats
```

### Docker - Production
```bash
make up-prod            # Запустить prod-сервисы
make down-prod          # Остановить prod-сервисы
make rebuild-prod       # Пересобрать prod-контейнеры
make logs-prod          # Логи prod-сервисов
make db-upgrade-prod    # Применить миграции в prod
```

### Локальная разработка
```bash
make local-up           # Запустить PostgreSQL и Redis
make local-down         # Остановить PostgreSQL и Redis
make run-api            # Запустить API локально
make run-celery         # Запустить Celery worker
make run-beat           # Запустить Celery beat
make run-flower         # Запустить Flower
```

### База данных
```bash
make db-init            # Инициализировать БД (миграции + init)
make db-migrate         # Создать новую миграцию
                        # Пример: make db-migrate msg="add user table"
make db-upgrade         # Применить миграции
make db-downgrade       # Откатить последнюю миграцию
make db-seed            # Заполнить тестовыми данными
make db-reset           # Полный сброс БД (ОСТОРОЖНО!)
```

### Тестирование
```bash
make test               # Все тесты
make test-unit          # Unit-тесты
make test-integration   # Integration-тесты
make test-cov           # Тесты с покрытием
make test-watch         # Watch mode
```

### Линтинг и форматирование
```bash
make lint               # Проверить код (flake8 + mypy)
make format             # Отформатировать код (black + isort)
make format-check       # Проверить форматирование
make pre-commit-run     # Запустить pre-commit на всех файлах
```

### Очистка
```bash
make clean              # Удалить временные файлы Python
make clean-all          # Полная очистка + Docker volumes
```

### Утилиты
```bash
make shell-api          # Bash в контейнере API
make shell-db           # psql в контейнере postgres
make shell-redis        # redis-cli
make gen-secret         # Сгенерировать SECRET_KEY
make check-env          # Проверить наличие .env
make urls               # Показать доступные URL
```

### Примеры
```bash
make example-upload     # Пример загрузки проформы
make example-status     # Пример проверки статуса
```

### Помощь
```bash
make help               # Показать все доступные команды
```

---

##  Структура проекта
```
proforma-parser/
├── app/                            # Основное приложение
│   ├── main.py                    # FastAPI приложение
│   ├── version.py                 # Версия
│   ├── api/                       # API layer
│   │   ├── v1/                    # API v1
│   │   │   └── router.py         # Агрегация роутеров
│   │   ├── endpoints/             # Endpoints
│   │   │   ├── proforma.py
│   │   │   ├── trips.py
│   │   │   ├── mappings.py
│   │   │   ├── alerts.py
│   │   │   └── health.py
│   │   ├── middleware/            # Middleware
│   │   │   ├── logging.py
│   │   │   ├── error_handler.py
│   │   │   └── rate_limiter.py
│   │   └── deps.py                # Dependencies
│   ├── core/                      # Core functionality
│   │   ├── config.py             # Configuration
│   │   ├── cache.py              # Redis cache
│   │   ├── ai/                   # AI integration
│   │   │   ├── client.py
│   │   │   ├── analyzer.py
│   │   │   ├── field_recognition.py
│   │   │   └── prompts.py
│   │   ├── parsers/              # Excel parsing
│   │   │   ├── excel_parser.py
│   │   │   ├── mapper.py
│   │   │   ├── field_detector.py
│   │   │   └── structure_analyzer.py
│   │   └── validators/           # Validators
│   │       ├── business_rules.py
│   │       ├── field_validators.py
│   │       └── normalizer.py
│   ├── db/                       # Database
│   │   ├── models/               # SQLAlchemy models
│   │   │   ├── base.py
│   │   │   ├── proforma.py
│   │   │   ├── trip.py
│   │   │   ├── mapping.py
│   │   │   ├── alert.py
│   │   │   └── audit_log.py
│   │   ├── repositories/         # Repository pattern
│   │   │   ├── base.py
│   │   │   ├── proforma_repo.py
│   │   │   ├── trip_repo.py
│   │   │   └── mapping_repo.py
│   │   └── session.py            # Database sessions
│   ├── models/                   # Pydantic models
│   │   ├── enums.py             # Enums (single source!)
│   │   └── schemas.py           # Pydantic schemas
│   ├── services/                # Business logic
│   │   ├── base.py
│   │   ├── proforma_service.py
│   │   ├── trip_service.py
│   │   ├── file_storage.py
│   │   ├── notification_service.py
│   │   ├── teus_api.py
│   │   ├── youcontrol.py
│   │   └── webhook_service.py
│   ├── tasks/                   # Celery tasks
│   │   ├── celery_app.py
│   │   ├── proforma_tasks.py
│   │   ├── notification_tasks.py
│   │   └── cleanup_tasks.py
│   └── utils/                   # Utilities
│       ├── logger.py
│       ├── exceptions.py
│       ├── helpers.py
│       ├── decorators.py
│       ├── constants.py
│       ├── cache.py
│       └── security.py
├── alembic/                     # Database migrations
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
├── scripts/                     # Utility scripts
│   ├── init_db.py
│   └── seed_data.py
├── tests/                       # Tests
│   ├── conftest.py
│   ├── unit/
│   ├── integration/
│   └── api/
├── monitoring/                  # Monitoring config
│   ├── prometheus/
│   │   ├── prometheus.yml
│   │   ├── alerts.yml
│   │   └── recording_rules.yml
│   ├── grafana/
│   │   ├── provisioning/
│   │   └── dashboards/
│   └── alertmanager/
├── nginx/                       # Nginx config
│   └── nginx.conf
├── .github/                     # GitHub Actions
│   └── workflows/
├── alembic.ini                  # Alembic config
├── pyproject.toml              # Project metadata
├── requirements.txt            # Production deps
├── requirements-dev.txt        # Dev deps
├── pytest.ini                  # Pytest config
├── .pre-commit-config.yaml     # Pre-commit hooks
├── Dockerfile                  # Main Dockerfile
├── Dockerfile.celery          # Celery Dockerfile
├── docker-compose.yml         # Development compose
├── docker-compose.prod.yml    # Production compose
├── Makefile                   # Make commands
├── .env.example               # Environment template
├── .gitignore
└── README.md                  # This file
```

---

##  Troubleshooting

### API не запускается

**Проблема:** Контейнер API падает при старте
```bash
# Проверить логи
make logs-api

# Частые причины:
# 1. База данных недоступна
make ps  # Проверить статус postgres

# 2. Неправильный DATABASE_URL в .env
cat .env | grep DATABASE_URL

# 3. Миграции не применены
make db-upgrade

# 4. Порт 8000 занят
lsof -i :8000  # Linux/Mac
netstat -ano | findstr :8000  # Windows
```

### Celery tasks не выполняются

**Проблема:** Задачи висят в очереди
```bash
# Проверить статус Celery worker
make logs-celery

# Проверить в Flower
open http://localhost:5555

# Проверить Redis
make shell-redis
> PING
> LLEN celery

# Перезапустить worker
docker-compose restart celery_worker
```

### Миграции не применяются

**Проблема:** Ошибка при `make db-upgrade`
```bash
# Проверить текущую версию
alembic current

# Проверить историю миграций
alembic history

# Откатить на предыдущую версию
make db-downgrade

# Применить заново
make db-upgrade

# Если база в плохом состоянии (ОСТОРОЖНО!)
make db-reset
```

### Prometheus не видит метрики

**Проблема:** В Prometheus нет данных
```bash
# 1. Проверить endpoint метрик API
curl http://localhost:8000/metrics

# 2. Проверить targets в Prometheus
open http://localhost:9090/targets

# Все targets должны быть UP
# Если DOWN - проверить сетевые настройки Docker

# 3. Проверить конфигурацию
cat monitoring/prometheus/prometheus.yml
```

### Grafana не показывает дашборды

**Проблема:** Дашборды пустые
```bash
# 1. Проверить datasource
# Grafana UI -> Configuration -> Data Sources
# Prometheus должен быть зеленым

# 2. Проверить time range
# Выбрать "Last 15 minutes"

# 3. Проверить query в Explore
# Grafana UI -> Explore
# Попробовать: up{job="api"}

# 4. Перезагрузить Grafana
docker-compose restart grafana
```

### Out of Memory

**Проблема:** Контейнеры падают из-за нехватки памяти
```bash
# Проверить использование памяти
make stats

# Увеличить лимиты в docker-compose.yml
# services:
#   api:
#     deploy:
#       resources:
#         limits:
#           memory: 2G

# Перезапустить с новыми лимитами
make rebuild
```

### Permission denied на uploads/

**Проблема:** Ошибка при сохранении файлов
```bash
# Дать права на директорию
chmod 777 uploads/

# Или создать от нужного пользователя
mkdir -p uploads
chown -R 1000:1000 uploads/

# В Docker используется user с uid=1000
```

### Tests failing

**Проблема:** Тесты падают
```bash
# Запустить с подробным выводом
pytest -vv

# Проверить fixtures
pytest --fixtures

# Очистить кеш pytest
rm -rf .pytest_cache
pytest --cache-clear

# Переустановить зависимости
pip install -r requirements-dev.txt --force-reinstall
```

---

##  Contributing

### Workflow

1. **Fork** репозиторий
2. **Создать** feature branch (`git checkout -b feature/amazing-feature`)
3. **Установить** pre-commit hooks (`pre-commit install`)
4. **Написать** код и тесты
5. **Запустить** проверки (`make lint`, `make test`)
6. **Commit** изменения (`git commit -m 'Add amazing feature'`)
7. **Push** в branch (`git push origin feature/amazing-feature`)
8. **Создать** Pull Request

### Code Style

Проект использует:
- **Black** для форматирования (line length: 88)
- **isort** для сортировки импортов (profile: black)
- **Ruff** для линтинга (замена flake8)
- **MyPy** для type checking
- **Pre-commit hooks** для автоматических проверок
```bash
# Отформатировать код
make format

# Проверить стиль
make lint

# Запустить pre-commit
pre-commit run --all-files
```

### Commit Messages

Используйте [Conventional Commits](https://www.conventionalcommits.org/):
```
feat: add new feature
fix: fix bug
docs: update documentation
style: format code
refactor: refactor code
test: add tests
chore: update dependencies
```

### Testing Requirements

- ✅ Все новые функции должны иметь тесты
- ✅ Coverage не должен падать ниже текущего уровня
- ✅ Все тесты должны проходить (`make test`)

### Documentation

- Обновлять README.md при добавлении новых функций
- Добавлять docstrings для публичных функций
- Обновлять API документацию при изменении endpoints

---

##  License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.



##  Acknowledgments

- [FastAPI](https://fastapi.tiangolo.com/) - Modern Python web framework
- [Anthropic](https://www.anthropic.com/) - Claude AI API
- [Celery](https://docs.celeryproject.org/) - Distributed task queue
- [SQLAlchemy](https://www.sqlalchemy.org/) - SQL toolkit and ORM
- [Prometheus](https://prometheus.io/) - Monitoring system
- [Grafana](https://grafana.com/) - Analytics platform

---

##  Support

- **Documentation:** [Link to docs]
- **Issues:** [GitHub Issues](https://github.com/your-org/proforma-parser/issues)
- **Email:** support@example.com
- **Slack:** [Link to Slack channel]

---

##  Roadmap

### v1.1 (Q1 2025)
- [ ] Multi-tenant support
- [ ] Advanced field mapping UI
- [ ] Template auto-detection
- [ ] Batch processing API

### v1.2 (Q2 2025)
- [ ] Machine learning for field recognition
- [ ] Real-time collaboration
- [ ] Advanced analytics dashboard
- [ ] Mobile app

### v2.0 (Q3 2025)
- [ ] Multi-language support
- [ ] Plugin system
- [ ] Advanced workflow automation
- [ ] Enterprise SSO integration

---

##  Status

![Build Status](https://img.shields.io/badge/build-passing-brightgreen)
![Tests](https://img.shields.io/badge/tests-20%2F20-success)
![Coverage](https://img.shields.io/badge/coverage-85%25-yellow)
![Version](https://img.shields.io/badge/version-1.0.0-blue)

**Current Status:** ✅ Production Ready

- API: ✅ Stable
- Database: ✅ Migrated
- Tests: ✅ Passing
- Monitoring: ✅ Active
- Documentation: ✅ Complete

---

### Test UI

**URL:** http://localhost:8000/ui

Визуальный интерфейс для тестирования загрузки и обработки проформ.

**Возможности:**
-  Drag & Drop загрузка файлов
- 📊Визуализация результатов
-  Просмотр алертов
-  AI анализ
-  Raw JSON response

**Использование:**
```bash
# Запустить приложение
make up

# Открыть UI
open http://localhost:8000/ui

# Загрузить Excel файл через браузер
```

**Скриншот:**
![Test UI](docs/images/test-ui.png)