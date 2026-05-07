"""Security utilities: API key generation, hashing, verification."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid


def generate_api_key() -> str:
    """Generate a secure API key with 'gw_' prefix.

    Format: gw_<48 bytes of urlsafe base64>
    """
    token = secrets.token_urlsafe(48)
    return f"gw_{token}"


def hash_api_key(key: str) -> str:
    """SHA-256 hash an API key for storage."""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def verify_api_key(plain_key: str, stored_hash: str) -> bool:
    """Constant-time comparison of a plain key against a stored hash."""
    computed = hash_api_key(plain_key)
    return hmac.compare_digest(computed, stored_hash)


def generate_request_id() -> str:
    """Generate a UUID4 request identifier."""
    return str(uuid.uuid4())


def get_key_prefix(key: str) -> str:
    """Return the first 12 characters of a key for display purposes."""
    return key[:12] if len(key) >= 12 else key
