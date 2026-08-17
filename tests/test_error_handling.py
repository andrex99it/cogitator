import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from bson import ObjectId
from fastapi import HTTPException

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ.setdefault("DB_NAME", "cogitator_test")
os.environ.setdefault("JWT_SECRET", "test-secret")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import server  # noqa: E402


def test_parse_object_id_accepts_valid_id():
    oid = ObjectId()
    assert server.parse_object_id(str(oid)) == oid


@pytest.mark.parametrize("value", ["not-an-object-id", None, 123])
def test_parse_object_id_raises_http_error(value):
    with pytest.raises(HTTPException) as exc:
        server.parse_object_id(value, status_code=401, detail="Invalid token")
    assert exc.value.status_code == 401
    assert exc.value.detail == "Invalid token"


def test_parse_utc_datetime_adds_timezone():
    parsed = server.parse_utc_datetime("2026-01-01T00:00:00")
    assert parsed == datetime(2026, 1, 1, tzinfo=timezone.utc)


def test_parse_utc_datetime_returns_none_for_garbage():
    assert server.parse_utc_datetime("not-a-date") is None
    assert server.parse_utc_datetime(None) is None


def test_parse_player_identifiers_splits_known_prefixes():
    parsed = server.parse_player_identifiers([
        "discord:123",
        "license2:abc",
        "license:def",
        "steam:110000100000000",
        {"unexpected": "shape"},
    ])
    assert parsed["discord"] == "123"
    assert parsed["license2"] == "abc"
    assert parsed["license"] == "def"
    assert parsed["steam"] == "110000100000000"
    assert parsed["fivem"] is None


def test_parse_player_identifiers_tolerates_non_list():
    assert server.parse_player_identifiers(None)["discord"] is None


def test_extract_full_server_data_reports_invalid_payload():
    assert server.extract_full_server_data({})["status"] == "error"


@pytest.mark.asyncio
async def test_fetch_server_data_maps_upstream_failure(monkeypatch):
    async def raise_bad_gateway(server_id):
        raise HTTPException(status_code=502, detail="Could not reach the FiveM API")

    monkeypatch.setattr(server, "fetch_fivem_json", raise_bad_gateway)
    data = await server.fetch_server_data("abc123")
    assert data == {"status": "error", "error": "Could not reach the FiveM API"}


@pytest.mark.asyncio
async def test_fetch_server_data_maps_timeout(monkeypatch):
    async def raise_timeout(server_id):
        raise HTTPException(status_code=504, detail="Connection to FiveM API timed out")

    monkeypatch.setattr(server, "fetch_fivem_json", raise_timeout)
    assert (await server.fetch_server_data("abc123"))["status"] == "timeout"


@pytest.mark.asyncio
async def test_fetch_server_data_flags_missing_data_section(monkeypatch):
    async def return_empty(server_id):
        return {}

    monkeypatch.setattr(server, "fetch_fivem_json", return_empty)
    data = await server.fetch_server_data("abc123")
    assert data["status"] == "error"
    assert data["error"] == "Invalid response structure"
