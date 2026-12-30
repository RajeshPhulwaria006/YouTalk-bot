from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from ..database.models import User
from .security import hash_password, verify_password


def _utc_now() -> datetime:
    return datetime.now(UTC)


def normalize_email(email: str) -> str:
    return email.strip().lower()


@dataclass(frozen=True, slots=True)
class UserRecord:
    """Public-safe internal user representation (password hash excluded)."""

    id: UUID
    email: str
    display_name: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class UserAuthRow:
    """Internal record including password hash for credential verification."""

    user: UserRecord
    password_hash: str


class EmailAlreadyExistsError(ValueError):
    """Raised when attempting to register an already-used email address."""


class InvalidCredentialsError(PermissionError):
    """Raised when login email or password is invalid."""


class UserRepository(Protocol):
    """Storage interface for user accounts."""

    def setup(self) -> None: ...
    def create(
        self, *, email: str, display_name: str, password_hash: str
    ) -> UserRecord: ...
    def get_by_id(self, user_id: UUID) -> UserRecord | None: ...
    def get_auth_by_email(self, email: str) -> UserAuthRow | None: ...


class SQLiteUserRepository:
    """Local SQLite user repository for development and tests."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row

    def setup(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT NOT NULL UNIQUE,
                    display_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users (email)"
            )

    def _row_to_user(self, row: sqlite3.Row) -> UserRecord:
        return UserRecord(
            id=UUID(row["id"]),
            email=row["email"],
            display_name=row["display_name"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def create(
        self, *, email: str, display_name: str, password_hash: str
    ) -> UserRecord:
        user_id = uuid4()
        now = _utc_now()
        try:
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO users (id, email, display_name, password_hash, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (str(user_id), email, display_name, password_hash, now.isoformat()),
                )
        except sqlite3.IntegrityError as exc:
            raise EmailAlreadyExistsError("An account with this email already exists.") from exc
        return UserRecord(
            id=user_id,
            email=email,
            display_name=display_name,
            created_at=now,
        )

    def get_by_id(self, user_id: UUID) -> UserRecord | None:
        row = self._conn.execute(
            "SELECT id, email, display_name, created_at FROM users WHERE id = ?",
            (str(user_id),),
        ).fetchone()
        return self._row_to_user(row) if row is not None else None

    def get_auth_by_email(self, email: str) -> UserAuthRow | None:
        row = self._conn.execute(
            """
            SELECT id, email, display_name, password_hash, created_at
            FROM users
            WHERE email = ?
            """,
            (email,),
        ).fetchone()
        if row is None:
            return None
        return UserAuthRow(
            user=self._row_to_user(row),
            password_hash=row["password_hash"],
        )

    def close(self) -> None:
        self._conn.close()


class SQLAlchemyUserRepository:
    """PostgreSQL/SQLAlchemy user repository (schema owned by Alembic)."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def setup(self) -> None:
        """No-op: schema migrations are managed by Alembic."""

    def _to_user(self, model: User) -> UserRecord:
        return UserRecord(
            id=model.id,
            email=model.email,
            display_name=model.display_name,
            created_at=model.created_at,
        )

    def create(
        self, *, email: str, display_name: str, password_hash: str
    ) -> UserRecord:
        model = User(
            id=uuid4(),
            email=email,
            display_name=display_name,
            password_hash=password_hash,
            created_at=_utc_now(),
        )
        try:
            with self._session_factory() as session:
                session.add(model)
                session.commit()
                return self._to_user(model)
        except IntegrityError as exc:
            raise EmailAlreadyExistsError("An account with this email already exists.") from exc

    def get_by_id(self, user_id: UUID) -> UserRecord | None:
        with self._session_factory() as session:
            model = session.get(User, user_id)
            return self._to_user(model) if model is not None else None

    def get_auth_by_email(self, email: str) -> UserAuthRow | None:
        stmt = select(User).where(User.email == email)
        with self._session_factory() as session:
            model = session.scalars(stmt).first()
            if model is None:
                return None
            return UserAuthRow(user=self._to_user(model), password_hash=model.password_hash)


class AuthService:
    """Application use cases for account registration and authentication."""

    def __init__(self, repository: UserRepository) -> None:
        self._repository = repository

    def register(
        self, *, email: str, display_name: str, password: str
    ) -> UserRecord:
        cleaned_email = normalize_email(email)
        cleaned_name = display_name.strip() or cleaned_email.split("@")[0]
        password_hash = hash_password(password)
        return self._repository.create(
            email=cleaned_email,
            display_name=cleaned_name,
            password_hash=password_hash,
        )

    def authenticate(self, *, email: str, password: str) -> UserRecord:
        cleaned_email = normalize_email(email)
        row = self._repository.get_auth_by_email(cleaned_email)
        if row is None or not verify_password(password, row.password_hash):
            raise InvalidCredentialsError("Invalid email or password.")
        return row.user

    def get_user(self, user_id: UUID) -> UserRecord | None:
        return self._repository.get_by_id(user_id)
