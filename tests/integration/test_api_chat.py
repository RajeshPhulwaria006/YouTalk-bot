from __future__ import annotations

from pathlib import Path

from conftest import (
    login_and_get_headers,
    make_test_client,
    parse_sse_events,
    register_and_get_headers,
)


def test_chat_stream_emits_framed_tokens_and_done(tmp_path: Path) -> None:
    client, repo, user_repo, _ = make_test_client(tmp_path)
    try:
        with client:
            headers = register_and_get_headers(client)
            conv_id = client.post(
                "/api/v1/conversations", json={}, headers=headers
            ).json()["id"]

            resp = client.post(
                "/api/v1/chat/stream",
                json={"conversation_id": conv_id, "message": "hello"},
                headers=headers,
            )
            assert resp.status_code == 200
            assert resp.headers["content-type"].startswith("text/event-stream")
            assert resp.headers["cache-control"] == "no-cache"

            events = parse_sse_events(resp.text)
            token_events = [payload["delta"] for name, payload in events if name == "token"]
            assert token_events
            assert "".join(token_events) == "Reply: hello"
            assert events[-1] == (
                "done",
                {"conversation_id": conv_id, "content": "Reply: hello"},
            )

            detail = client.get(
                f"/api/v1/conversations/{conv_id}", headers=headers
            ).json()
            assert detail["messages"] == [
                {"role": "user", "content": "hello"},
                {"role": "assistant", "content": "Reply: hello"},
            ]
    finally:
        repo.close()
        user_repo.close()


def test_chat_stream_handles_empty_output(tmp_path: Path) -> None:
    client, repo, user_repo, _ = make_test_client(tmp_path, empty=True)
    try:
        with client:
            headers = register_and_get_headers(client)
            conv_id = client.post(
                "/api/v1/conversations", json={}, headers=headers
            ).json()["id"]
            resp = client.post(
                "/api/v1/chat/stream",
                json={"conversation_id": conv_id, "message": "hi"},
                headers=headers,
            )
            assert resp.status_code == 200
            events = parse_sse_events(resp.text)
            assert events == [("done", {"conversation_id": conv_id, "content": ""})]
    finally:
        repo.close()
        user_repo.close()


def test_chat_stream_provider_error_is_safe(tmp_path: Path) -> None:
    client, repo, user_repo, _ = make_test_client(tmp_path, should_fail=True)
    try:
        with client:
            headers = register_and_get_headers(client)
            conv_id = client.post(
                "/api/v1/conversations", json={}, headers=headers
            ).json()["id"]
            resp = client.post(
                "/api/v1/chat/stream",
                json={"conversation_id": conv_id, "message": "boom"},
                headers=headers,
            )
            assert resp.status_code == 200
            assert "SECRET_PROVIDER_FAILURE_12345" not in resp.text
            events = parse_sse_events(resp.text)
            assert len(events) == 1
            assert events[0][0] == "error"
            assert events[0][1]["code"] == "chat_stream_failed"
    finally:
        repo.close()
        user_repo.close()


def test_chat_validation_missing_conv_and_size_limit(tmp_path: Path) -> None:
    client, repo, user_repo, _ = make_test_client(tmp_path, max_message_chars=10)
    try:
        with client:
            headers = register_and_get_headers(client)
            missing = client.post(
                "/api/v1/chat/stream",
                json={
                    "conversation_id": "00000000-0000-0000-0000-000000000000",
                    "message": "hi",
                },
                headers=headers,
            )
            assert missing.status_code == 404

            conv_id = client.post(
                "/api/v1/conversations", json={}, headers=headers
            ).json()["id"]
            too_long = client.post(
                "/api/v1/chat/stream",
                json={"conversation_id": conv_id, "message": "x" * 11},
                headers=headers,
            )
            assert too_long.status_code == 413

            blank = client.post(
                "/api/v1/chat/stream",
                json={"conversation_id": conv_id, "message": "   "},
                headers=headers,
            )
            assert blank.status_code == 422
    finally:
        repo.close()
        user_repo.close()


def test_non_streaming_chat_and_persistence_across_restart(tmp_path: Path) -> None:
    client1, repo1, user_repo1, conn1 = make_test_client(
        tmp_path, persistent_sqlite=True
    )
    with client1:
        headers1 = register_and_get_headers(client1)
        conv_id = client1.post(
            "/api/v1/conversations", json={"title": "Persist"}, headers=headers1
        ).json()["id"]
        reply = client1.post(
            "/api/v1/chat",
            json={"conversation_id": conv_id, "message": "remember this"},
            headers=headers1,
        )
        assert reply.status_code == 200
        assert reply.json() == {
            "conversation_id": conv_id,
            "content": "Reply: remember this",
        }
    repo1.close()
    user_repo1.close()
    assert conn1 is not None
    conn1.close()

    client2, repo2, user_repo2, conn2 = make_test_client(
        tmp_path, persistent_sqlite=True
    )
    try:
        with client2:
            headers2 = login_and_get_headers(client2)
            detail = client2.get(
                f"/api/v1/conversations/{conv_id}", headers=headers2
            )
            assert detail.status_code == 200
            assert detail.json()["title"] == "Persist"
            assert detail.json()["messages"] == [
                {"role": "user", "content": "remember this"},
                {"role": "assistant", "content": "Reply: remember this"},
            ]
    finally:
        repo2.close()
        user_repo2.close()
        assert conn2 is not None
        conn2.close()
