from __future__ import annotations

from pathlib import Path

from conftest import make_test_client, register_and_get_headers


def test_health_live_and_ready(tmp_path: Path) -> None:
    client, repo, user_repo, _ = make_test_client(tmp_path)
    try:
        with client:
            live = client.get("/health/live")
            assert live.status_code == 200
            assert live.json()["status"] == "ok"

            ready = client.get("/health/ready")
            assert ready.status_code == 200
            assert ready.json() == {
                "status": "ok",
                "checks": {"graph": "ok", "database": "ok"},
            }
    finally:
        repo.close()
        user_repo.close()


def test_health_ready_returns_503_when_database_fails(tmp_path: Path) -> None:
    client, repo, user_repo, _ = make_test_client(tmp_path)
    try:
        with client:
            repo.close()
            ready = client.get("/health/ready")
            assert ready.status_code == 503
            body = ready.json()
            assert body["status"] == "degraded"
            assert body["checks"]["database"] == "unavailable"
    finally:
        user_repo.close()


def test_conversation_crud_lifecycle(tmp_path: Path) -> None:
    client, repo, user_repo, _ = make_test_client(tmp_path)
    try:
        with client:
            headers = register_and_get_headers(client)

            created = client.post(
                "/api/v1/conversations", json={"title": "First chat"}, headers=headers
            )
            assert created.status_code == 201
            conv_id = created.json()["id"]
            assert created.json()["title"] == "First chat"

            listed = client.get("/api/v1/conversations", headers=headers)
            assert listed.status_code == 200
            assert len(listed.json()["items"]) == 1
            assert listed.json()["items"][0]["id"] == conv_id

            detail = client.get(f"/api/v1/conversations/{conv_id}", headers=headers)
            assert detail.status_code == 200
            assert detail.json()["messages"] == []

            renamed = client.patch(
                f"/api/v1/conversations/{conv_id}",
                json={"title": "Renamed chat"},
                headers=headers,
            )
            assert renamed.status_code == 200
            assert renamed.json()["title"] == "Renamed chat"

            deleted = client.delete(f"/api/v1/conversations/{conv_id}", headers=headers)
            assert deleted.status_code == 204

            missing = client.get(f"/api/v1/conversations/{conv_id}", headers=headers)
            assert missing.status_code == 404
    finally:
        repo.close()
        user_repo.close()


def test_conversation_validation_and_invalid_id(tmp_path: Path) -> None:
    client, repo, user_repo, _ = make_test_client(tmp_path)
    try:
        with client:
            headers = register_and_get_headers(client)

            bad_id = client.get("/api/v1/conversations/not-a-uuid", headers=headers)
            assert bad_id.status_code == 422

            unknown_id = client.get(
                "/api/v1/conversations/00000000-0000-0000-0000-000000000000",
                headers=headers,
            )
            assert unknown_id.status_code == 404

            extra_field = client.post(
                "/api/v1/conversations",
                json={"title": "ok", "thread_id": "client-supplied"},
                headers=headers,
            )
            assert extra_field.status_code == 422
    finally:
        repo.close()
        user_repo.close()
