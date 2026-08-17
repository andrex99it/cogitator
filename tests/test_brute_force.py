"""Unit tests for the login brute force protection helpers."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException


async def test_check_brute_force_builds_identifier(server):
    identifier = await server.check_brute_force("10.0.0.1", "User@Example.Com")
    assert identifier == "10.0.0.1:user@example.com"


async def test_check_brute_force_allows_unlocked_attempt(server, db):
    await db.login_attempts.insert_one({"identifier": "ip:mail", "count": 3})
    assert await server.check_brute_force("ip", "mail") == "ip:mail"


async def test_check_brute_force_raises_when_locked(server, db):
    await db.login_attempts.insert_one(
        {
            "identifier": "ip:mail",
            "count": 5,
            "locked_until": datetime.now(timezone.utc) + timedelta(minutes=5),
        }
    )
    with pytest.raises(HTTPException) as exc:
        await server.check_brute_force("ip", "mail")
    assert exc.value.status_code == 429


async def test_check_brute_force_parses_string_lock_and_assumes_utc(server, db):
    locked_until = (datetime.now(timezone.utc) + timedelta(minutes=5)).replace(tzinfo=None)
    await db.login_attempts.insert_one(
        {"identifier": "ip:mail", "count": 5, "locked_until": locked_until.isoformat()}
    )
    with pytest.raises(HTTPException) as exc:
        await server.check_brute_force("ip", "mail")
    assert exc.value.status_code == 429


async def test_check_brute_force_allows_after_lock_expired(server, db):
    await db.login_attempts.insert_one(
        {
            "identifier": "ip:mail",
            "count": 5,
            "locked_until": datetime.now(timezone.utc) - timedelta(minutes=1),
        }
    )
    assert await server.check_brute_force("ip", "mail") == "ip:mail"


async def test_record_failed_attempt_creates_then_increments(server, db):
    await server.record_failed_attempt("ip:mail")
    attempt = await db.login_attempts.find_one({"identifier": "ip:mail"})
    assert attempt["count"] == 1
    assert "locked_until" not in attempt

    await server.record_failed_attempt("ip:mail")
    attempt = await db.login_attempts.find_one({"identifier": "ip:mail"})
    assert attempt["count"] == 2
    assert "locked_until" not in attempt


async def test_record_failed_attempt_locks_after_five_failures(server, db):
    for _ in range(5):
        await server.record_failed_attempt("ip:mail")

    attempt = await db.login_attempts.find_one({"identifier": "ip:mail"})
    assert attempt["count"] == 5
    assert attempt["locked_until"] > datetime.now(timezone.utc).replace(tzinfo=None)


async def test_clear_failed_attempts(server, db):
    await server.record_failed_attempt("ip:mail")
    await server.clear_failed_attempts("ip:mail")
    assert await db.login_attempts.find_one({"identifier": "ip:mail"}) is None
