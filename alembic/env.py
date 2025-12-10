"""Alembic environment configuration."""

from __future__ import annotations

import os
import sys
import logging
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlalchemy.engine import Connection, Engine

# ---------------------------------------------------------------------------
#  Ensure app package is importable
# ---------------------------------------------------------------------------
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# ✅ Правильные импорты
from app.core.config import get_settings
from app.db.base import Base  # ✅ Правильный путь!

# ✅ Импорт всех моделей для auto-generation
from app.db.models.proforma import Proforma  # noqa: F401
from app.db.models.trip import Trip  # noqa: F401
from app.db.models.mapping import FieldMapping  # noqa: F401
from app.db.models.alert import Alert  # noqa: F401
from app.db.models.audit_log import AuditLog  # noqa: F401

# ---------------------------------------------------------------------------
#  Alembic config / logging
# ---------------------------------------------------------------------------
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

logger = logging.getLogger("alembic.env")

# ---------------------------------------------------------------------------
#  Target metadata
# ---------------------------------------------------------------------------
target_metadata = Base.metadata

# ---------------------------------------------------------------------------
#  Database URL
# ---------------------------------------------------------------------------
settings = get_settings()

# ✅ Правильное получение sync URL
db_url = settings.DATABASE_URL
if db_url and db_url.startswith("postgresql+asyncpg://"):
    # Convert async driver to sync for Alembic
    db_url = db_url.replace("postgresql+asyncpg://", "postgresql://")

if not db_url:
    raise RuntimeError("DATABASE_URL is not configured in settings")

config.set_main_option("sqlalchemy.url", db_url)

logger.info(f"Using database URL: {db_url.split('@')[0]}@***")


def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.
    
    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well. By skipping the Engine creation
    we don't even need a DBAPI to be available.
    """
    url = config.get_main_option("sqlalchemy.url")
    if not url:
        raise RuntimeError("sqlalchemy.url is not set in Alembic config")

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode.
    
    In this scenario we need to create an Engine
    and associate a connection with the context.
    """
    connectable: Engine = engine_from_config(
        config.get_section(config.config_ini_section) or {},
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    logger.info("Running Alembic migrations in OFFLINE mode")
    run_migrations_offline()
else:
    logger.info("Running Alembic migrations in ONLINE mode")
    run_migrations_online()
