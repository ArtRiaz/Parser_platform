.PHONY: help install dev-install setup \
	up down restart rebuild logs logs-api logs-celery \
	up-prod down-prod rebuild-prod logs-prod \
	local-up local-down run-api run-celery run-beat run-flower \
	db-init db-migrate db-upgrade db-downgrade db-seed db-reset db-upgrade-prod \
	test test-unit test-integration test-cov test-watch \
	lint format format-check \
	pre-commit-install pre-commit-run pre-commit-update pre-commit-uninstall \
	clean clean-all \
	ps stats shell-api shell-db shell-redis \
	gen-secret check-env urls \
	example-upload example-status

# =============================
# Common
# =============================

# Colors
BLUE  := \033[0;34m
GREEN := \033[0;32m
RED   := \033[0;31m
NC    := \033[0m # No Color

# docker-compose files
COMPOSE       := docker compose
COMPOSE_PROD  := docker compose -f docker compose.prod.yml

help: ## Показать помощь
	@echo "$(BLUE)Доступные команды:$(NC)"
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-22s$(NC) %s\n", $$1, $$2}'

# =============================
# УСТАНОВКА
# =============================

install: ## Установить production зависимости
	pip install -r requirements.txt

dev-install: ## Установить dev зависимости
	pip install -r requirements-dev.txt
	pre-commit install

setup: ## Полная настройка проекта (первый запуск)
	@echo "$(BLUE)Настройка проекта...$(NC)"
	cp .env.example .env
	@echo "$(GREEN)✓ Создан .env файл (настройте его!)$(NC)"
	$(MAKE) dev-install
	@echo "$(GREEN)✓ Зависимости установлены$(NC)"
	mkdir -p uploads logs
	@echo "$(GREEN)✓ Директории созданы$(NC)"
	@echo "$(BLUE)Теперь настройте .env и запустите 'make up'$(NC)"

# =============================
# DOCKER — DEV
# =============================

up: ## Запустить все dev-сервисы (docker-compose.yml)
	$(COMPOSE) up -d
	@echo "$(GREEN)✓ Сервисы запущены$(NC)"
	@echo "API:      http://localhost:8000"
	@echo "Docs:     http://localhost:8000/api/docs"
	@echo "Flower:   http://localhost:5555"
	@echo "Grafana:  http://localhost:3000"

down: ## Остановить все dev-сервисы
	$(COMPOSE) down
	@echo "$(GREEN)✓ Сервисы остановлены$(NC)"

restart: ## Перезапустить dev-сервисы
	$(COMPOSE) restart
	@echo "$(GREEN)✓ Сервисы перезапущены$(NC)"

rebuild: ## Пересобрать и запустить dev-контейнеры
	$(COMPOSE) down
	$(COMPOSE) build --no-cache
	$(COMPOSE) up -d
	@echo "$(GREEN)✓ Контейнеры пересобраны и запущены$(NC)"

logs: ## Показать логи всех dev-сервисов
	$(COMPOSE) logs -f

logs-api: ## Показать логи API (dev)
	$(COMPOSE) logs -f api

logs-celery: ## Показать логи Celery (dev)
	$(COMPOSE) logs -f celery_worker

# =============================
# DOCKER — PROD
# =============================

up-prod: ## Запустить все prod-сервисы (docker-compose.prod.yml)
	$(COMPOSE_PROD) up -d
	@echo "$(GREEN)✓ Prod сервисы запущены$(NC)"

down-prod: ## Остановить prod-сервисы
	$(COMPOSE_PROD) down
	@echo "$(GREEN)✓ Prod сервисы остановлены$(NC)"

rebuild-prod: ## Пересобрать и запустить prod-контейнеры
	$(COMPOSE_PROD) down
	$(COMPOSE_PROD) build --no-cache
	$(COMPOSE_PROD) up -d
	@echo "$(GREEN)✓ Prod контейнеры пересобраны и запущены$(NC)"

logs-prod: ## Показать логи всех prod-сервисов
	$(COMPOSE_PROD) logs -f

db-upgrade-prod: ## Применить миграции в prod через контейнер API
	$(COMPOSE_PROD) exec api alembic upgrade head

# =============================
# ЛОКАЛЬНАЯ РАЗРАБОТКА (без Docker для кода)
# =============================

local-up: ## Запустить только PostgreSQL и Redis через Docker (для локального кода)
	$(COMPOSE) up -d postgres redis
	@echo "$(GREEN)✓ PostgreSQL и Redis запущены$(NC)"

local-down: ## Остановить и удалить контейнеры PostgreSQL и Redis
	$(COMPOSE) stop postgres redis || true
	$(COMPOSE) rm -f postgres redis || true
	@echo "$(GREEN)✓ PostgreSQL и Redis остановлены и удалены$(NC)"

run-api: ## Запустить API локально (uvicorn --reload)
	@echo "$(BLUE)Запуск API на http://localhost:8000$(NC)"
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

run-celery: ## Запустить Celery worker локально
	celery -A app.tasks.celery_app worker --loglevel=info --concurrency=4

run-beat: ## Запустить Celery beat локально
	celery -A app.tasks.celery_app beat --loglevel=info

run-flower: ## Запустить Flower локально
	celery -A app.tasks.celery_app flower --port=5555

# =============================
# БАЗА ДАННЫХ / MIGRATIONS
# =============================

db-init: ## Инициализировать БД (миграции + init скрипт)
	@echo "$(BLUE)Инициализация БД...$(NC)"
	alembic upgrade head
	python scripts/init_db.py
	@echo "$(GREEN)✓ БД инициализирована$(NC)"

db-migrate: ## Создать новую миграцию (использование: make db-migrate msg="описание")
	alembic revision --autogenerate -m "$(msg)"

db-upgrade: ## Применить миграции (dev/local)
	alembic upgrade head

db-downgrade: ## Откатить последнюю миграцию
	alembic downgrade -1

db-seed: ## Заполнить БД тестовыми данными
	python scripts/seed_data.py

db-reset: ## Полный сброс БД (ОСТОРОЖНО!)
	@echo "$(RED)⚠️  Это удалит все данные и volume'ы!$(NC)"
	@read -p "Продолжить? [y/N] " confirm && [ "$$confirm" = "y" ]
	$(COMPOSE) down -v
	$(COMPOSE) up -d postgres redis
	sleep 3
	alembic upgrade head
	python scripts/seed_data.py
	@echo "$(GREEN)✓ БД сброшена$(NC)"

# =============================
# ТЕСТИРОВАНИЕ
# =============================

test: ## Запустить все тесты
	pytest -v

test-unit: ## Запустить только unit-тесты
	pytest tests/unit -v

test-integration: ## Запустить только integration-тесты
	pytest tests/integration -v

test-cov: ## Тесты с покрытием
	pytest --cov=app --cov-report=html --cov-report=term

test-watch: ## Тесты в watch-режиме (pytest-watch)
	ptw -- -v

# =============================
# ЛИНТИНГ И ФОРМАТИРОВАНИЕ
# =============================

lint: ## Проверить код (flake8 + mypy)
	@echo "$(BLUE)Проверка flake8...$(NC)"
	flake8 app tests
	@echo "$(BLUE)Проверка mypy...$(NC)"
	mypy app
	@echo "$(GREEN)✓ Код проверен$(NC)"

format: ## Отформатировать код (black + isort)
	@echo "$(BLUE)Форматирование black...$(NC)"
	black app tests
	@echo "$(BLUE)Сортировка импортов isort...$(NC)"
	isort app tests
	@echo "$(GREEN)✓ Код отформатирован$(NC)"

format-check: ## Проверить форматирование без изменений
	black --check app tests
	isort --check app tests

# =============================
# PRE-COMMIT
# =============================

pre-commit-install: ## Установить pre-commit hooks
	pre-commit install
	@echo "$(GREEN)✓ Pre-commit hooks установлены$(NC)"

pre-commit-run: ## Запустить pre-commit на всех файлах
	pre-commit run --all-files

pre-commit-update: ## Обновить версии pre-commit hooks
	pre-commit autoupdate
	@echo "$(GREEN)✓ Pre-commit hooks обновлены$(NC)"

pre-commit-uninstall: ## Удалить pre-commit hooks
	pre-commit uninstall
	@echo "$(GREEN)✓ Pre-commit hooks удалены$(NC)"

# =============================
# ОЧИСТКА
# =============================

clean: ## Очистить временные файлы Python/pytest/mypy
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	rm -rf htmlcov .coverage
	@echo "$(GREEN)✓ Временные файлы удалены$(NC)"

clean-all: clean down ## Полная очистка проекта + Docker volumes
	$(COMPOSE) down -v
	rm -rf uploads logs
	@echo "$(GREEN)✓ Полная очистка выполнена$(NC)"

# =============================
# МОНИТОРИНГ / УТИЛИТЫ DOCKER
# =============================

ps: ## Статус контейнеров (dev)
	$(COMPOSE) ps

stats: ## Docker stats по контейнерам (dev)
	docker stats

shell-api: ## Открыть bash в контейнере API (dev)
	$(COMPOSE) exec api bash

shell-db: ## Открыть psql в контейнере postgres (dev)
	$(COMPOSE) exec postgres psql -U proforma_user -d proforma_db

shell-redis: ## Открыть redis-cli (dev)
	$(COMPOSE) exec redis redis-cli

# =============================
# УТИЛИТЫ
# =============================

gen-secret: ## Сгенерировать SECRET_KEY
	@python -c "import secrets; print(secrets.token_urlsafe(32))"

check-env: ## Проверить наличие .env
	@if [ ! -f .env ]; then \
		echo "$(RED)✗ .env файл не найден!$(NC)"; \
		echo "$(BLUE)Запустите: make setup$(NC)"; \
		exit 1; \
	fi
	@echo "$(GREEN)✓ .env файл существует$(NC)"

urls: ## Показать основные URL
	@echo "$(BLUE)=== Доступные URL (DEV) ===$(NC)"
	@echo "API:           http://localhost:8000"
	@echo "API Docs:      http://localhost:8000/api/docs"
	@echo "API ReDoc:     http://localhost:8000/api/redoc"
	@echo "Admin UI:      http://localhost:8000/admin"
	@echo "Flower:        http://localhost:5555"
	@echo "Prometheus:    http://localhost:9090"
	@echo "Grafana:       http://localhost:3000 (admin/admin)"

# =============================
# ПРИМЕРЫ ЗАПРОСОВ
# =============================

example-upload: ## Пример загрузки проформы через API
	@echo "$(BLUE)Загрузка примера проформы...$(NC)"
	curl -X POST "http://localhost:8000/api/v1/upload" \
		-F "file=@tests/fixtures/excel_samples/sample_proforma.xlsx" \
		| jq .

example-status: ## Пример проверки статуса обработки проформы
	@echo "$(BLUE)Проверка статуса обработки...$(NC)"
	@read -p "Введите proforma_id: " id; \
	curl "http://localhost:8000/api/v1/proforma/$$id/status" | jq .
