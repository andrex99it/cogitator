"""Unit tests for the startup/shutdown hooks and the background update loop."""

import asyncio
import builtins
import os


async def test_background_update_loop_marks_task_as_running(server, monkeypatch):
    calls = []

    async def _update_all():
        calls.append("run")
        raise asyncio.CancelledError

    monkeypatch.setattr(server, "update_all_servers", _update_all)
    monkeypatch.setattr(server, "background_task_running", False)

    try:
        await server.background_update_loop()
    except asyncio.CancelledError:
        pass

    assert calls == ["run"]
    assert server.background_task_running is True


async def test_background_update_loop_survives_update_errors(server, monkeypatch):
    calls = []

    async def _update_all():
        calls.append("run")
        if len(calls) == 1:
            raise RuntimeError("upstream down")
        raise asyncio.CancelledError

    monkeypatch.setattr(server, "update_all_servers", _update_all)
    monkeypatch.setattr(server, "background_task_running", False)

    try:
        await server.background_update_loop()
    except asyncio.CancelledError:
        pass

    assert len(calls) == 2


async def test_startup_event_seeds_admin_writes_credentials_and_starts_loop(
    server, db, monkeypatch, tmp_path
):
    started = asyncio.Event()

    async def _loop():
        started.set()

    monkeypatch.setattr(server, "background_update_loop", _loop)
    monkeypatch.setattr(server.os, "makedirs", lambda path, exist_ok=False: None)

    credentials_file = tmp_path / "test_credentials.md"
    real_open = builtins.open

    def _open(file, *args, **kwargs):
        if str(file).startswith("/app/memory"):
            return real_open(credentials_file, *args, **kwargs)
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", _open)

    await server.startup_event()
    await asyncio.wait_for(started.wait(), timeout=1)

    monkeypatch.undo()

    assert await db.users.find_one({"role": "admin"}) is not None
    written = credentials_file.read_text()
    assert os.environ["ADMIN_EMAIL"] in written
    assert "POST /api/auth/login" in written


async def test_startup_event_tolerates_unwritable_credentials_path(server, monkeypatch):
    async def _loop():
        return None

    def _makedirs(path, exist_ok=False):
        raise PermissionError("read-only filesystem")

    monkeypatch.setattr(server, "background_update_loop", _loop)
    monkeypatch.setattr(server.os, "makedirs", _makedirs)

    await server.startup_event()  # must not raise


async def test_shutdown_closes_the_mongo_client(server, monkeypatch):
    closed = []

    class FakeClient:
        def close(self):
            closed.append(True)

    monkeypatch.setattr(server, "client", FakeClient())

    await server.shutdown_db_client()

    assert closed == [True]


async def test_get_server_full_data_unexpected_error(client, make_user, fake_http):
    _, headers = await make_user()

    class BrokenResponse:
        status_code = 200

        def json(self):
            raise ValueError("malformed payload")

    fake_http(lambda url: BrokenResponse())

    async with client as http:
        response = await http.get("/api/servers/abc/full", headers=headers)

    assert response.status_code == 500
    assert response.json()["detail"] == "malformed payload"


async def test_cors_allows_the_configured_frontend_origin(client, server):
    origin = server.frontend_url
    async with client as http:
        response = await http.options(
            "/api/",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
            },
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert response.headers["access-control-allow-credentials"] == "true"


async def test_cors_rejects_unknown_origin(client):
    async with client as http:
        response = await http.options(
            "/api/",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert "access-control-allow-origin" not in response.headers
