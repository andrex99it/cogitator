"""Unit tests for the cross-server player search endpoint."""

from .conftest import FakeResponse


def payload(players, hostname="^2Alpha ^7Server", max_clients=64):
    return {
        "Data": {
            "hostname": hostname,
            "svMaxclients": max_clients,
            "players": players,
        }
    }


PLAYER = {
    "id": 3,
    "name": "Commissar Steam Name",
    "ping": 25,
    "identifiers": [
        "discord:998877",
        "license:LICENSE-A",
        "license2:HWID-B",
        "fivem:FIVEM-C",
        "live:LIVE-D",
        "xbl:XBL-E",
        "steam:STEAM-F",
        "ip:1.1.1.1",
    ],
}


async def test_search_requires_authentication(client):
    async with client as http:
        response = await http.post("/api/search/players", json={"discord": "1"})
    assert response.status_code == 401


async def test_search_without_monitored_servers(client, make_user):
    _, headers = await make_user()

    async with client as http:
        response = await http.post(
            "/api/search/players", json={"discord": "998877"}, headers=headers
        )

    assert response.status_code == 200
    body = response.json()
    assert body["total_servers_scanned"] == 0
    assert body["total_matches"] == 0
    assert body["results"] == []
    assert body["query"]["discord"] == "998877"


async def test_search_matches_discord_and_reports_metadata(client, db, make_user, fake_http):
    _, headers = await make_user()
    await db.servers.insert_one({"server_id": "abc", "name": "Alpha", "status": "online"})
    fake_http(lambda url: FakeResponse(200, payload([PLAYER])))

    async with client as http:
        response = await http.post("/api/search/players", json={"discord": "9988"}, headers=headers)

    body = response.json()
    assert body["total_servers_scanned"] == 1
    assert body["servers_with_identifiers"] == 1
    assert body["total_matches"] == 1

    result = body["results"][0]
    assert result["server_id"] == "abc"
    assert result["server_name"] == "Alpha Server"
    assert result["player_id"] == 3
    assert result["player_name"] == "Commissar Steam Name"
    assert result["ping"] == 25
    assert result["matched_fields"] == ["discord"]
    assert result["identifiers"]["steam"] == "STEAM-F"
    assert result["identifiers"]["license2"] == "HWID-B"


async def test_search_is_case_insensitive_and_collects_all_matched_fields(
    client, db, make_user, fake_http
):
    _, headers = await make_user()
    await db.servers.insert_one({"server_id": "abc"})
    fake_http(lambda url: FakeResponse(200, payload([PLAYER])))

    async with client as http:
        response = await http.post(
            "/api/search/players",
            json={
                "discord": "998877",
                "xbox": "xbl-e",
                "steam": "steam-f",
                "steam_name": "commissar",
                "license": "license-a",
                "fivem": "fivem-c",
                "hwid": "hwid-b",
            },
            headers=headers,
        )

    matched = response.json()["results"][0]["matched_fields"]
    assert matched == [
        "discord",
        "xbox/live",
        "steam",
        "steam_name",
        "license",
        "fivem",
        "hwid/license2",
    ]


async def test_search_falls_back_to_live_and_license2(client, db, make_user, fake_http):
    _, headers = await make_user()
    await db.servers.insert_one({"server_id": "abc"})
    player = {"id": 1, "name": "P", "identifiers": ["live:LIVE-D", "license2:HWID-B"]}
    fake_http(lambda url: FakeResponse(200, payload([player])))

    async with client as http:
        response = await http.post(
            "/api/search/players", json={"xbox": "live-d", "license": "hwid-b"}, headers=headers
        )

    assert response.json()["results"][0]["matched_fields"] == ["xbox/live", "license"]


async def test_search_reports_no_match(client, db, make_user, fake_http):
    _, headers = await make_user()
    await db.servers.insert_one({"server_id": "abc"})
    fake_http(lambda url: FakeResponse(200, payload([PLAYER])))

    async with client as http:
        response = await http.post(
            "/api/search/players", json={"discord": "nobody"}, headers=headers
        )

    body = response.json()
    assert body["total_matches"] == 0
    assert body["total_servers_scanned"] == 1


async def test_search_ignores_servers_without_identifiers(client, db, make_user, fake_http):
    _, headers = await make_user()
    await db.servers.insert_one({"server_id": "abc"})
    fake_http(lambda url: FakeResponse(200, payload([{"id": 1, "name": "P", "identifiers": []}])))

    async with client as http:
        response = await http.post("/api/search/players", json={"discord": "1"}, headers=headers)

    assert response.json()["servers_with_identifiers"] == 0


async def test_search_skips_documents_without_server_id(client, db, make_user, fake_http):
    _, headers = await make_user()
    await db.servers.insert_many([{"name": "broken"}, {"server_id": "abc"}])
    fake = fake_http(lambda url: FakeResponse(200, payload([PLAYER])))

    async with client as http:
        response = await http.post(
            "/api/search/players", json={"discord": "998877"}, headers=headers
        )

    assert len(fake.requests) == 1
    assert response.json()["total_servers_scanned"] == 1


async def test_search_skips_servers_returning_errors(client, db, make_user, fake_http):
    _, headers = await make_user()
    await db.servers.insert_many([{"server_id": "bad"}, {"server_id": "good"}])

    def _handler(url):
        if url.endswith("/bad"):
            return FakeResponse(503)
        return FakeResponse(200, payload([PLAYER]))

    fake_http(_handler)

    async with client as http:
        response = await http.post(
            "/api/search/players", json={"discord": "998877"}, headers=headers
        )

    body = response.json()
    assert body["total_servers_scanned"] == 2
    assert body["total_matches"] == 1


async def test_search_continues_after_transport_failure(client, db, make_user, fake_http):
    _, headers = await make_user()
    await db.servers.insert_many([{"server_id": "boom"}, {"server_id": "good"}])

    def _handler(url):
        if url.endswith("/boom"):
            raise ValueError("connection reset")
        return FakeResponse(200, payload([PLAYER]))

    fake_http(_handler)

    async with client as http:
        response = await http.post(
            "/api/search/players", json={"discord": "998877"}, headers=headers
        )

    body = response.json()
    assert body["total_servers_scanned"] == 1
    assert body["total_matches"] == 1


async def test_search_falls_back_to_stored_server_name(client, db, make_user, fake_http):
    _, headers = await make_user()
    await db.servers.insert_one({"server_id": "abc", "name": "Stored Name"})
    fake_http(lambda url: FakeResponse(200, {"Data": {"players": [PLAYER]}}))

    async with client as http:
        response = await http.post(
            "/api/search/players", json={"discord": "998877"}, headers=headers
        )

    assert response.json()["results"][0]["server_name"] == "Stored Name"
