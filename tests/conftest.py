"""Shared fixtures for the backend unit tests.

The backend module reads its MongoDB configuration from the environment at
import time, so the environment is prepared before ``backend.server`` is
imported. The real MongoDB client is then replaced by an in-memory mock so the
tests run without any external service.
"""

import os
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ.setdefault("DB_NAME", "cogitator_test")
os.environ.setdefault("JWT_SECRET", "test-secret-that-is-long-enough-for-hs256")
os.environ.setdefault("ADMIN_EMAIL", "admin@example.com")
os.environ.setdefault("ADMIN_PASSWORD", "admin-password")

import httpx  # noqa: E402
from bson import ObjectId  # noqa: E402
from mongomock_motor import AsyncMongoMockClient  # noqa: E402

from backend import server as server_module  # noqa: E402


@pytest.fixture
def server(monkeypatch):
    """The backend module with an in-memory database attached."""
    db = AsyncMongoMockClient()["cogitator_test"]
    monkeypatch.setattr(server_module, "db", db)
    return server_module


@pytest.fixture
def db(server):
    return server.db


@pytest.fixture
def client(server):
    """An ASGI client that does not run the app startup/shutdown hooks."""
    transport = httpx.ASGITransport(app=server.app)
    return httpx.AsyncClient(transport=transport, base_url="http://testserver")


@pytest.fixture
def make_user(db, server):
    """Insert a user and return ``(user_id, auth_headers)``."""

    async def _make_user(email="user@example.com", password="pw", role="user", name="Test User"):
        result = await db.users.insert_one(
            {
                "email": email,
                "password_hash": server.hash_password(password),
                "name": name,
                "role": role,
                "auth_provider": "email",
            }
        )
        user_id = str(result.inserted_id)
        token = server.create_access_token(user_id, email, role)
        return user_id, {"Authorization": f"Bearer {token}"}

    return _make_user


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}

    def json(self):
        return self._payload


class FakeAsyncClient:
    """Stand-in for ``httpx.AsyncClient`` recording the requests it receives.

    ``handler`` receives the requested url and returns a ``FakeResponse`` or
    raises to simulate a transport failure.
    """

    def __init__(self, handler):
        self._handler = handler
        self.requests = []

    def __call__(self, *args, **kwargs):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False

    async def get(self, url, headers=None, **kwargs):
        self.requests.append({"url": url, "headers": headers})
        return self._handler(url)


@pytest.fixture
def fake_http(server, monkeypatch):
    """Replace the httpx client used by the backend with a scripted fake."""

    def _install(handler):
        fake = FakeAsyncClient(handler)
        monkeypatch.setattr(server.httpx, "AsyncClient", fake)
        return fake

    return _install


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    """Keep the tests fast by removing the pacing sleeps between API calls."""

    async def _sleep(_seconds):
        return None

    monkeypatch.setattr("asyncio.sleep", _sleep)


def oid(value):
    return ObjectId(value)


FIVEM_PAYLOAD = {
    "EndPoint": "1.2.3.4:30120",
    "Data": {
        "hostname": "^1Grimdark ^7Server",
        "gametype": "Roleplay",
        "mapname": "San Andreas",
        "clients": 42,
        "svMaxclients": 64,
        "server": "FXServer v1.0",
        "enhancedHostSupport": True,
        "owner": ["discord:owner-1", "license:lic-1", "xbl:xbl-1"],
        "resources": ["chat", "spawnmanager"],
        "vars": {
            "sv_projectName": "Cogitator",
            "sv_projectDesc": "Grimdark RP",
            "locale": "en-US",
            "gamename": "gta5",
            "tags": "roleplay",
            "premium": "gold",
            "onesync_enabled": "true",
            "sv_enforceGameBuild": "2802",
            "sv_pureLevel": "1",
            "sv_scriptHookAllowed": "false",
            "sv_lan": "false",
            "txAdmin-version": "7.0.0",
            "banner_connecting": "connect.png",
            "banner_detail": "detail.png",
        },
        "players": [
            {
                "id": 2,
                "name": "Guardsman",
                "ping": 30,
                "endpoint": "5.6.7.8",
                "identifiers": [
                    "discord:111",
                    "license:aaa",
                    "license2:bbb",
                    "fivem:222",
                    "live:333",
                    "xbl:444",
                    "steam:555",
                    "ip:9.9.9.9",
                    12345,
                ],
            },
            {"id": 1, "name": "Inquisitor", "ping": 10, "identifiers": []},
        ],
    },
}
