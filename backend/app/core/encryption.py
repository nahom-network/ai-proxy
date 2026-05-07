"""Fernet-based encryption for sensitive data at rest."""

from __future__ import annotations

import json
from typing import Any

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.core.config import get_settings


class EncryptionService:
    """Encrypt / decrypt sensitive metadata using Fernet symmetric encryption."""

    def __init__(self, keys: list[str] | None = None) -> None:
        settings = get_settings()
        primary_key = settings.ENCRYPTION_KEY
        all_keys = [primary_key] + (keys or [])
        fernets = [Fernet(k.encode()) for k in all_keys if k]
        self._fernet = MultiFernet(fernets) if len(fernets) > 1 else fernets[0]

    def encrypt(self, data: dict[str, Any]) -> str:
        """Encrypt a dict to a Fernet token string."""
        payload = json.dumps(data).encode("utf-8")
        return self._fernet.encrypt(payload).decode("utf-8")

    def decrypt(self, token: str) -> dict[str, Any]:
        """Decrypt a Fernet token string back to a dict."""
        try:
            plaintext = self._fernet.decrypt(token.encode("utf-8"))
            return json.loads(plaintext)
        except (InvalidToken, json.JSONDecodeError):
            return {}

    @staticmethod
    def generate_key() -> str:
        """Generate a fresh Fernet key."""
        return Fernet.generate_key().decode("utf-8")
