"""Password hashing and small HS256 access-token helpers."""

import base64
import hashlib
import hmac
import json
import os
import time

from fastapi import HTTPException, status
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError

_hasher = PasswordHasher()
_TOKEN_TTL_SECONDS = 60 * 60


def hash_password(password: str) -> str:
    return _hasher.hash(password)

def verify_password(password: str, stored: str) -> bool:
    if stored.startswith("$argon2"):
        try:
            return _hasher.verify(stored, password)
        except (VerificationError, InvalidHashError):
            return False
    # Accept legacy PBKDF2 accounts; auth.login upgrades valid hashes.
    try:
        algorithm, iterations, salt, expected = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), _unb64(salt), int(iterations)
        )
        return hmac.compare_digest(actual, _unb64(expected))
    except (ValueError, TypeError):
        return False


def create_access_token(user_id: int) -> str:
    secret = _secret_key()
    now = int(time.time())
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64(
        json.dumps({"sub": str(user_id), "iat": now, "exp": now + _TOKEN_TTL_SECONDS},
                   separators=(",", ":")).encode()
    )
    message = f"{header}.{payload}".encode()
    signature = _b64(hmac.new(secret, message, hashlib.sha256).digest())
    return f"{header}.{payload}.{signature}"


def read_access_token(token: str) -> int:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired access token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        header, payload, signature = token.split(".")
        header_data = json.loads(_unb64(header))
        if not isinstance(header_data, dict) or header_data.get("alg") != "HS256":
            raise unauthorized
        message = f"{header}.{payload}".encode()
        expected = hmac.new(_secret_key(), message, hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _unb64(signature)):
            raise unauthorized
        claims = json.loads(_unb64(payload))
        if not isinstance(claims, dict):
            raise unauthorized
        user_id = int(claims["sub"])
        if int(claims["exp"]) <= int(time.time()):
            raise unauthorized
        return user_id
    except HTTPException:
        raise
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        raise unauthorized from None


def _secret_key() -> bytes:
    value = os.getenv("SECRET_KEY")
    if not value or value in {"change-me-in-production", "replace-with-a-long-random-private-value"}:
        raise RuntimeError("Set a private SECRET_KEY in .env before starting the API")
    return value.encode()


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
