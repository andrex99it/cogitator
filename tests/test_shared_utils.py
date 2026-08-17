import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from auth_utils import (  # noqa: E402
    ACCESS_TOKEN_COOKIE,
    ACCESS_TOKEN_MAX_AGE,
    REFRESH_TOKEN_COOKIE,
    REFRESH_TOKEN_MAX_AGE,
    clear_auth_cookies,
    set_auth_cookies,
    to_utc_datetime,
)
import httpx  # noqa: E402

from fivem import (  # noqa: E402
    FIVEM_REQUEST_HEADERS,
    FiveMApiError,
    clean_hostname,
    extract_full_server_data,
    fetch_server_json,
    match_player,
    max_clients,
    parse_player_identifiers,
    parse_players,
)


class FakeResponse:
    """Minimal stand-in for a Starlette Response cookie jar."""

    def __init__(self):
        self.cookies = []
        self.deleted = []

    def set_cookie(self, **kwargs):
        self.cookies.append(kwargs)

    def delete_cookie(self, key, path=None):
        self.deleted.append((key, path))


def test_clean_hostname_strips_colour_codes():
    assert clean_hostname("^1Best ^3Server") == "Best Server"
    assert clean_hostname("") == ""
    assert clean_hostname(None) == ""


def test_parse_player_identifiers_prefers_license2_over_license():
    parsed = parse_player_identifiers([
        "discord:123",
        "license:abc",
        "license2:def",
        "steam:110000",
        42,
    ])
    assert parsed["discord"] == "123"
    assert parsed["license"] == "abc"
    assert parsed["license2"] == "def"
    assert parsed["steam"] == "110000"
    assert parsed["ip"] is None


def test_parse_player_identifiers_handles_non_list():
    assert parse_player_identifiers(None)["discord"] is None


def test_parse_players_normalises_and_sorts():
    players = parse_players([
        {"id": 2, "name": "Bravo", "ping": 30, "identifiers": ["steam:1"]},
        {"id": 1, "identifiers": []},
    ])
    assert [p["id"] for p in players] == [1, 2]
    assert players[0]["name"] == "Unknown"
    assert players[0]["ping"] == 0
    assert players[0]["endpoint"] == ""
    assert players[1]["steam"] == "1"
    assert players[1]["identifiers_raw"] == ["steam:1"]


@pytest.mark.parametrize("query,expected", [
    ({"discord": "12"}, ["discord"]),
    ({"xbox": "XB"}, ["xbox/live"]),
    ({"license": "AB"}, ["license"]),
    ({"hwid": "hw"}, ["hwid/license2"]),
    ({"steam_name": "nova"}, ["steam_name"]),
    ({"fivem": "nope"}, []),
    ({"discord": ""}, []),
])
def test_match_player(query, expected):
    player_ids = parse_player_identifiers([
        "discord:1234",
        "xbl:xbox-id",
        "license:abc",
        "license2:hwid-value",
    ])
    assert match_player(query, player_ids, "Nova Player") == expected


def test_match_player_reports_every_matching_field():
    player_ids = parse_player_identifiers(["discord:1234", "steam:110"])
    matched = match_player({"discord": "1234", "steam": "110"}, player_ids, "Nova")
    assert sorted(matched) == ["discord", "steam"]


def test_max_clients_falls_back_to_camel_case():
    assert max_clients({"sv_maxclients": 64}) == 64
    assert max_clients({"sv_maxclients": 0, "svMaxclients": 32}) == 32
    assert max_clients({}) == 0


def test_extract_full_server_data_requires_data_key():
    assert extract_full_server_data({}) == {
        "status": "error",
        "error": "Invalid response structure",
    }


def test_extract_full_server_data_maps_payload():
    extracted = extract_full_server_data({
        "EndPoint": "1.2.3.4:30120",
        "Data": {
            "hostname": "^2My Server",
            "clients": 12,
            "sv_maxclients": 48,
            "resources": ["a", "b"],
            "owner": ["discord:999", "license:lic", "xbl:xb"],
            "vars": {"sv_projectName": "Proj", "locale": "it-IT"},
        },
    })
    assert extracted["status"] == "online"
    assert extracted["endpoint"] == "1.2.3.4:30120"
    assert extracted["hostname_clean"] == "My Server"
    assert extracted["sv_maxclients"] == 48
    assert extracted["discord"] == "999"
    assert extracted["license_id"] == "lic"
    assert extracted["xbl"] == "xb"
    assert extracted["resources_count"] == 2
    assert extracted["project_name"] == "Proj"
    assert extracted["all_vars"]["locale"] == "it-IT"


def test_set_auth_cookies_uses_secure_defaults():
    response = FakeResponse()
    set_auth_cookies(response, "access", "refresh")

    assert [c["key"] for c in response.cookies] == [ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE]
    assert [c["max_age"] for c in response.cookies] == [ACCESS_TOKEN_MAX_AGE, REFRESH_TOKEN_MAX_AGE]
    for cookie in response.cookies:
        assert cookie["httponly"] is True
        assert cookie["secure"] is True
        assert cookie["samesite"] == "none"
        assert cookie["path"] == "/"


def test_set_auth_cookies_without_refresh_token():
    response = FakeResponse()
    set_auth_cookies(response, "access")
    assert [c["key"] for c in response.cookies] == [ACCESS_TOKEN_COOKIE]


def test_clear_auth_cookies():
    response = FakeResponse()
    clear_auth_cookies(response)
    assert response.deleted == [(ACCESS_TOKEN_COOKIE, "/"), (REFRESH_TOKEN_COOKIE, "/")]


def _fetch(handler):
    async def run():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            return await fetch_server_json("abc123", client)

    return asyncio.run(run())


def test_fetch_server_json_sends_browser_headers():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["headers"] = request.headers
        return httpx.Response(200, json={"Data": {"hostname": "srv"}})

    assert _fetch(handler) == {"Data": {"hostname": "srv"}}
    assert seen["url"].endswith("/abc123")
    assert seen["headers"]["referer"] == FIVEM_REQUEST_HEADERS["Referer"]


@pytest.mark.parametrize("status,expected_detail", [
    (404, "Server not found on FiveM network"),
    (503, "FiveM API error: 503"),
])
def test_fetch_server_json_maps_upstream_errors(status, expected_detail):
    with pytest.raises(FiveMApiError) as excinfo:
        _fetch(lambda request: httpx.Response(status))
    assert excinfo.value.status_code == status
    assert excinfo.value.upstream_status == status
    assert excinfo.value.detail == expected_detail


def test_fetch_server_json_maps_timeout():
    def handler(request):
        raise httpx.TimeoutException("timed out", request=request)

    with pytest.raises(FiveMApiError) as excinfo:
        _fetch(handler)
    assert excinfo.value.status_code == 504
    assert excinfo.value.upstream_status is None


def test_to_utc_datetime():
    aware = datetime(2024, 1, 1, tzinfo=timezone.utc)
    assert to_utc_datetime(aware) == aware
    assert to_utc_datetime(datetime(2024, 1, 1)) == aware
    assert to_utc_datetime("2024-01-01T00:00:00") == aware
    assert to_utc_datetime("2024-01-01T00:00:00+00:00") == aware
