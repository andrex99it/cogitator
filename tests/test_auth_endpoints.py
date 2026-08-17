"""Unit tests for the /api/auth/* endpoints."""

from datetime import datetime, timedelta, timezone

import httpx
import jwt

from .conftest import FakeResponse


def cookie_header_values(response):
    return "; ".join(response.headers.get_list("set-cookie"))


async def test_root_endpoint(client):
    async with client as http:
        response = await http.get("/api/")
    assert response.status_code == 200
    assert response.json() == {"message": "FiveM Server Monitor API - COGITATOR ONLINE"}


async def test_register_requires_authentication(client):
    async with client as http:
        response = await http.post(
            "/api/auth/register", json={"email": "new@example.com", "password": "pw", "name": "New"}
        )
    assert response.status_code == 401


async def test_register_requires_admin_role(client, make_user):
    _, headers = await make_user(role="user")
    async with client as http:
        response = await http.post(
            "/api/auth/register",
            json={"email": "new@example.com", "password": "pw", "name": "New"},
            headers=headers,
        )
    assert response.status_code == 403


async def test_register_creates_user_with_default_role(client, db, make_user, server):
    _, headers = await make_user(email="boss@example.com", role="admin")
    async with client as http:
        response = await http.post(
            "/api/auth/register",
            json={"email": "New@Example.Com", "password": "pw", "name": "New"},
            headers=headers,
        )

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "new@example.com"
    assert body["role"] == "user"

    stored = await db.users.find_one({"email": "new@example.com"})
    assert server.verify_password("pw", stored["password_hash"])


async def test_register_rejects_duplicate_email(client, make_user):
    _, headers = await make_user(email="boss@example.com", role="admin")
    await make_user(email="taken@example.com")
    async with client as http:
        response = await http.post(
            "/api/auth/register",
            json={"email": "taken@example.com", "password": "pw", "name": "Dup"},
            headers=headers,
        )
    assert response.status_code == 400
    assert response.json()["detail"] == "Email already registered"


async def test_register_rejects_invalid_email(client, make_user):
    _, headers = await make_user(email="boss@example.com", role="admin")
    async with client as http:
        response = await http.post(
            "/api/auth/register",
            json={"email": "not-an-email", "password": "pw", "name": "New"},
            headers=headers,
        )
    assert response.status_code == 422


async def test_login_success_sets_token_cookies(client, make_user):
    user_id, _ = await make_user(email="pilot@example.com", password="secret", name="Pilot")
    async with client as http:
        response = await http.post(
            "/api/auth/login", json={"email": "Pilot@Example.Com", "password": "secret"}
        )

    assert response.status_code == 200
    assert response.json() == {
        "id": user_id,
        "email": "pilot@example.com",
        "name": "Pilot",
        "role": "user",
    }
    cookies = cookie_header_values(response)
    assert "access_token=" in cookies
    assert "refresh_token=" in cookies
    assert "HttpOnly" in cookies


async def test_login_with_unknown_email_records_attempt(client, db):
    async with client as http:
        response = await http.post(
            "/api/auth/login", json={"email": "ghost@example.com", "password": "pw"}
        )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid credentials"
    attempt = await db.login_attempts.find_one({})
    assert attempt["count"] == 1


async def test_login_with_wrong_password_records_attempt(client, db, make_user):
    await make_user(email="pilot@example.com", password="secret")
    async with client as http:
        response = await http.post(
            "/api/auth/login", json={"email": "pilot@example.com", "password": "wrong"}
        )

    assert response.status_code == 401
    attempt = await db.login_attempts.find_one({})
    assert attempt["count"] == 1


async def test_login_clears_attempts_on_success(client, db, make_user):
    await make_user(email="pilot@example.com", password="secret")
    async with client as http:
        await http.post("/api/auth/login", json={"email": "pilot@example.com", "password": "bad"})
        response = await http.post(
            "/api/auth/login", json={"email": "pilot@example.com", "password": "secret"}
        )

    assert response.status_code == 200
    assert await db.login_attempts.count_documents({}) == 0


async def test_login_is_blocked_while_locked_out(client, db, make_user):
    await make_user(email="pilot@example.com", password="secret")
    async with client as http:
        for _ in range(5):
            await http.post(
                "/api/auth/login", json={"email": "pilot@example.com", "password": "bad"}
            )
        response = await http.post(
            "/api/auth/login", json={"email": "pilot@example.com", "password": "secret"}
        )

    assert response.status_code == 429
    assert response.json()["detail"] == "Too many failed attempts. Try again later."


async def test_logout_clears_cookies(client):
    async with client as http:
        response = await http.post("/api/auth/logout")

    assert response.status_code == 200
    assert response.json() == {"message": "Logged out successfully"}
    cookies = cookie_header_values(response)
    assert "access_token=" in cookies
    assert "refresh_token=" in cookies


async def test_me_returns_current_user(client, make_user):
    user_id, headers = await make_user(email="me@example.com", name="Me")
    async with client as http:
        response = await http.get("/api/auth/me", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == user_id
    assert body["email"] == "me@example.com"
    assert "password_hash" not in body


async def test_me_requires_token(client):
    async with client as http:
        response = await http.get("/api/auth/me")
    assert response.status_code == 401


async def test_refresh_requires_cookie(client):
    async with client as http:
        response = await http.post("/api/auth/refresh")
    assert response.status_code == 401
    assert response.json()["detail"] == "No refresh token"


async def test_refresh_rejects_access_token(client, server, make_user):
    user_id, _ = await make_user()
    token = server.create_access_token(user_id, "user@example.com", "user")
    async with client as http:
        response = await http.post("/api/auth/refresh", cookies={"refresh_token": token})
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid token type"


async def test_refresh_rejects_expired_token(client, server, make_user):
    user_id, _ = await make_user()
    token = jwt.encode(
        {
            "sub": user_id,
            "type": "refresh",
            "exp": datetime.now(timezone.utc) - timedelta(seconds=1),
        },
        server.get_jwt_secret(),
        algorithm=server.JWT_ALGORITHM,
    )
    async with client as http:
        response = await http.post("/api/auth/refresh", cookies={"refresh_token": token})
    assert response.status_code == 401
    assert response.json()["detail"] == "Refresh token expired"


async def test_refresh_rejects_tampered_token(client):
    async with client as http:
        response = await http.post("/api/auth/refresh", cookies={"refresh_token": "garbage"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid refresh token"


async def test_refresh_rejects_deleted_user(client, server):
    token = server.create_refresh_token("507f1f77bcf86cd799439011")
    async with client as http:
        response = await http.post("/api/auth/refresh", cookies={"refresh_token": token})
    assert response.status_code == 401
    assert response.json()["detail"] == "User not found"


async def test_refresh_issues_new_access_token(client, server, make_user):
    user_id, _ = await make_user(email="refresh@example.com")
    token = server.create_refresh_token(user_id)
    async with client as http:
        response = await http.post("/api/auth/refresh", cookies={"refresh_token": token})

    assert response.status_code == 200
    assert response.json() == {"message": "Token refreshed"}
    assert "access_token=" in cookie_header_values(response)


async def test_forgot_password_creates_token_for_known_user(client, db, make_user):
    user_id, _ = await make_user(email="known@example.com")
    async with client as http:
        response = await http.post("/api/auth/forgot-password", json={"email": "Known@Example.Com"})

    assert response.status_code == 200
    assert response.json() == {"message": "If email exists, reset link has been sent"}
    reset = await db.password_reset_tokens.find_one({"user_id": user_id})
    assert reset["used"] is False


async def test_forgot_password_hides_unknown_user(client, db):
    async with client as http:
        response = await http.post("/api/auth/forgot-password", json={"email": "ghost@example.com"})

    assert response.status_code == 200
    assert response.json() == {"message": "If email exists, reset link has been sent"}
    assert await db.password_reset_tokens.count_documents({}) == 0


async def test_reset_password_rejects_unknown_token(client):
    async with client as http:
        response = await http.post(
            "/api/auth/reset-password", json={"token": "nope", "new_password": "pw"}
        )
    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid or expired token"


async def test_reset_password_rejects_used_token(client, db, make_user):
    user_id, _ = await make_user()
    await db.password_reset_tokens.insert_one(
        {
            "token": "tok",
            "user_id": user_id,
            "expires_at": datetime.now(timezone.utc) + timedelta(hours=1),
            "used": True,
        }
    )
    async with client as http:
        response = await http.post(
            "/api/auth/reset-password", json={"token": "tok", "new_password": "pw"}
        )
    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid or expired token"


async def test_reset_password_rejects_expired_token(client, db, make_user):
    user_id, _ = await make_user()
    await db.password_reset_tokens.insert_one(
        {
            "token": "tok",
            "user_id": user_id,
            "expires_at": (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(),
            "used": False,
        }
    )
    async with client as http:
        response = await http.post(
            "/api/auth/reset-password", json={"token": "tok", "new_password": "pw"}
        )
    assert response.status_code == 400
    assert response.json()["detail"] == "Token expired"


async def test_reset_password_updates_hash_and_marks_token_used(client, db, server, make_user):
    user_id, _ = await make_user(email="reset@example.com", password="old")
    await db.password_reset_tokens.insert_one(
        {
            "token": "tok",
            "user_id": user_id,
            "expires_at": datetime.now(timezone.utc) + timedelta(hours=1),
            "used": False,
        }
    )
    async with client as http:
        response = await http.post(
            "/api/auth/reset-password", json={"token": "tok", "new_password": "brand-new"}
        )

    assert response.status_code == 200
    stored = await db.users.find_one({"email": "reset@example.com"})
    assert server.verify_password("brand-new", stored["password_hash"])
    assert (await db.password_reset_tokens.find_one({"token": "tok"}))["used"] is True


async def test_google_callback_logs_in_existing_user(client, fake_http, make_user):
    user_id, _ = await make_user(email="google@example.com", name="Google User")
    fake_http(
        lambda url: FakeResponse(
            200, {"email": "Google@Example.Com", "name": "Ignored", "picture": "pic.png"}
        )
    )

    async with client as http:
        response = await http.post("/api/auth/google/callback", json={"session_id": "sid"})

    assert response.status_code == 200
    assert response.json() == {
        "id": user_id,
        "email": "google@example.com",
        "name": "Google User",
        "role": "user",
        "picture": "pic.png",
    }
    assert "access_token=" in cookie_header_values(response)


async def test_google_callback_rejects_invalid_session(client, fake_http):
    fake_http(lambda url: FakeResponse(401))
    async with client as http:
        response = await http.post("/api/auth/google/callback", json={"session_id": "sid"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid session"


async def test_google_callback_rejects_unregistered_account(client, fake_http):
    fake_http(lambda url: FakeResponse(200, {"email": "stranger@example.com"}))
    async with client as http:
        response = await http.post("/api/auth/google/callback", json={"session_id": "sid"})
    assert response.status_code == 403
    assert "Contact an administrator" in response.json()["detail"]


async def test_google_callback_reports_transport_failure(client, fake_http):
    def _fail(url):
        raise httpx.ConnectError("no route")

    fake_http(_fail)
    async with client as http:
        response = await http.post("/api/auth/google/callback", json={"session_id": "sid"})
    assert response.status_code == 500
    assert response.json()["detail"] == "Authentication service error"
