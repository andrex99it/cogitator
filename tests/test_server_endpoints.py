"""Unit tests for the monitored-server endpoints."""

from datetime import datetime, timezone

import httpx

from .conftest import FIVEM_PAYLOAD, FakeResponse


async def test_add_server_requires_authentication(client):
    async with client as http:
        response = await http.post("/api/servers", json={"server_id": "abc"})
    assert response.status_code == 401


async def test_add_server_stores_server_and_first_snapshot(client, db, make_user, fake_http):
    _, headers = await make_user()
    fake_http(lambda url: FakeResponse(200, FIVEM_PAYLOAD))

    async with client as http:
        response = await http.post("/api/servers", json={"server_id": "abc"}, headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["server_id"] == "abc"
    assert body["name"] == "Grimdark Server"
    assert body["players"] == 42
    assert body["status"] == "online"

    stored = await db.servers.find_one({"server_id": "abc"})
    assert stored["id"] == body["id"]
    assert isinstance(stored["created_at"], str)
    assert await db.server_snapshots.count_documents({"server_id": "abc"}) == 1


async def test_add_server_rejects_duplicate(client, db, make_user, fake_http):
    _, headers = await make_user()
    fake_http(lambda url: FakeResponse(200, FIVEM_PAYLOAD))
    await db.servers.insert_one({"server_id": "abc"})

    async with client as http:
        response = await http.post("/api/servers", json={"server_id": "abc"}, headers=headers)

    assert response.status_code == 400
    assert response.json()["detail"] == "Server already being monitored"


async def test_add_offline_server_is_still_tracked(client, db, make_user, fake_http):
    _, headers = await make_user()
    fake_http(lambda url: FakeResponse(404))

    async with client as http:
        response = await http.post("/api/servers", json={"server_id": "abc"}, headers=headers)

    assert response.status_code == 200
    assert response.json()["status"] == "not_found"
    assert response.json()["players"] == 0


async def test_get_servers(client, db, make_user):
    _, headers = await make_user()
    now = datetime.now(timezone.utc).isoformat()
    await db.servers.insert_one(
        {
            "id": "uuid-1",
            "server_id": "abc",
            "name": "Server",
            "players": 3,
            "max_players": 10,
            "ping": 0,
            "status": "online",
            "last_updated": now,
            "created_at": now,
        }
    )

    async with client as http:
        response = await http.get("/api/servers", headers=headers)

    assert response.status_code == 200
    assert [server["server_id"] for server in response.json()] == ["abc"]


async def test_delete_server_removes_snapshots(client, db, make_user):
    _, headers = await make_user()
    await db.servers.insert_one({"server_id": "abc"})
    await db.server_snapshots.insert_many(
        [{"server_id": "abc"}, {"server_id": "abc"}, {"server_id": "other"}]
    )

    async with client as http:
        response = await http.delete("/api/servers/abc", headers=headers)

    assert response.status_code == 200
    assert await db.servers.count_documents({"server_id": "abc"}) == 0
    assert await db.server_snapshots.count_documents({"server_id": "abc"}) == 0
    assert await db.server_snapshots.count_documents({"server_id": "other"}) == 1


async def test_delete_unknown_server(client, make_user):
    _, headers = await make_user()
    async with client as http:
        response = await http.delete("/api/servers/missing", headers=headers)
    assert response.status_code == 404


async def test_get_server_players_parses_identifiers(client, make_user, fake_http):
    _, headers = await make_user()
    fake_http(lambda url: FakeResponse(200, FIVEM_PAYLOAD))

    async with client as http:
        response = await http.get("/api/servers/abc/players", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["server_id"] == "abc"
    assert body["server_name"] == "^1Grimdark ^7Server"
    assert body["total_players"] == 2
    assert body["max_players"] == 64
    assert [player["id"] for player in body["players"]] == [1, 2]

    guardsman = body["players"][1]
    assert guardsman["name"] == "Guardsman"
    assert guardsman["ping"] == 30
    assert guardsman["discord"] == "111"
    assert guardsman["license"] == "aaa"
    assert guardsman["license2"] == "bbb"
    assert guardsman["fivem"] == "222"
    assert guardsman["live"] == "333"
    assert guardsman["xbl"] == "444"
    assert guardsman["steam"] == "555"
    assert guardsman["ip"] == "9.9.9.9"

    inquisitor = body["players"][0]
    assert inquisitor["discord"] is None
    assert inquisitor["endpoint"] == ""


async def test_get_server_players_unknown_server(client, make_user, fake_http):
    _, headers = await make_user()
    fake_http(lambda url: FakeResponse(404))

    async with client as http:
        response = await http.get("/api/servers/abc/players", headers=headers)

    assert response.status_code == 404
    assert response.json()["detail"] == "Server not found on FiveM network"


async def test_get_server_players_propagates_upstream_error(client, make_user, fake_http):
    _, headers = await make_user()
    fake_http(lambda url: FakeResponse(502))

    async with client as http:
        response = await http.get("/api/servers/abc/players", headers=headers)

    assert response.status_code == 502
    assert response.json()["detail"] == "FiveM API error: 502"


async def test_get_server_players_timeout(client, make_user, fake_http):
    _, headers = await make_user()

    def _timeout(url):
        raise httpx.TimeoutException("slow")

    fake_http(_timeout)

    async with client as http:
        response = await http.get("/api/servers/abc/players", headers=headers)

    assert response.status_code == 504
    assert response.json()["detail"] == "Connection to FiveM API timed out"


async def test_get_server_players_unexpected_error(client, make_user, fake_http):
    _, headers = await make_user()

    def _boom(url):
        raise ValueError("bad json")

    fake_http(_boom)

    async with client as http:
        response = await http.get("/api/servers/abc/players", headers=headers)

    assert response.status_code == 500
    assert response.json()["detail"] == "bad json"


async def test_get_server_full_data(client, make_user, fake_http):
    _, headers = await make_user()
    fake_http(lambda url: FakeResponse(200, FIVEM_PAYLOAD))

    async with client as http:
        response = await http.get("/api/servers/abc/full", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "online"
    assert body["extracted_data"]["hostname_clean"] == "Grimdark Server"
    assert body["raw_api_response"] == FIVEM_PAYLOAD


async def test_get_server_full_data_not_found(client, make_user, fake_http):
    _, headers = await make_user()
    fake_http(lambda url: FakeResponse(404))

    async with client as http:
        response = await http.get("/api/servers/abc/full", headers=headers)

    assert response.status_code == 404


async def test_get_server_full_data_upstream_error(client, make_user, fake_http):
    _, headers = await make_user()
    fake_http(lambda url: FakeResponse(500))

    async with client as http:
        response = await http.get("/api/servers/abc/full", headers=headers)

    assert response.status_code == 500
    assert response.json()["detail"] == "FiveM API error: 500"


async def test_get_server_full_data_timeout(client, make_user, fake_http):
    _, headers = await make_user()

    def _timeout(url):
        raise httpx.TimeoutException("slow")

    fake_http(_timeout)

    async with client as http:
        response = await http.get("/api/servers/abc/full", headers=headers)

    assert response.status_code == 504


async def test_get_server_history_returns_oldest_first(client, db, make_user):
    _, headers = await make_user()
    await db.server_snapshots.insert_many(
        [
            {
                "id": "s1",
                "server_id": "abc",
                "players": 1,
                "max_players": 10,
                "ping": 0,
                "status": "online",
                "timestamp": "2024-01-01T00:00:00+00:00",
            },
            {
                "id": "s2",
                "server_id": "abc",
                "players": 2,
                "max_players": 10,
                "ping": 0,
                "status": "online",
                "timestamp": "2024-01-02T00:00:00+00:00",
            },
        ]
    )

    async with client as http:
        response = await http.get("/api/servers/abc/history", headers=headers)

    assert response.status_code == 200
    assert [snapshot["id"] for snapshot in response.json()] == ["s1", "s2"]


async def test_get_server_history_honours_limit(client, db, make_user):
    _, headers = await make_user()
    await db.server_snapshots.insert_many(
        [
            {
                "id": f"s{index}",
                "server_id": "abc",
                "players": index,
                "max_players": 10,
                "ping": 0,
                "status": "online",
                "timestamp": f"2024-01-0{index}T00:00:00+00:00",
            }
            for index in range(1, 4)
        ]
    )

    async with client as http:
        response = await http.get("/api/servers/abc/history?limit=2", headers=headers)

    assert response.status_code == 200
    assert [snapshot["id"] for snapshot in response.json()] == ["s2", "s3"]


async def test_refresh_server_requires_tracked_server(client, make_user):
    _, headers = await make_user()
    async with client as http:
        response = await http.post("/api/servers/missing/refresh", headers=headers)
    assert response.status_code == 404
    assert response.json()["detail"] == "Server not being monitored"


async def test_refresh_server_returns_updated_document(client, db, make_user, fake_http):
    _, headers = await make_user()
    await db.servers.insert_one({"server_id": "abc", "status": "unknown", "players": 0})
    fake_http(lambda url: FakeResponse(200, FIVEM_PAYLOAD))

    async with client as http:
        response = await http.post("/api/servers/abc/refresh", headers=headers)

    assert response.status_code == 200
    assert response.json()["status"] == "online"
    assert response.json()["players"] == 42


async def test_refresh_all_servers(client, db, make_user, fake_http):
    _, headers = await make_user()
    await db.servers.insert_many([{"server_id": "a"}, {"server_id": "b"}])
    fake = fake_http(lambda url: FakeResponse(200, FIVEM_PAYLOAD))

    async with client as http:
        response = await http.post("/api/servers/refresh-all", headers=headers)

    assert response.status_code == 200
    assert response.json() == {"message": "All servers refreshed"}
    assert len(fake.requests) == 2


async def test_system_status(client, db, server, make_user):
    _, headers = await make_user()
    await db.servers.insert_one({"server_id": "abc"})
    await db.server_snapshots.insert_many([{"server_id": "abc"}, {"server_id": "abc"}])

    async with client as http:
        response = await http.get("/api/system/status", headers=headers)

    assert response.status_code == 200
    assert response.json() == {
        "status": "OPERATIONAL",
        "servers_monitored": 1,
        "total_snapshots": 2,
        "update_interval": "5 minutes",
        "background_task": server.background_task_running,
    }


async def test_system_status_requires_authentication(client):
    async with client as http:
        response = await http.get("/api/system/status")
    assert response.status_code == 401
