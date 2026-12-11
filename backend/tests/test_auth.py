"""Authentication tests for Supabase JWT verification and /api/auth/me."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.auth import supabase as supabase_auth
from app.main import app

client = TestClient(app)


def _make_rsa_keypair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    return private_key, public_key


def test_auth_me_requires_bearer_token():
    res = client.get("/api/auth/me")
    assert res.status_code == 401


def test_auth_me_rejects_malformed_token():
    res = client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert res.status_code == 401


def test_auth_me_rejects_expired_hs256_token(monkeypatch):
    secret = "test-super-secret-jwt-key-32-chars-min"
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", secret)
    monkeypatch.setenv("SUPABASE_JWT_AUDIENCE", "authenticated")

    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": "user-123",
            "email": "alice@example.com",
            "aud": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "exp": int((now - timedelta(minutes=5)).timestamp()),
        },
        secret,
        algorithm="HS256",
    )

    res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401
    assert "expired" in res.json()["detail"].lower()


def test_auth_me_rejects_wrong_issuer_and_audience(monkeypatch):
    secret = "test-super-secret-jwt-key-32-chars-min"
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", secret)
    monkeypatch.setenv("SUPABASE_JWT_AUDIENCE", "authenticated")

    now = datetime.now(timezone.utc)
    bad_iss = jwt.encode(
        {
            "sub": "user-123",
            "email": "alice@example.com",
            "aud": "authenticated",
            "iss": "https://evil.supabase.co/auth/v1",
            "exp": int((now + timedelta(minutes=15)).timestamp()),
        },
        secret,
        algorithm="HS256",
    )
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {bad_iss}"}).status_code == 401

    bad_aud = jwt.encode(
        {
            "sub": "user-123",
            "email": "alice@example.com",
            "aud": "anon",
            "iss": "https://example.supabase.co/auth/v1",
            "exp": int((now + timedelta(minutes=15)).timestamp()),
        },
        secret,
        algorithm="HS256",
    )
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {bad_aud}"}).status_code == 401


def test_auth_me_accepts_valid_hs256_token(monkeypatch):
    secret = "test-super-secret-jwt-key-32-chars-min"
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", secret)
    monkeypatch.setenv("SUPABASE_JWT_AUDIENCE", "authenticated")

    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": "uuid-user-hs256",
            "email": "hs256@example.com",
            "role": "authenticated",
            "aud": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "exp": int((now + timedelta(minutes=15)).timestamp()),
        },
        secret,
        algorithm="HS256",
    )

    res = client.get(
        "/api/auth/me?user_id=spoofed-id",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["id"] == "uuid-user-hs256"
    assert data["email"] == "hs256@example.com"


def test_auth_me_accepts_valid_rs256_jwks_token(monkeypatch):
    private_key, public_key = _make_rsa_keypair()
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_JWT_AUDIENCE", "authenticated")

    class _MockJWKClient:
        def get_signing_key_from_jwt(self, _token: str):
            return SimpleNamespace(key=public_key)

    monkeypatch.setattr(supabase_auth, "_get_jwk_client", lambda _url: _MockJWKClient())

    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": "uuid-user-rs256",
            "email": "rs256@example.com",
            "role": "authenticated",
            "aud": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "exp": int((now + timedelta(minutes=15)).timestamp()),
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "test-key-1"},
    )

    res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    data = res.json()
    assert data["id"] == "uuid-user-rs256"
    assert data["email"] == "rs256@example.com"
