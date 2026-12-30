from __future__ import annotations

from pathlib import Path

import pytest
from conftest import make_test_client, register_and_get_headers
from pydantic import SecretStr

from chatbot_langgraph.api import create_app
from chatbot_langgraph.config import Settings


def test_production_rejects_wildcard_cors() -> None:
    settings = Settings(
        _env_file=None,
        app_env="production",
        cors_origins=["*"],
        jwt_secret_key=SecretStr("x" * 40),
    )
    with pytest.raises(ValueError, match="Wildcard CORS_ORIGINS"):
        create_app(settings=settings)


def test_production_rejects_missing_or_short_jwt_secret() -> None:
    missing = Settings(_env_file=None, app_env="production", jwt_secret_key=None)
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        create_app(settings=missing)

    short = Settings(
        _env_file=None, app_env="production", jwt_secret_key=SecretStr("too-short")
    )
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        create_app(settings=short)


def test_request_id_header_generated_and_propagated(tmp_path: Path) -> None:
    client, repo, user_repo, _ = make_test_client(
        tmp_path, rate_limit_requests_per_minute=0
    )
    try:
        with client:
            r1 = client.get("/health/live")
            assert r1.status_code == 200
            assert r1.headers.get("X-Request-ID")

            r2 = client.get("/health/live", headers={"X-Request-ID": "trace-abc-123"})
            assert r2.status_code == 200
            assert r2.headers["X-Request-ID"] == "trace-abc-123"
    finally:
        repo.close()
        user_repo.close()


def test_rate_limit_blocks_excess_chat_requests_but_allows_health(tmp_path: Path) -> None:
    client, repo, user_repo, _ = make_test_client(
        tmp_path, rate_limit_requests_per_minute=2
    )
    try:
        with client:
            headers = register_and_get_headers(client)
            conv_id = client.post(
                "/api/v1/conversations", json={}, headers=headers
            ).json()["id"]

            assert (
                client.post(
                    "/api/v1/chat",
                    json={"conversation_id": conv_id, "message": "one"},
                    headers=headers,
                ).status_code
                == 200
            )
            assert (
                client.post(
                    "/api/v1/chat",
                    json={"conversation_id": conv_id, "message": "two"},
                    headers=headers,
                ).status_code
                == 200
            )

            blocked = client.post(
                "/api/v1/chat",
                json={"conversation_id": conv_id, "message": "three"},
                headers=headers,
            )
            assert blocked.status_code == 429
            assert "Retry-After" in blocked.headers

            assert client.get("/health/live").status_code == 200
    finally:
        repo.close()
        user_repo.close()
