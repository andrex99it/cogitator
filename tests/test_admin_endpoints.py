"""Unit tests for the /api/admin/* endpoints."""

from bson import ObjectId


async def test_list_users_requires_admin(client, make_user):
    _, headers = await make_user(role="user")
    async with client as http:
        response = await http.get("/api/admin/users", headers=headers)
    assert response.status_code == 403


async def test_list_users_returns_serialisable_ids(client, make_user):
    admin_id, headers = await make_user(email="boss@example.com", role="admin")
    member_id, _ = await make_user(email="member@example.com")

    async with client as http:
        response = await http.get("/api/admin/users", headers=headers)

    assert response.status_code == 200
    users = response.json()
    assert {user["id"] for user in users} == {admin_id, member_id}
    assert all("password_hash" not in user for user in users)


async def test_create_user_with_email_provider(client, db, server, make_user):
    _, headers = await make_user(email="boss@example.com", role="admin")

    async with client as http:
        response = await http.post(
            "/api/admin/users",
            json={
                "email": "New@Example.Com",
                "name": "New",
                "password": "pw",
                "role": "admin",
            },
            headers=headers,
        )

    assert response.status_code == 200
    assert response.json() == {
        "id": response.json()["id"],
        "email": "new@example.com",
        "name": "New",
        "role": "admin",
        "auth_provider": "email",
    }
    stored = await db.users.find_one({"email": "new@example.com"})
    assert server.verify_password("pw", stored["password_hash"])


async def test_create_user_requires_password_for_email_provider(client, make_user):
    _, headers = await make_user(email="boss@example.com", role="admin")

    async with client as http:
        response = await http.post(
            "/api/admin/users",
            json={"email": "new@example.com", "name": "New"},
            headers=headers,
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "Password required for email authentication"


async def test_create_google_user_without_password(client, db, make_user):
    _, headers = await make_user(email="boss@example.com", role="admin")

    async with client as http:
        response = await http.post(
            "/api/admin/users",
            json={"email": "new@example.com", "name": "New", "auth_provider": "google"},
            headers=headers,
        )

    assert response.status_code == 200
    stored = await db.users.find_one({"email": "new@example.com"})
    assert "password_hash" not in stored
    assert stored["auth_provider"] == "google"


async def test_create_user_falls_back_to_user_role_for_unknown_role(client, make_user):
    _, headers = await make_user(email="boss@example.com", role="admin")

    async with client as http:
        response = await http.post(
            "/api/admin/users",
            json={
                "email": "new@example.com",
                "name": "New",
                "password": "pw",
                "role": "superuser",
            },
            headers=headers,
        )

    assert response.status_code == 200
    assert response.json()["role"] == "user"


async def test_create_user_rejects_duplicate_email(client, make_user):
    _, headers = await make_user(email="boss@example.com", role="admin")
    await make_user(email="taken@example.com")

    async with client as http:
        response = await http.post(
            "/api/admin/users",
            json={"email": "taken@example.com", "name": "Dup", "password": "pw"},
            headers=headers,
        )

    assert response.status_code == 400


async def test_delete_user(client, db, make_user):
    _, headers = await make_user(email="boss@example.com", role="admin")
    victim_id, _ = await make_user(email="victim@example.com")

    async with client as http:
        response = await http.delete(f"/api/admin/users/{victim_id}", headers=headers)

    assert response.status_code == 200
    assert await db.users.find_one({"_id": ObjectId(victim_id)}) is None


async def test_delete_user_rejects_self_deletion(client, make_user):
    admin_id, headers = await make_user(email="boss@example.com", role="admin")

    async with client as http:
        response = await http.delete(f"/api/admin/users/{admin_id}", headers=headers)

    assert response.status_code == 400
    assert response.json()["detail"] == "Cannot delete your own account"


async def test_delete_unknown_user(client, make_user):
    _, headers = await make_user(email="boss@example.com", role="admin")

    async with client as http:
        response = await http.delete("/api/admin/users/507f1f77bcf86cd799439011", headers=headers)

    assert response.status_code == 404


async def test_update_user_role(client, db, make_user):
    _, headers = await make_user(email="boss@example.com", role="admin")
    member_id, _ = await make_user(email="member@example.com")

    async with client as http:
        response = await http.put(
            f"/api/admin/users/{member_id}/role", params={"role": "admin"}, headers=headers
        )

    assert response.status_code == 200
    stored = await db.users.find_one({"_id": ObjectId(member_id)})
    assert stored["role"] == "admin"


async def test_update_user_role_rejects_unknown_role(client, make_user):
    _, headers = await make_user(email="boss@example.com", role="admin")
    member_id, _ = await make_user(email="member@example.com")

    async with client as http:
        response = await http.put(
            f"/api/admin/users/{member_id}/role", params={"role": "root"}, headers=headers
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid role"


async def test_update_user_role_returns_404_when_nothing_changed(client, make_user):
    _, headers = await make_user(email="boss@example.com", role="admin")

    async with client as http:
        response = await http.put(
            "/api/admin/users/507f1f77bcf86cd799439011/role",
            params={"role": "admin"},
            headers=headers,
        )

    assert response.status_code == 404
