# Deployment Guide

## Prerequisites
- Docker and Docker Compose
- PostgreSQL 15+
- Redis 7+

## Development Setup

1. Clone the repository
2. Copy `.env.example` to `.env` and configure
3. Run `docker-compose up -d`
4. Run migrations: `alembic upgrade head`

## Production Deployment

1. Set environment variables
2. Build images: `docker-compose -f docker-compose.prod.yml build`
3. Start services: `docker-compose -f docker-compose.prod.yml up -d`
4. Run migrations
5. Configure nginx and SSL

## Monitoring

- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000
- Flower (Celery): http://localhost:5555




