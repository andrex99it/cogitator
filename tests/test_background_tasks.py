"""Unit tests for the server refresh helpers and admin seeding."""

from .conftest import FIVEM_PAYLOAD, FakeResponse


async def test_update_server_data_ignores_untracked_server(server, db, fake_http):
    fake = fake_http(lambda url: FakeResponse(200, FIVEM_PAYLOAD))

    await server.update_server_data("unknown")

    assert fake.requests == []
    assert await db.server_snapshots.count_documents({}) == 0


async def test_update_server_data_stores_live_values_and_snapshot(server, db, fake_http):
    await db.servers.insert_one({"server_id": "abc", "status": "unknown", "players": 0})
    fake_http(lambda url: FakeResponse(200, FIVEM_PAYLOAD))

    await server.update_server_data("abc")

    stored = await db.servers.find_one({"server_id": "abc"})
    assert stored["status"] == "online"
    assert stored["name"] == "Grimdark Server"
    assert stored["players"] == 42
    assert stored["max_players"] == 64
    assert stored["license_id"] == "lic-1"
    assert isinstance(stored["last_updated"], str)

    snapshot = await db.server_snapshots.find_one({"server_id": "abc"})
    assert snapshot["players"] == 42
    assert snapshot["status"] == "online"
    assert isinstance(snapshot["timestamp"], str)


async def test_update_server_data_keeps_previous_values_when_offline(server, db, fake_http):
    await db.servers.insert_one(
        {"server_id": "abc", "status": "online", "name": "Old Name", "players": 7}
    )
    fake_http(lambda url: FakeResponse(404))

    await server.update_server_data("abc")

    stored = await db.servers.find_one({"server_id": "abc"})
    assert stored["status"] == "not_found"
    assert stored["name"] == "Old Name"
    assert stored["players"] == 7

    snapshot = await db.server_snapshots.find_one({"server_id": "abc"})
    assert snapshot["status"] == "not_found"
    assert snapshot["players"] == 0


async def test_update_server_data_swallows_database_errors(server, monkeypatch):
    class BrokenCollection:
        async def find_one(self, *args, **kwargs):
            raise RuntimeError("connection lost")

    class BrokenDB:
        servers = BrokenCollection()

    monkeypatch.setattr(server, "db", BrokenDB())

    await server.update_server_data("abc")  # must not raise


async def test_update_all_servers_refreshes_each_tracked_server(server, db, monkeypatch):
    await db.servers.insert_many([{"server_id": "a"}, {"server_id": "b"}])
    updated = []

    async def _update(server_id):
        updated.append(server_id)

    monkeypatch.setattr(server, "update_server_data", _update)

    await server.update_all_servers()

    assert sorted(updated) == ["a", "b"]


async def test_seed_admin_creates_admin_user(server, db):
    await server.seed_admin()

    admin = await db.users.find_one({"email": "admin@example.com"})
    assert admin["role"] == "admin"
    assert admin["auth_provider"] == "email"
    assert server.verify_password("admin-password", admin["password_hash"])


async def test_seed_admin_resets_outdated_password(server, db):
    await db.users.insert_one(
        {
            "email": "admin@example.com",
            "password_hash": server.hash_password("stale"),
            "name": "Admin",
            "role": "admin",
        }
    )

    await server.seed_admin()

    admin = await db.users.find_one({"email": "admin@example.com"})
    assert server.verify_password("admin-password", admin["password_hash"])


async def test_seed_admin_is_idempotent(server, db):
    await server.seed_admin()
    first = await db.users.find_one({"email": "admin@example.com"})

    await server.seed_admin()

    assert await db.users.count_documents({"email": "admin@example.com"}) == 1
    second = await db.users.find_one({"email": "admin@example.com"})
    assert first["password_hash"] == second["password_hash"]
