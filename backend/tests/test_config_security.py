import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_settings_rejects_sqlite_url():
    with pytest.raises(ValidationError, match="PostgreSQL"):
        Settings(DATABASE_URL="sqlite:///./local.db", SECRET_KEY="a" * 32)


def test_settings_accepts_and_normalizes_postgres_url():
    s = Settings(
        DATABASE_URL="postgres://user:pass@localhost:5432/analytiq",
        SECRET_KEY="b" * 32,
    )
    assert s.DATABASE_URL == "postgresql+psycopg2://user:pass@localhost:5432/analytiq"


def test_settings_rejects_short_secret_key():
    with pytest.raises(ValidationError, match="16 characters"):
        Settings(
            DATABASE_URL="postgresql+psycopg2://u:p@localhost:5432/db",
            SECRET_KEY="too_short",
        )


def test_bcrypt_password_hashing_and_verification():
    hashed = hash_password("StrongPass!2026")
    assert hashed != "StrongPass!2026"
    assert verify_password("StrongPass!2026", hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_jwt_access_and_refresh_tokens():
    access = create_access_token(user_id="11111111-1111-1111-1111-111111111111", role="analyst")
    refresh = create_refresh_token(user_id="11111111-1111-1111-1111-111111111111", role="analyst")

    access_payload = decode_token(access, expected_type="access")
    assert access_payload["sub"] == "11111111-1111-1111-1111-111111111111"
    assert access_payload["role"] == "analyst"

    refresh_payload = decode_token(refresh, expected_type="refresh")
    assert refresh_payload["type"] == "refresh"

    # Cross-type verification must fail
    with pytest.raises(ValueError, match="Invalid token type"):
        decode_token(refresh, expected_type="access")

    with pytest.raises(ValueError, match="Invalid or expired"):
        decode_token("not.a.valid.jwt", expected_type="access")
