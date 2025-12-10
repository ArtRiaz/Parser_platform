#!/bin/bash
# Database migration script

set -e

echo "Running database migrations..."

# Run migrations
alembic upgrade head

echo "Migrations completed successfully!"




