#!/bin/bash

set -e

echo "🚀 Запуск локальной разработки..."

# =========================
# Цвета
# =========================
RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Какой docker-compose использовать (можно переопределить переменной окружения DC)
DC="${DC:-docker-compose}"

# =========================
# Проверка .env
# =========================
if [ ! -f .env ]; then
    echo -e "${RED}✗ .env файл не найден!${NC}"
    echo -e "${BLUE}Создаю из .env.example...${NC}"
    cp .env.example .env
    echo -e "${GREEN}✓ .env создан. Настройте его перед запуском!${NC}"
    exit 1
fi

# =========================
# Проверка и запуск Postgres / Redis
# =========================
echo -e "${BLUE}Проверка сервисов...${NC}"

if ! $DC ps postgres | grep -q "Up"; then
    echo -e "${BLUE}Запуск PostgreSQL...${NC}"
    $DC up -d postgres
    sleep 3
fi

if ! $DC ps redis | grep -q "Up"; then
    echo -e "${BLUE}Запуск Redis...${NC}"
    $DC up -d redis
    sleep 2
fi

echo -e "${GREEN}✓ Сервисы запущены${NC}"

# =========================
# Директории
# =========================
mkdir -p uploads logs

# =========================
# Миграции
# =========================
echo -e "${BLUE}Применение миграций...${NC}"
alembic upgrade head
echo -e "${GREEN}✓ Миграции применены${NC}"

# =========================
# Запуск фоновых сервисов
# =========================
echo -e "${BLUE}Запуск Celery worker...${NC}"
celery -A app.tasks.celery_app worker --loglevel=info --concurrency=4 &
CELERY_PID=$!

echo -e "${BLUE}Запуск Celery beat...${NC}"
celery -A app.tasks.celery_app beat --loglevel=info &
BEAT_PID=$!

echo -e "${BLUE}Запуск Flower...${NC}"
celery -A app.tasks.celery_app flower --port=5555 &
FLOWER_PID=$!

sleep 2

echo -e "${GREEN}✓ Все фоновые сервисы запущены!${NC}"
echo ""
echo -e "${BLUE}=== Доступные URL ===${NC}"
echo "API:       http://localhost:8000"
echo "API Docs:  http://localhost:8000/api/docs"
echo "Flower:    http://localhost:5555"
echo ""
echo -e "${BLUE}Запуск API (Ctrl+C для остановки)...${NC}"

# =========================
# Очистка при выходе
# =========================
cleanup() {
    echo -e "\n${BLUE}Остановка фоновых сервисов...${NC}"

    for pid in "$CELERY_PID" "$BEAT_PID" "$FLOWER_PID"; do
        if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
            kill "$pid" 2>/dev/null || true
        fi
    done

    echo -e "${GREEN}✓ Фоновые сервисы остановлены${NC}"
}
trap cleanup EXIT

# =========================
# Запуск API с hot reload
# =========================
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000


