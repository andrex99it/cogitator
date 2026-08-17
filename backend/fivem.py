"""Shared helpers for talking to the FiveM servers API and parsing its payloads."""

import logging
import re
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)

FIVEM_API_BASE = "https://servers-frontend.fivem.net/api/servers/single"
FIVEM_REQUEST_TIMEOUT = 15.0
FIVEM_REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Referer": "https://servers.fivem.net/",
}

PLAYER_IDENTIFIER_PREFIXES = (
    "discord",
    "license2",
    "license",
    "fivem",
    "live",
    "xbl",
    "steam",
    "ip",
)


class FiveMApiError(Exception):
    """Raised when the FiveM API cannot be queried successfully.

    ``upstream_status`` is the HTTP status returned by FiveM, or ``None`` when the
    request never produced a response (timeout, transport or decoding error).
    """

    def __init__(self, detail: str, status_code: int, upstream_status: Optional[int] = None):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code
        self.upstream_status = upstream_status


def clean_hostname(hostname: str) -> str:
    """Strip FiveM colour codes (``^1``, ``^2``, ...) from a hostname."""
    return re.sub(r'\^[0-9]', '', hostname or "")


@asynccontextmanager
async def fivem_client() -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(timeout=FIVEM_REQUEST_TIMEOUT) as client:
        yield client


async def fetch_server_json(
    server_id: str,
    http_client: Optional[httpx.AsyncClient] = None,
) -> Dict[str, Any]:
    """Fetch the raw FiveM payload for ``server_id``, raising :class:`FiveMApiError`."""
    if http_client is None:
        async with fivem_client() as client:
            return await fetch_server_json(server_id, client)

    url = f"{FIVEM_API_BASE}/{server_id}"
    try:
        response = await http_client.get(url, headers=FIVEM_REQUEST_HEADERS)
    except httpx.TimeoutException:
        raise FiveMApiError("Connection to FiveM API timed out", status_code=504)
    except httpx.RequestError as exc:
        raise FiveMApiError(str(exc), status_code=500)

    if response.status_code == 200:
        try:
            return response.json()
        except ValueError as exc:
            raise FiveMApiError(f"Invalid FiveM API response: {exc}", status_code=500)
    if response.status_code == 404:
        raise FiveMApiError(
            "Server not found on FiveM network",
            status_code=404,
            upstream_status=404,
        )
    raise FiveMApiError(
        f"FiveM API error: {response.status_code}",
        status_code=response.status_code,
        upstream_status=response.status_code,
    )


def parse_player_identifiers(identifiers: Any) -> Dict[str, Optional[str]]:
    """Turn a raw FiveM identifier list into a ``{kind: value}`` mapping."""
    parsed: Dict[str, Optional[str]] = {key: None for key in PLAYER_IDENTIFIER_PREFIXES}

    if not isinstance(identifiers, list):
        return parsed

    for identifier in identifiers:
        if not isinstance(identifier, str):
            continue
        for prefix in PLAYER_IDENTIFIER_PREFIXES:
            if identifier.startswith(f"{prefix}:"):
                parsed[prefix] = identifier[len(prefix) + 1:]
                break

    return parsed


def parse_players(players_raw: Any) -> List[Dict[str, Any]]:
    """Normalise the ``players`` array of a FiveM payload, sorted by in-game id."""
    players: List[Dict[str, Any]] = []

    for player in players_raw or []:
        identifiers = player.get("identifiers", [])
        players.append({
            "id": player.get("id"),
            "name": player.get("name", "Unknown"),
            "ping": player.get("ping", 0),
            "endpoint": player.get("endpoint", ""),
            "identifiers_raw": identifiers,
            **parse_player_identifiers(identifiers),
        })

    players.sort(key=lambda p: p.get("id") or 0)
    return players


# Search field -> (identifier keys checked in order, label reported on a match).
# An empty key tuple means the field is matched against the player name instead.
PLAYER_SEARCH_FIELDS: Dict[str, tuple] = {
    "discord": (("discord",), "discord"),
    "xbox": (("xbl", "live"), "xbox/live"),
    "steam": (("steam",), "steam"),
    "steam_name": ((), "steam_name"),
    "license": (("license", "license2"), "license"),
    "fivem": (("fivem",), "fivem"),
    "hwid": (("license2",), "hwid/license2"),
}


def match_player(
    query: Dict[str, Optional[str]],
    player_ids: Dict[str, Optional[str]],
    player_name: str,
) -> List[str]:
    """Return the labels of every search field in ``query`` matching a player."""
    matched_fields: List[str] = []

    for field, (identifier_keys, label) in PLAYER_SEARCH_FIELDS.items():
        needle = query.get(field)
        if not needle:
            continue
        if identifier_keys:
            value = next(
                (player_ids.get(key) for key in identifier_keys if player_ids.get(key)),
                None,
            )
        else:
            value = player_name
        if value and needle.lower() in value.lower():
            matched_fields.append(label)

    return matched_fields


def max_clients(server_data: Dict[str, Any]) -> int:
    return server_data.get("sv_maxclients", 0) or server_data.get("svMaxclients", 0)


def extract_identifiers(data: Dict[str, Any]) -> Dict[str, Optional[str]]:
    """Extract Discord, License, XBL identifiers from server data"""
    identifiers: Dict[str, Optional[str]] = {
        "discord": None,
        "license_id": None,
        "xbl": None
    }

    if "Data" in data:
        server_data = data.get("Data", {})
        vars_data = server_data.get("vars", {})
        if vars_data and isinstance(vars_data, dict):
            identifiers["discord"] = vars_data.get("Discord") or vars_data.get("discord")

        owners = server_data.get("ownerAvatar") or server_data.get("owner")
        if isinstance(owners, list):
            for owner in owners:
                if isinstance(owner, str):
                    if owner.startswith("discord:") and not identifiers["discord"]:
                        identifiers["discord"] = owner.replace("discord:", "")
                    elif owner.startswith("license:") and not identifiers["license_id"]:
                        identifiers["license_id"] = owner.replace("license:", "")
                    elif owner.startswith("xbl:") and not identifiers["xbl"]:
                        identifiers["xbl"] = owner.replace("xbl:", "")

    return identifiers


def extract_full_server_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Extract ALL available data from FiveM API response"""
    if "Data" not in data:
        return {"status": "error", "error": "Invalid response structure"}

    server_data = data.get("Data", {})
    vars_data = server_data.get("vars", {})
    identifiers = extract_identifiers(data)

    hostname = server_data.get("hostname", "Unknown")

    return {
        "status": "online",
        "endpoint": data.get("EndPoint", ""),
        "hostname": hostname,
        "hostname_clean": clean_hostname(hostname),
        "gametype": server_data.get("gametype", "Unknown"),
        "mapname": server_data.get("mapname", "Unknown"),
        "clients": server_data.get("clients", 0),
        "sv_maxclients": max_clients(server_data),
        "server_version": server_data.get("server", ""),
        "enhanced_host_support": server_data.get("enhancedHostSupport", False),
        "discord": identifiers["discord"] or vars_data.get("Discord", "N/A"),
        "license_id": identifiers["license_id"] or "N/A",
        "xbl": identifiers["xbl"] or "N/A",
        "project_name": vars_data.get("sv_projectName", ""),
        "project_desc": vars_data.get("sv_projectDesc", ""),
        "locale": vars_data.get("locale", ""),
        "gamename": vars_data.get("gamename", ""),
        "tags": vars_data.get("tags", ""),
        "premium": vars_data.get("premium", ""),
        "onesync_enabled": vars_data.get("onesync_enabled", "false"),
        "sv_enforceGameBuild": vars_data.get("sv_enforceGameBuild", ""),
        "sv_pureLevel": vars_data.get("sv_pureLevel", ""),
        "sv_scriptHookAllowed": vars_data.get("sv_scriptHookAllowed", "false"),
        "sv_lan": vars_data.get("sv_lan", "false"),
        "txAdmin_version": vars_data.get("txAdmin-version", ""),
        "banner_connecting": vars_data.get("banner_connecting", ""),
        "banner_detail": vars_data.get("banner_detail", ""),
        "resources": server_data.get("resources", []),
        "resources_count": len(server_data.get("resources", [])),
        "all_vars": dict(vars_data)
    }
