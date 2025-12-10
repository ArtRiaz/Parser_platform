# app/core/security.py
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any

from jose import JWTError, ExpiredSignatureError, jwt
from passlib.context import CryptContext

from app.core.config import get_settings
from app.utils.logger import get_logger

settings = get_settings()
logger = get_logger(__name__)

# ============================================================
#   Password hashing
# ============================================================

# Один общий контекст для хеширования пароля
pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify password against hash.
    """
    return pwd_context.verify(plain_password, hashed_password)


def hash_password(password: str) -> str:
    """
    Hash password using bcrypt.
    """
    return pwd_context.hash(password)


# ============================================================
#   JWT helpers
# ============================================================

def create_access_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None,
) -> str:
    """
    Create JWT access token.

    Args:
        data: payload to encode (will be copied and not mutated)
        expires_delta: explicit token lifetime (default: ACCESS_TOKEN_EXPIRE_MINUTES)

    Returns:
        Encoded JWT string.
    """
    to_encode: Dict[str, Any] = data.copy()

    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    # Стандартные клеймы
    to_encode.update(
        {
            "exp": expire,
            "iat": now,
            "type": "access",
        }
    )

    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    return encoded_jwt


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Decode JWT access token.

    Args:
        token: JWT token to decode

    Returns:
        Decoded payload dict or None if token is invalid/expired.
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        return payload
    except ExpiredSignatureError:
        logger.warning("JWT token expired")
    except JWTError as e:
        logger.warning("JWT decode error", extra={"error": str(e)})

    return None


def generate_api_key(length: int = 32) -> str:
    """
    Generate new random API key.

    Args:
        length: length in bytes for token_urlsafe (logical length будет больше)

    Returns:
        URL-safe random string.
    """
    import secrets

    return secrets.token_urlsafe(length)


# ============================================================
#   Convenience helper (optional usage)
# ============================================================

def create_access_token_for_subject(
    subject: str,
    extra: Optional[Dict[str, Any]] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """
    Удобный хелпер: создать access token с клеймом `sub`.

    Args:
        subject: идентификатор пользователя (user_id / email / uuid)
        extra: дополнительные поля payload
        expires_delta: срок жизни токена

    Returns:
        Encoded JWT string.
    """
    payload: Dict[str, Any] = {"sub": subject}
    if extra:
        payload.update(extra)
    return create_access_token(payload, expires_delta=expires_delta)
