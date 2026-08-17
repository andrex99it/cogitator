"""Unit tests for password hashing, JWT handling and the auth dependencies."""

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi import HTTPException


class FakeRequest:
    def __init__(self, cookies=None, headers=None):
        self.cookies = cookies or {}
        self.headers = headers or {}


def test_hash_password_round_trip(server):
    hashed = server.hash_password("correct horse")
    assert hashed != "correct horse"
    assert server.verify_password("correct horse", hashed)
    assert not server.verify_password("wrong horse", hashed)


def test_hash_password_uses_new_salt_each_call(server):
    assert server.hash_password("pw") != server.hash_password("pw")


def test_create_access_token_payload(server):
    token = server.create_access_token("user-1", "a@b.c", "admin")
    payload = jwt.decode(token, server.get_jwt_secret(), algorithms=[server.JWT_ALGORITHM])
    assert payload["sub"] == "user-1"
    assert payload["email"] == "a@b.c"
    assert payload["role"] == "admin"
    assert payload["type"] == "access"


def test_create_refresh_token_payload(server):
    token = server.create_refresh_token("user-1")
    payload = jwt.decode(token, server.get_jwt_secret(), algorithms=[server.JWT_ALGORITHM])
    assert payload["sub"] == "user-1"
    assert payload["type"] == "refresh"
    assert payload["exp"] > (datetime.now(timezone.utc) + timedelta(days=6)).timestamp()


async def test_get_current_user_without_token(server):
    with pytest.raises(HTTPException) as exc:
        await server.get_current_user(FakeRequest())
    assert exc.value.status_code == 401
    assert exc.value.detail == "Not authenticated"


async def test_get_current_user_ignores_non_bearer_header(server):
    with pytest.raises(HTTPException) as exc:
        await server.get_current_user(FakeRequest(headers={"Authorization": "Basic abc"}))
    assert exc.value.status_code == 401


async def test_get_current_user_from_cookie(server, make_user):
    user_id, headers = await make_user(email="cookie@example.com")
    token = headers["Authorization"].removeprefix("Bearer ")
    user = await server.get_current_user(FakeRequest(cookies={"access_token": token}))
    assert user["id"] == user_id
    assert user["email"] == "cookie@example.com"
    assert "password_hash" not in user


async def test_get_current_user_from_bearer_header(server, make_user):
    user_id, headers = await make_user(email="bearer@example.com")
    user = await server.get_current_user(FakeRequest(headers=headers))
    assert user["id"] == user_id


async def test_get_current_user_rejects_refresh_token(server, make_user):
    user_id, _ = await make_user()
    token = server.create_refresh_token(user_id)
    with pytest.raises(HTTPException) as exc:
        await server.get_current_user(FakeRequest(cookies={"access_token": token}))
    assert exc.value.detail == "Invalid token type"


async def test_get_current_user_rejects_expired_token(server, make_user):
    user_id, _ = await make_user()
    token = jwt.encode(
        {
            "sub": user_id,
            "type": "access",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        server.get_jwt_secret(),
        algorithm=server.JWT_ALGORITHM,
    )
    with pytest.raises(HTTPException) as exc:
        await server.get_current_user(FakeRequest(cookies={"access_token": token}))
    assert exc.value.detail == "Token expired"


async def test_get_current_user_rejects_bad_signature(server, make_user):
    user_id, _ = await make_user()
    token = jwt.encode({"sub": user_id, "type": "access"}, "other-secret", algorithm="HS256")
    with pytest.raises(HTTPException) as exc:
        await server.get_current_user(FakeRequest(cookies={"access_token": token}))
    assert exc.value.detail == "Invalid token"


async def test_get_current_user_rejects_unknown_user(server):
    token = server.create_access_token("507f1f77bcf86cd799439011", "ghost@example.com", "user")
    with pytest.raises(HTTPException) as exc:
        await server.get_current_user(FakeRequest(cookies={"access_token": token}))
    assert exc.value.detail == "User not found"


async def test_get_current_user_optional_returns_none_when_anonymous(server):
    assert await server.get_current_user_optional(FakeRequest()) is None


async def test_get_current_user_optional_returns_user(server, make_user):
    user_id, headers = await make_user(email="optional@example.com")
    user = await server.get_current_user_optional(FakeRequest(headers=headers))
    assert user["id"] == user_id


async def test_require_admin_rejects_regular_user(server, make_user):
    _, headers = await make_user(role="user")
    with pytest.raises(HTTPException) as exc:
        await server.require_admin(FakeRequest(headers=headers))
    assert exc.value.status_code == 403


async def test_require_admin_allows_admin(server, make_user):
    user_id, headers = await make_user(email="admin@example.com", role="admin")
    user = await server.require_admin(FakeRequest(headers=headers))
    assert user["id"] == user_id
    assert user["role"] == "admin"
