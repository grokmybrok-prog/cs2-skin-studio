"""Redaction and encryption. Plaintext secrets must not reach logs or API bodies."""

from __future__ import annotations

import base64
import hashlib
import logging
import os
import re
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

SECRET_FIELD_NAMES = {"secret", "api_key", "apikey", "password", "master_key", "token", "ciphertext"}

_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"(?i)\b(api[_-]?key|secret|password|master_key|token)\b(['\"\s:=]+)[^'\"\s,}{]{6,}"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9\-._~+/]{8,}=*"),
    re.compile(r"gAAAA[A-Za-z0-9_\-]{20,}"),
]


def redact(text: str) -> str:
    cleaned = text
    for pattern in _PATTERNS:
        cleaned = pattern.sub("[redacted]", cleaned)
    return cleaned


def redact_obj(value):
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if str(key).lower() in SECRET_FIELD_NAMES:
                cleaned[key] = "[redacted]"
            else:
                cleaned[key] = redact_obj(item)
        return cleaned
    if isinstance(value, list):
        return [redact_obj(item) for item in value]
    return value


class RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


def install_logging() -> logging.Logger:
    logger = logging.getLogger("cs2ss")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not any(isinstance(handler.formatter, RedactingFormatter) for handler in logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(RedactingFormatter("%(levelname)s %(name)s %(message)s"))
        logger.handlers = [handler]
    return logger


def load_fernet(master_key: str, data_dir: Path) -> tuple[Fernet, str]:
    """Return a Fernet and a source label. The key material is not logged."""
    source = "environment"
    raw = master_key.strip()
    path = data_dir / "master.key"
    if not raw:
        source = "file"
        if path.is_file():
            raw = path.read_text(encoding="utf-8").strip()
        else:
            raw = Fernet.generate_key().decode("ascii")
            path.write_text(raw, encoding="utf-8")
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
    try:
        return Fernet(raw.encode("ascii")), source
    except (InvalidToken, ValueError):
        derived = base64.urlsafe_b64encode(
            hashlib.pbkdf2_hmac("sha256", raw.encode("utf-8"), b"cs2-skin-studio-local-v1", 200_000, dklen=32)
        )
        return Fernet(derived), source + "+derived"


class KeyStore:
    def __init__(self, fernet: Fernet) -> None:
        self._fernet = fernet

    def encrypt(self, secret: str) -> tuple[str, str]:
        token = self._fernet.encrypt(secret.encode("utf-8")).decode("ascii")
        hint = secret[-4:] if len(secret) >= 4 else "****"
        return token, hint

    def decrypt(self, token: str) -> str:
        """Internal use only. Do not return this value from an HTTP handler or log it."""
        return self._fernet.decrypt(token.encode("ascii")).decode("utf-8")
