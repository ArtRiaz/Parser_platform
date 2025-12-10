# Monitoring & Observability

Система мониторинга Proforma Parser на основе Prometheus и Grafana.

## Компоненты

### Prometheus
- **URL:** http://localhost:9090
- **Функции:**
  - Сбор метрик с API, Celery, БД, Redis
  - Правила алертинга
  - Recording rules для агрегации

### Grafana
- **URL:** http://localhost:3000
- **Логин:** admin / admin (измените при первом входе!)
- **Дашборды:**
  - API Overview - общие метрики API
  - Celery Workers - мониторинг задач
  - Database - состояние PostgreSQL
  - System Overview - системные метрики

##  Быстрый старт

### Development
```bash
# Запуск с мониторингом
docker-compose up -d

# Проверка метрик
curl http://localhost:8000/metrics

# Открыть Prometheus
open http://localhost:9090

# Открыть Grafana
open http://localhost:3000
```

### Production
```bash
# Запуск production stack
docker-compose -f docker-compose.prod.yml up -d
```

## 📈 Метрики

### API Метрики
- `http_requests_total` - общее количество запросов
- `http_request_duration_seconds` - длительность запросов
- `http_requests_in_progress` - активные запросы

### Celery Метрики
- `celery_task_succeeded_total` - успешные задачи
- `celery_task_failed_total` - упавшие задачи
- `celery_workers_total` - количество воркеров
- `celery_queue_length` - длина очереди

### Database Метрики
- `pg_stat_database_numbackends` - активные подключения
- `pg_stat_statements_mean_exec_time_seconds` - среднее время запроса

### Redis Метрики
- `redis_memory_used_bytes` - используемая память
- `redis_connected_clients` - подключенные клиенты

## 🔔 Алерты

### Critical
- API Down - API недоступен
- Database Down - БД недоступна
- No Active Workers - нет активных Celery воркеров

### Warning
- High Error Rate - высокий процент ошибок
- High Response Time - медленные ответы
- Long Task Queue - длинная очередь задач

## 🔧 Конфигурация

### Добавление нового метрика

1. Добавить экспорт в код:
```python
from prometheus_client import Counter

request_counter = Counter(
    'custom_requests_total',
    'Total custom requests',
    ['method', 'status']
)
```

2. Добавить scrape config в `prometheus.yml`

3. Создать визуализацию в Grafana

### Добавление нового алерта

1. Добавить правило в `alerts.yml`
2. Перезагрузить Prometheus
3. Проверить в Prometheus UI -> Alerts

## 📚 Дополнительно

### PromQL Примеры
```promql
# Request rate per endpoint
rate(http_requests_total[5m])

# Error rate
rate(http_requests_total{status=~"5.."}[5m]) / rate(http_requests_total[5m])

# P95 response time
histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))

# Active Celery tasks
celery_tasks_active_total

# Database connections
pg_stat_database_numbackends{datname="proforma_db"}
```

### Troubleshooting

**Prometheus не видит метрики:**
```bash
# Проверить endpoint метрик
curl http://localhost:8000/metrics

# Проверить targets в Prometheus
open http://localhost:9090/targets
```

**Grafana не показывает данные:**
- Проверить datasource connection
- Проверить time range
- Проверить query в Explore

## 🔗 Полезные ссылки

- [Prometheus Documentation](https://prometheus.io/docs/)
- [Grafana Documentation](https://grafana.com/docs/)
- [PromQL Cheatsheet](https://promlabs.com/promql-cheat-sheet/)