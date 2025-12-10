# app/utils/helpers.py
from __future__ import annotations

from typing import Any, Dict, Optional, List
from datetime import datetime
import hashlib
import secrets
import re
import uuid


def generate_id(prefix: str = "") -> str:
    """
    Generate a unique ID (UUID4 as string) with optional prefix.

    Example:
        generate_id() -> "550e8400-e29b-41d4-a716-446655440000"
        generate_id("pf_") -> "pf_550e8400-e29b-41d4-a716-446655440000"
    """
    unique_id = str(uuid.uuid4())
    return f"{prefix}{unique_id}" if prefix else unique_id


def generate_token(length: int = 32) -> str:
    """
    Generate a random URL-safe token.

    NOTE: length — это "целевой" размер, secrets.token_urlsafe может вернуть
    чуть больше символов (особенности реализации).
    """
    return secrets.token_urlsafe(length)


def hash_string(text: str, algorithm: str = "sha256") -> str:
    """
    Hash string using the given algorithm (default: sha256).

    Args:
        text: input string
        algorithm: any hashlib-supported algorithm ("md5", "sha256", "sha512", ...)

    Raises:
        ValueError: if algorithm is not supported by hashlib.
    """
    hasher = hashlib.new(algorithm)
    hasher.update(text.encode("utf-8"))
    return hasher.hexdigest()


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename to avoid path traversal and invalid characters.

    - Убирает '/' и '\\'
    - Удаляет опасные символы, оставляя буквы/цифры/пробелы/_-.
    - Режет длину имени до 200 символов (без учёта расширения).

    Если расширения нет — просто возвращает очищенное имя.
    """
    # Remove path separators
    filename = filename.replace("/", "_").replace("\\", "_")

    # Remove dangerous characters
    filename = re.sub(r"[^\w\s\-\.]", "", filename)

    # Split name / extension
    if "." in filename:
        name, ext = filename.rsplit(".", 1)
        ext = ext.strip()
    else:
        name, ext = filename, ""

    name = name.strip()

    # Limit length of base name
    if len(name) > 200:
        name = name[:200]

    if ext:
        return f"{name}.{ext}"
    return name


def format_bytes(size: int) -> str:
    """
    Format bytes to human readable string.

    Example:
        1024 -> "1.00 KB"
    """
    units = ["B", "KB", "MB", "GB", "TB"]
    size_f = float(size)

    for unit in units:
        if size_f < 1024.0 or unit == units[-1]:
            return f"{size_f:.2f}{unit if unit == 'B' else ' ' + unit}"
        size_f /= 1024.0

    # Теоретически недостижимо, но для безопасности:
    return f"{size_f:.2f} PB"


def safe_dict_get(data: Dict[str, Any], path: str, default: Any = None) -> Any:
    """
    Safely get nested dict value by dot-separated path.

    Example:
        safe_dict_get({"a": {"b": {"c": 1}}}, "a.b.c") -> 1
        safe_dict_get({"a": {"b": None}}, "a.b", default=0) -> None (НЕ default)
        safe_dict_get({}, "a.b.c", default="x") -> "x"

    Важно: если по ключу нашли именно None — он возвращается как есть.
    default возвращается, если:
      - по пути встретился не dict
      - ключ отсутствует
    """
    current: Any = data
    for key in path.split("."):
        if not isinstance(current, dict):
            return default
        if key not in current:
            return default
        current = current[key]
    return current


def clean_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Remove keys with value None from dict.

    Не трогаем пустые строки, 0, False и т.п. — только None.
    """
    return {k: v for k, v in data.items() if v is not None}


def datetime_to_iso(dt: Optional[datetime]) -> Optional[str]:
    """Convert datetime to ISO format string (or None)."""
    if dt is None:
        return None
    return dt.isoformat()


def parse_ukrainian_phone(phone: str) -> str:
    """
    Parse and normalize Ukrainian phone number to +380XXXXXXXXX.

    Examples:
        "+380501234567"  -> "+380501234567"
        "0501234567"     -> "+380501234567"
        "050 123 45 67"  -> "+380501234567"

    Если не удалось корректно распарсить — возвращаем исходную строку.
    """
    # Remove all non-digit characters
    digits = re.sub(r"\D", "", phone or "")

    if not digits:
        return phone

    # Already with country code
    if digits.startswith("380") and len(digits) >= 12:
        return f"+{digits}"

    # Starts with 0 (local mobile format, e.g. 050...)
    if digits.startswith("0") and len(digits) >= 10:
        return f"+38{digits}"

    # 9 digits (without leading 0 / country code)
    if len(digits) == 9:
        return f"+380{digits}"

    # Fallback: return original
    return phone


def parse_ukrainian_inn(inn: str) -> str:
    """
    Parse and normalize Ukrainian INN/EDRPOU.

    Просто оставляем только цифры.
    """
    digits = re.sub(r"\D", "", inn or "")
    return digits


def truncate_string(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """
    Truncate string to max_length symbols, adding suffix if обрезали.

    Если длина строки <= max_length — возвращается как есть.
    """
    if len(text) <= max_length:
        return text
    if max_length <= len(suffix):
        # странный кейс, но чтобы не упасть
        return suffix[:max_length]
    return text[: max_length - len(suffix)] + suffix


def chunk_list(lst: List[Any], chunk_size: int) -> List[List[Any]]:
    """
    Split list into chunks of given size.

    Example:
        chunk_list([1,2,3,4,5], 2) -> [[1,2], [3,4], [5]]

    Если chunk_size <= 0 — возвращаем исходный список как один блок.
    """
    if chunk_size <= 0:
        return [lst]
    return [lst[i : i + chunk_size] for i in range(0, len(lst), chunk_size)]



