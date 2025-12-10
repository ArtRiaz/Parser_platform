# app/utils/constants.py
"""
Application-wide constants.

Важно:
- НЕ дублировать то, что уже лежит в Settings (размеры файлов, ALLOWED_EXTENSIONS, таймауты и т.д.).
- Здесь держим только:
  - общие имена полей (ключи в dict/JSON)
  - значения, которые не завязаны на конфигурацию окружения
  - предкомпилированные регулярки и прочие "чистые" константы
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------------------
#  Field names (keys used across parsers / mappers / AI)
# ---------------------------------------------------------------------------

FIELD_CONTRACTOR_NAME = "contractor_name"
FIELD_CONTRACTOR_INN = "contractor_inn"
FIELD_ROUTE = "route"
FIELD_DEPARTURE_POINT = "departure_point"
FIELD_ARRIVAL_POINT = "arrival_point"
FIELD_DEPARTURE_DATE = "departure_date"
FIELD_CARGO_DESCRIPTION = "cargo_description"
FIELD_CARGO_WEIGHT = "cargo_weight"
FIELD_COST = "cost"

# ---------------------------------------------------------------------------
#  Alert severity string values (если нужно в логе/JSON, но Enum — основной)
#  NB: основным источником истины остаётся AlertSeverity enum
# ---------------------------------------------------------------------------

SEVERITY_INFO = "info"
SEVERITY_WARNING = "warning"
SEVERITY_ERROR = "error"

# ---------------------------------------------------------------------------
#  Pagination defaults
# ---------------------------------------------------------------------------

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100

# ---------------------------------------------------------------------------
#  Ukrainian patterns (precompiled regex)
# ---------------------------------------------------------------------------

UKRAINIAN_PHONE_PATTERN = r"^\+?380\d{9}$"
UKRAINIAN_PHONE_REGEX = re.compile(UKRAINIAN_PHONE_PATTERN)

UKRAINIAN_INN_PATTERN = r"^\d{10}$"
UKRAINIAN_INN_REGEX = re.compile(UKRAINIAN_INN_PATTERN)

UKRAINIAN_EDRPOU_PATTERN = r"^\d{8}$"
UKRAINIAN_EDRPOU_REGEX = re.compile(UKRAINIAN_EDRPOU_PATTERN)



