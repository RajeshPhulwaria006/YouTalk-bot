from __future__ import annotations

from pathlib import Path

from conftest import make_test_client, register_and_get_headers


def test_auth_register_login_me_and_errors(tmp_path: Path) -> None:
    client, repo, user_repo, _ = make_test_client(tmp_path)
    try:
        with client:
            # Unauthenticated calls are rejected.
            assert client.get("/api/v1/auth/me").status_code == 401
            assert client.get("/api/v1/conversations").status_code == 401

            headers = register_and_get_headers(
                client, email="alice@example.com", display_name="Alice"
            )
            me = client.get("/api/v1/auth/me", headers=headers)
            assert me.status_code == 200
            assert me.json()["email"] == "alice@example.com"
            assert me.json()["display_name"] == "Alice"
            assert "password" not in me.text

            # Duplicate email rejected.
            dup = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "ALICE@example.com",
                    "display_name": "Alice 2",
                    "password": "strongpassword123",
                },
            )
            assert dup.status_code == 409

            # Wrong password rejected.
            bad_login = client.post(
                "/api/v1/auth/login",
                json={"email": "alice@example.com", "password": "wrongpassword"},
            )
            assert bad_login.status_code == 401

            # Bad token rejected.
            assert (
                client.get(
                    "/api/v1/auth/me",
                    headers={"Authorization": "Bearer not-a-valid-token"},
                ).status_code
                == 401
            )
    finally:
        repo.close()
        user_repo.close()


def test_conversation_ownership_isolation_prevents_idor(tmp_path: Path) -> None:
    client, repo, user_repo, _ = make_test_client(tmp_path)
    try:
        with client:
            alice_headers = register_and_get_headers(
                client, email="alice@example.com", display_name="Alice"
            )
            bob_headers = register_and_get_headers(
                client, email="bob@example.com", display_name="Bob"
            )

            conv_id = client.post(
                "/api/v1/conversations",
                json={"title": "Alice private"},
                headers=alice_headers,
            ).json()["id"]

            # Bob cannot see Alice's conversation in list.
            bob_list = client.get("/api/v1/conversations", headers=bob_headers)
            assert bob_list.status_code == 200
            assert bob_list.json()["items"] == []

            # Bob cannot read, rename, delete, or chat into Alice's conversation.
            assert (
                client.get(
                    f"/api/v1/conversations/{conv_id}", headers=bob_headers
                ).status_code
                == 404
            )
            assert (
                client.patch(
                    f"/api/v1/conversations/{conv_id}",
                    json={"title": "Hijacked"},
                    headers=bob_headers,
                ).status_code
                == 404
            )
            assert (
                client.delete(
                    f"/api/v1/conversations/{conv_id}", headers=bob_headers
                ).status_code
                == 404
            )
            assert (
                client.post(
                    "/api/v1/chat",
                    json={"conversation_id": conv_id, "message": "peek"},
                    headers=bob_headers,
                ).status_code
                == 404
            )
            assert (
                client.post(
                    "/api/v1/chat/stream",
                    json={"conversation_id": conv_id, "message": "peek"},
                    headers=bob_headers,
                ).status_code
                == 404
            )

            # Alice still owns and can access her conversation.
            alice_get = client.get(
                f"/api/v1/conversations/{conv_id}", headers=alice_headers
            )
            assert alice_get.status_code == 200
            assert alice_get.json()["title"] == "Alice private"
    finally:
        repo.close()
        user_repo.close()
