"""Unit tests for the FiveM payload parsing helpers and fetch logic."""

import httpx

from .conftest import FIVEM_PAYLOAD, FakeResponse


def test_extract_identifiers_without_data_section(server):
    assert server.extract_identifiers({}) == {
        "discord": None,
        "license_id": None,
        "xbl": None,
    }


def test_extract_identifiers_from_vars(server):
    identifiers = server.extract_identifiers({"Data": {"vars": {"Discord": "guild-invite"}}})
    assert identifiers["discord"] == "guild-invite"


def test_extract_identifiers_falls_back_to_lowercase_vars_key(server):
    identifiers = server.extract_identifiers({"Data": {"vars": {"discord": "lower"}}})
    assert identifiers["discord"] == "lower"


def test_extract_identifiers_from_owner_list(server):
    identifiers = server.extract_identifiers(
        {"Data": {"owner": ["discord:d1", "license:l1", "xbl:x1", 42]}}
    )
    assert identifiers == {"discord": "d1", "license_id": "l1", "xbl": "x1"}


def test_extract_identifiers_prefers_vars_discord_over_owner(server):
    identifiers = server.extract_identifiers(
        {"Data": {"vars": {"Discord": "from-vars"}, "owner": ["discord:from-owner"]}}
    )
    assert identifiers["discord"] == "from-vars"


def test_extract_identifiers_prefers_owner_avatar_list(server):
    identifiers = server.extract_identifiers(
        {"Data": {"ownerAvatar": ["license:avatar"], "owner": ["license:owner"]}}
    )
    assert identifiers["license_id"] == "avatar"


def test_extract_identifiers_tolerates_non_dict_vars(server):
    identifiers = server.extract_identifiers({"Data": {"vars": "not-a-dict"}})
    assert identifiers["discord"] is None


def test_extract_full_server_data_rejects_invalid_structure(server):
    assert server.extract_full_server_data({"unexpected": True}) == {
        "status": "error",
        "error": "Invalid response structure",
    }


def test_extract_full_server_data_maps_all_fields(server):
    data = server.extract_full_server_data(FIVEM_PAYLOAD)

    assert data["status"] == "online"
    assert data["endpoint"] == "1.2.3.4:30120"
    assert data["hostname"] == "^1Grimdark ^7Server"
    assert data["hostname_clean"] == "Grimdark Server"
    assert data["gametype"] == "Roleplay"
    assert data["mapname"] == "San Andreas"
    assert data["clients"] == 42
    assert data["sv_maxclients"] == 64  # falls back to the svMaxclients spelling
    assert data["server_version"] == "FXServer v1.0"
    assert data["enhanced_host_support"] is True
    assert data["license_id"] == "lic-1"
    assert data["xbl"] == "xbl-1"
    assert data["project_name"] == "Cogitator"
    assert data["txAdmin_version"] == "7.0.0"
    assert data["resources_count"] == 2
    assert data["all_vars"]["locale"] == "en-US"


def test_extract_full_server_data_uses_defaults_for_missing_fields(server):
    data = server.extract_full_server_data({"Data": {}})

    assert data["hostname"] == "Unknown"
    assert data["hostname_clean"] == "Unknown"
    assert data["gametype"] == "Unknown"
    assert data["clients"] == 0
    assert data["sv_maxclients"] == 0
    assert data["discord"] == "N/A"
    assert data["license_id"] == "N/A"
    assert data["xbl"] == "N/A"
    assert data["resources"] == []
    assert data["all_vars"] == {}


def test_extract_full_server_data_prefers_sv_maxclients(server):
    data = server.extract_full_server_data({"Data": {"sv_maxclients": 32, "svMaxclients": 64}})
    assert data["sv_maxclients"] == 32


async def test_fetch_server_data_online(server, fake_http):
    fake = fake_http(lambda url: FakeResponse(200, FIVEM_PAYLOAD))

    data = await server.fetch_server_data("abc123")

    assert fake.requests[0]["url"].endswith("/abc123")
    assert data["status"] == "online"
    assert data["name"] == "Grimdark Server"
    assert data["players"] == 42
    assert data["max_players"] == 64
    assert data["game_type"] == "Roleplay"
    assert data["ping"] == 0
    assert data["full_data"]["endpoint"] == "1.2.3.4:30120"


async def test_fetch_server_data_falls_back_to_raw_hostname(server, fake_http):
    fake_http(lambda url: FakeResponse(200, {"Data": {"hostname": "^1^1"}}))
    data = await server.fetch_server_data("abc123")
    assert data["name"] == "^1^1"


async def test_fetch_server_data_not_found(server, fake_http):
    fake_http(lambda url: FakeResponse(404))
    assert await server.fetch_server_data("nope") == {
        "status": "not_found",
        "error": "Server not found",
    }


async def test_fetch_server_data_http_error(server, fake_http):
    fake_http(lambda url: FakeResponse(503))
    assert await server.fetch_server_data("x") == {"status": "error", "error": "HTTP 503"}


async def test_fetch_server_data_timeout(server, fake_http):
    def _timeout(url):
        raise httpx.TimeoutException("too slow")

    fake_http(_timeout)
    assert await server.fetch_server_data("x") == {
        "status": "timeout",
        "error": "Connection timeout",
    }


async def test_fetch_server_data_unexpected_error(server, fake_http):
    def _boom(url):
        raise ValueError("broken payload")

    fake_http(_boom)
    assert await server.fetch_server_data("x") == {"status": "error", "error": "broken payload"}
