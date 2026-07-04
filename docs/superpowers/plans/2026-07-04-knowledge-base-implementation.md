# Knowledge Base Software Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a multi-role (viewer/editor/reviewer/admin) knowledge base web app with draft→review→publish workflow, versioned rollback, WYSIWYG editing, search, and analytics.

**Architecture:** Monorepo with `backend/` (FastAPI + SQLModel + PostgreSQL, Poetry-managed) and `frontend/` (Vue 3 + TypeScript + Vite + Pinia + Vue Router + Tailwind CSS 4). Backend and frontend are separate processes; frontend calls backend via a JSON REST API. No docker-compose — both connect to externally-provided Postgres and S3-compatible storage via `.env`.

**Tech Stack:** Python 3.12, FastAPI, SQLModel, Poetry, PostgreSQL (psycopg), pyjwt, passlib[argon2], nh3 (HTML sanitizer), boto3 (S3 client), pytest + httpx. Vue 3, TypeScript, Vite, Vue Router 4, Pinia 2, Tailwind CSS 4, @tiptap/vue-3, axios, vitest.

## Global Constraints

- Python: latest stable 3.x (use 3.12). Node: latest LTS.
- Backend dependency management: Poetry only (no bare pip/venv workflow). Run via `poetry run uvicorn app.main:app --reload`.
- No docker-compose. Postgres DSN and S3 endpoint/bucket/keys are supplied via `.env` files; the developer manages those external services themselves.
- Schema managed via SQLModel `metadata.create_all()` — no Alembic in v1.
- Auth: JWT access token (short-lived) + refresh token stored hashed in Postgres, delivered as httpOnly cookie, revocable.
- Role checks are evaluated server-side per-request against current `UserRole` rows, never solely from JWT claims.
- A reviewer can never approve/reject/edit-publish a `PageVersion` where they are also `author_id` (self-review block).
- HTML content is sanitized both client-side (TipTap output) and server-side (defense in depth) before persisting; allowlist includes tables and scoped video-embed iframes.
- Video is embed-by-URL only — no file upload/transcoding.
- Full-text search uses PostgreSQL `tsvector`/`tsquery` only — no external search infra.

---

## Part A — Backend

### Task 1: Backend project scaffold + health check

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/app/__init__.py`
- Create: `backend/app/main.py`
- Create: `backend/tests/__init__.py`
- Create: `backend/tests/test_health.py`
- Create: `backend/.env.example`

**Interfaces:**
- Produces: FastAPI app instance `app` in `app.main`, importable as `from app.main import app`. `GET /health` returns `{"status": "ok"}`.

- [ ] **Step 1: Create the Poetry project file**

```toml
# backend/pyproject.toml
[tool.poetry]
name = "knowledge-base-backend"
version = "0.1.0"
description = "Knowledge Base backend API"
authors = []
packages = [{ include = "app" }]

[tool.poetry.dependencies]
python = "^3.12"
fastapi = "^0.115"
uvicorn = { extras = ["standard"], version = "^0.32" }
sqlmodel = "^0.0.22"
psycopg = { extras = ["binary"], version = "^3.2" }
pydantic-settings = "^2.6"
pyjwt = "^2.9"
passlib = { extras = ["argon2"], version = "^1.7" }
nh3 = "^0.2"
boto3 = "^1.35"
python-multipart = "^0.0.12"

[tool.poetry.group.dev.dependencies]
pytest = "^8.3"
httpx = "^0.27"
pytest-asyncio = "^0.24"

[build-system]
requires = ["poetry-core"]
build-backend = "poetry.core.masonry.api"
```

- [ ] **Step 2: Create the `.env.example` template**

```bash
# backend/.env.example
DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/knowledge_base
JWT_SECRET_KEY=change-me-to-a-long-random-string
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=15
JWT_REFRESH_TOKEN_EXPIRE_DAYS=30
S3_ENDPOINT_URL=http://localhost:9000
S3_BUCKET=knowledge-base-uploads
S3_ACCESS_KEY=minioadmin
S3_SECRET_KEY=minioadmin
S3_REGION=us-east-1
```

- [ ] **Step 3: Write the failing test**

```python
# backend/tests/test_health.py
from fastapi.testclient import TestClient
from app.main import app


def test_health_check_returns_ok():
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **Step 4: Run test to verify it fails**

Run: `cd backend && poetry install && poetry run pytest tests/test_health.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.main'`

- [ ] **Step 5: Write minimal implementation**

```python
# backend/app/__init__.py
```

```python
# backend/app/main.py
from fastapi import FastAPI

app = FastAPI(title="Knowledge Base API")


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}
```

```python
# backend/tests/__init__.py
```

- [ ] **Step 6: Run test to verify it passes**

Run: `poetry run pytest tests/test_health.py -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add backend/pyproject.toml backend/.env.example backend/app backend/tests
git commit -m "feat: scaffold FastAPI backend with health check"
```

---

### Task 2: Config settings + database engine/session

**Files:**
- Create: `backend/app/config.py`
- Create: `backend/app/db.py`
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_db.py`

**Interfaces:**
- Produces: `Settings` class in `app.config` (loaded via `get_settings()`, cached), fields `database_url: str`, `jwt_secret_key: str`, `jwt_access_token_expire_minutes: int`, `jwt_refresh_token_expire_days: int`, `s3_endpoint_url: str`, `s3_bucket: str`, `s3_access_key: str`, `s3_secret_key: str`, `s3_region: str`.
- Produces: `engine` (SQLAlchemy/SQLModel engine) and `get_session()` generator dependency in `app.db`, plus `init_db()` to call `SQLModel.metadata.create_all(engine)`.
- Produces: `tests/conftest.py` fixture `session` — a SQLModel `Session` bound to `DATABASE_URL`, wrapping each test in a transaction that's rolled back after.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_db.py
from sqlmodel import Session, select, SQLModel, Field
from app.db import engine


class _Ping(SQLModel, table=True):
    __tablename__ = "_ping_test"
    id: int | None = Field(default=None, primary_key=True)
    value: str


def test_engine_connects_and_can_create_and_query_a_table():
    SQLModel.metadata.create_all(engine, tables=[_Ping.__table__])
    with Session(engine) as session:
        session.add(_Ping(value="hello"))
        session.commit()
        result = session.exec(select(_Ping).where(_Ping.value == "hello")).first()
        assert result is not None
        assert result.value == "hello"
    _Ping.__table__.drop(engine)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `poetry run pytest tests/test_db.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.db'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/config.py
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    jwt_secret_key: str
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 30
    s3_endpoint_url: str
    s3_bucket: str
    s3_access_key: str
    s3_secret_key: str
    s3_region: str = "us-east-1"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

```python
# backend/app/db.py
from collections.abc import Generator
from sqlmodel import SQLModel, Session, create_engine
from app.config import get_settings

settings = get_settings()
engine = create_engine(settings.database_url, echo=False)


def init_db() -> None:
    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
```

```python
# backend/tests/conftest.py
import pytest
from sqlmodel import Session
from app.db import engine, init_db


@pytest.fixture(autouse=True, scope="session")
def _create_schema():
    init_db()


@pytest.fixture
def session():
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection)
    yield session
    session.close()
    transaction.rollback()
    connection.close()
```

- [ ] **Step 4: Create a real `.env` pointing at your Postgres instance**

Run: `cp backend/.env.example backend/.env` then edit `backend/.env` with your actual `DATABASE_URL` and S3 credentials before running tests.

- [ ] **Step 5: Run test to verify it passes**

Run: `poetry run pytest tests/test_db.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/config.py backend/app/db.py backend/tests/conftest.py backend/tests/test_db.py
git commit -m "feat: add settings and database engine/session"
```

---

### Task 3: User, Role, UserRole models + password hashing

**Files:**
- Create: `backend/app/models/__init__.py`
- Create: `backend/app/models/user.py`
- Create: `backend/app/core/__init__.py`
- Create: `backend/app/core/security.py`
- Create: `backend/tests/test_password_hashing.py`
- Create: `backend/tests/test_user_models.py`

**Interfaces:**
- Produces: `User`, `Role`, `UserRole` SQLModel table classes in `app.models.user`. `User(id, email, hashed_password, is_active, created_at)`. `Role(id, name)`. `UserRole(user_id, role_id)` composite PK.
- Produces: `hash_password(password: str) -> str` and `verify_password(password: str, hashed: str) -> bool` in `app.core.security`.

- [ ] **Step 1: Write the failing test for password hashing**

```python
# backend/tests/test_password_hashing.py
from app.core.security import hash_password, verify_password


def test_hash_password_is_not_plaintext():
    hashed = hash_password("correct horse battery staple")
    assert hashed != "correct horse battery staple"


def test_verify_password_accepts_correct_password():
    hashed = hash_password("correct horse battery staple")
    assert verify_password("correct horse battery staple", hashed) is True


def test_verify_password_rejects_wrong_password():
    hashed = hash_password("correct horse battery staple")
    assert verify_password("wrong password", hashed) is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `poetry run pytest tests/test_password_hashing.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.core'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/core/__init__.py
```

```python
# backend/app/core/security.py
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return pwd_context.verify(password, hashed)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `poetry run pytest tests/test_password_hashing.py -v`
Expected: PASS

- [ ] **Step 5: Write the failing test for user/role models**

```python
# backend/tests/test_user_models.py
from app.models.user import User, Role, UserRole
from app.core.security import hash_password


def test_user_can_be_assigned_multiple_roles(session):
    user = User(email="editor.reviewer@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)

    editor_role = Role(name="editor")
    reviewer_role = Role(name="reviewer")
    session.add(editor_role)
    session.add(reviewer_role)
    session.commit()
    session.refresh(editor_role)
    session.refresh(reviewer_role)

    session.add(UserRole(user_id=user.id, role_id=editor_role.id))
    session.add(UserRole(user_id=user.id, role_id=reviewer_role.id))
    session.commit()

    role_names = {
        role.name
        for role in session.query(Role).join(UserRole).filter(UserRole.user_id == user.id).all()
    }
    assert role_names == {"editor", "reviewer"}
```

- [ ] **Step 6: Run test to verify it fails**

Run: `poetry run pytest tests/test_user_models.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.models.user'`

- [ ] **Step 7: Write minimal implementation**

```python
# backend/app/models/__init__.py
from app.models.user import User, Role, UserRole  # noqa: F401
```

```python
# backend/app/models/user.py
from datetime import datetime, timezone
from sqlmodel import SQLModel, Field


class User(SQLModel, table=True):
    __tablename__ = "users"
    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
    hashed_password: str
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Role(SQLModel, table=True):
    __tablename__ = "roles"
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(unique=True, index=True)  # "editor" | "reviewer" | "admin"


class UserRole(SQLModel, table=True):
    __tablename__ = "user_roles"
    user_id: int = Field(foreign_key="users.id", primary_key=True)
    role_id: int = Field(foreign_key="roles.id", primary_key=True)
```

- [ ] **Step 8: Run test to verify it passes**

Run: `poetry run pytest tests/test_user_models.py -v`
Expected: PASS

- [ ] **Step 9: Commit**

```bash
git add backend/app/models backend/app/core/security.py backend/tests/test_password_hashing.py backend/tests/test_user_models.py
git commit -m "feat: add User/Role/UserRole models and password hashing"
```

---

### Task 4: JWT tokens, RefreshToken model, auth endpoints

**Files:**
- Create: `backend/app/models/token.py`
- Modify: `backend/app/core/security.py`
- Create: `backend/app/schemas/__init__.py`
- Create: `backend/app/schemas/auth.py`
- Create: `backend/app/api/__init__.py`
- Create: `backend/app/api/auth.py`
- Modify: `backend/app/main.py`
- Create: `backend/tests/test_auth_api.py`

**Interfaces:**
- Consumes: `User`, `hash_password`, `verify_password` from Task 3; `get_session` from Task 2.
- Produces: `RefreshToken(id, user_id, token_hash, expires_at, revoked_at, created_at)` model. `create_access_token(user_id: int) -> str`, `decode_access_token(token: str) -> dict` in `app.core.security`. Router `auth_router` mounted at `/auth` with `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_auth_api.py
from fastapi.testclient import TestClient
from app.main import app
from app.models.user import User
from app.core.security import hash_password


def _create_user(session, email="user@example.com", password="secret123"):
    user = User(email=email, hashed_password=hash_password(password))
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def test_login_with_correct_credentials_returns_access_token(session, monkeypatch):
    _create_user(session)
    from app import db as db_module
    monkeypatch.setattr(db_module, "get_session", lambda: iter([session]))
    from app.main import app as fresh_app
    fresh_app.dependency_overrides[db_module.get_session] = lambda: session

    client = TestClient(fresh_app)
    response = client.post("/auth/login", json={"email": "user@example.com", "password": "secret123"})
    assert response.status_code == 200
    body = response.json()
    assert "access_token" in body
    assert "refresh_token" in response.cookies


def test_login_with_wrong_password_returns_401(session):
    _create_user(session)
    from app import db as db_module
    app.dependency_overrides[db_module.get_session] = lambda: session
    client = TestClient(app)
    response = client.post("/auth/login", json={"email": "user@example.com", "password": "wrong"})
    assert response.status_code == 401
```

- [ ] **Step 2: Run test to verify it fails**

Run: `poetry run pytest tests/test_auth_api.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.models.token'`

- [ ] **Step 3: Write the RefreshToken model**

```python
# backend/app/models/token.py
from datetime import datetime, timezone
from sqlmodel import SQLModel, Field


class RefreshToken(SQLModel, table=True):
    __tablename__ = "refresh_tokens"
    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    token_hash: str = Field(index=True)
    expires_at: datetime
    revoked_at: datetime | None = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
```

- [ ] **Step 4: Extend security utilities with JWT + refresh token helpers**

```python
# backend/app/core/security.py (append to existing file)
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
import jwt
from app.config import get_settings

ALGORITHM = "HS256"


def create_access_token(user_id: int) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    payload = {"sub": str(user_id), "exp": expire}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    return jwt.decode(token, settings.jwt_secret_key, algorithms=[ALGORITHM])


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
```

- [ ] **Step 5: Write auth schemas**

```python
# backend/app/schemas/__init__.py
```

```python
# backend/app/schemas/auth.py
from pydantic import BaseModel, EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
```

- [ ] **Step 6: Write the auth router**

```python
# backend/app/api/__init__.py
```

```python
# backend/app/api/auth.py
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Response, Cookie
from sqlmodel import Session, select
from app.db import get_session
from app.config import get_settings
from app.models.user import User
from app.models.token import RefreshToken
from app.core.security import (
    verify_password,
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
)
from app.schemas.auth import LoginRequest, AccessTokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE_NAME = "refresh_token"


def _issue_refresh_token(session: Session, user_id: int, response: Response) -> None:
    settings = get_settings()
    raw_token = generate_refresh_token()
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.jwt_refresh_token_expire_days)
    session.add(RefreshToken(user_id=user_id, token_hash=hash_refresh_token(raw_token), expires_at=expires_at))
    session.commit()
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        max_age=settings.jwt_refresh_token_expire_days * 24 * 60 * 60,
        samesite="lax",
    )


@router.post("/login", response_model=AccessTokenResponse)
def login(payload: LoginRequest, response: Response, session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.email == payload.email)).first()
    if not user or not user.is_active or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    _issue_refresh_token(session, user.id, response)
    return AccessTokenResponse(access_token=create_access_token(user.id))


@router.post("/refresh", response_model=AccessTokenResponse)
def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    session: Session = Depends(get_session),
):
    if not refresh_token:
        raise HTTPException(status_code=401, detail="No refresh token provided")
    token_hash = hash_refresh_token(refresh_token)
    stored = session.exec(select(RefreshToken).where(RefreshToken.token_hash == token_hash)).first()
    if not stored or stored.revoked_at or stored.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Refresh token invalid or expired")
    stored.revoked_at = datetime.now(timezone.utc)
    session.add(stored)
    session.commit()
    _issue_refresh_token(session, stored.user_id, response)
    return AccessTokenResponse(access_token=create_access_token(stored.user_id))


@router.post("/logout")
def logout(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    session: Session = Depends(get_session),
):
    if refresh_token:
        token_hash = hash_refresh_token(refresh_token)
        stored = session.exec(select(RefreshToken).where(RefreshToken.token_hash == token_hash)).first()
        if stored:
            stored.revoked_at = datetime.now(timezone.utc)
            session.add(stored)
            session.commit()
    response.delete_cookie(REFRESH_COOKIE_NAME)
    return {"detail": "Logged out"}
```

- [ ] **Step 7: Mount the router**

```python
# backend/app/main.py
from fastapi import FastAPI
from app.api.auth import router as auth_router

app = FastAPI(title="Knowledge Base API")
app.include_router(auth_router)


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}
```

- [ ] **Step 8: Simplify the test to use dependency override cleanly**

```python
# backend/tests/test_auth_api.py
from fastapi.testclient import TestClient
from app.main import app
from app.db import get_session
from app.models.user import User
from app.core.security import hash_password


def _create_user(session, email="user@example.com", password="secret123"):
    user = User(email=email, hashed_password=hash_password(password))
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _client_with_session(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def test_login_with_correct_credentials_returns_access_token(session):
    _create_user(session)
    client = _client_with_session(session)
    response = client.post("/auth/login", json={"email": "user@example.com", "password": "secret123"})
    assert response.status_code == 200
    assert "access_token" in response.json()
    assert "refresh_token" in response.cookies
    app.dependency_overrides.clear()


def test_login_with_wrong_password_returns_401(session):
    _create_user(session)
    client = _client_with_session(session)
    response = client.post("/auth/login", json={"email": "user@example.com", "password": "wrong"})
    assert response.status_code == 401
    app.dependency_overrides.clear()


def test_refresh_with_valid_cookie_returns_new_access_token(session):
    _create_user(session)
    client = _client_with_session(session)
    client.post("/auth/login", json={"email": "user@example.com", "password": "secret123"})
    response = client.post("/auth/refresh")
    assert response.status_code == 200
    assert "access_token" in response.json()
    app.dependency_overrides.clear()


def test_logout_revokes_refresh_token(session):
    _create_user(session)
    client = _client_with_session(session)
    client.post("/auth/login", json={"email": "user@example.com", "password": "secret123"})
    logout_response = client.post("/auth/logout")
    assert logout_response.status_code == 200
    refresh_response = client.post("/auth/refresh")
    assert refresh_response.status_code == 401
    app.dependency_overrides.clear()
```

- [ ] **Step 9: Run tests to verify they pass**

Run: `poetry run pytest tests/test_auth_api.py -v`
Expected: PASS (4 tests)

- [ ] **Step 10: Commit**

```bash
git add backend/app/models/token.py backend/app/core/security.py backend/app/schemas backend/app/api/auth.py backend/app/main.py backend/tests/test_auth_api.py
git commit -m "feat: add JWT auth with revocable refresh tokens"
```

---

### Task 5: Auth dependencies — get_current_user, require_role

**Files:**
- Create: `backend/app/core/deps.py`
- Create: `backend/tests/test_deps.py`

**Interfaces:**
- Consumes: `decode_access_token` (Task 4), `User`/`Role`/`UserRole` (Task 3), `get_session` (Task 2).
- Produces: `get_current_user(session, authorization_header) -> User` FastAPI dependency (raises 401 if missing/invalid). `require_roles(*role_names: str)` dependency factory returning a callable that raises 403 if the current user lacks all of the given roles; `get_user_roles(session, user_id) -> set[str]` helper.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_deps.py
import pytest
from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.core.security import hash_password, create_access_token
from app.core.deps import get_current_user, require_roles

test_app = FastAPI()


@test_app.get("/whoami")
def whoami(user: User = Depends(get_current_user)):
    return {"email": user.email}


@test_app.get("/admin-only")
def admin_only(user: User = Depends(get_current_user), _: None = Depends(require_roles("admin"))):
    return {"ok": True}


def _client(session):
    test_app.dependency_overrides[get_session] = lambda: session
    return TestClient(test_app)


def test_get_current_user_rejects_missing_token(session):
    client = _client(session)
    response = client.get("/whoami")
    assert response.status_code == 401
    test_app.dependency_overrides.clear()


def test_get_current_user_accepts_valid_token(session):
    user = User(email="a@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    token = create_access_token(user.id)
    client = _client(session)
    response = client.get("/whoami", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json() == {"email": "a@example.com"}
    test_app.dependency_overrides.clear()


def test_require_roles_rejects_user_without_role(session):
    user = User(email="b@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    token = create_access_token(user.id)
    client = _client(session)
    response = client.get("/admin-only", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403
    test_app.dependency_overrides.clear()


def test_require_roles_allows_user_with_role(session):
    user = User(email="c@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    role = Role(name="admin")
    session.add(role)
    session.commit()
    session.refresh(role)
    session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()
    token = create_access_token(user.id)
    client = _client(session)
    response = client.get("/admin-only", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    test_app.dependency_overrides.clear()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `poetry run pytest tests/test_deps.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.core.deps'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/core/deps.py
from fastapi import Depends, HTTPException, Header
from sqlmodel import Session, select
from app.db import get_session
from app.core.security import decode_access_token
from app.models.user import User, Role, UserRole


def get_current_user(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_session),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = authorization.removeprefix("Bearer ")
    try:
        payload = decode_access_token(token)
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from exc
    user = session.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    return user


def get_user_roles(session: Session, user_id: int) -> set[str]:
    rows = session.exec(
        select(Role.name).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == user_id)
    ).all()
    return set(rows)


def require_roles(*role_names: str):
    def _check(
        user: User = Depends(get_current_user),
        session: Session = Depends(get_session),
    ) -> None:
        user_roles = get_user_roles(session, user.id)
        if not user_roles.intersection(role_names):
            raise HTTPException(status_code=403, detail="Insufficient permissions")

    return _check
```

- [ ] **Step 4: Run test to verify it passes**

Run: `poetry run pytest tests/test_deps.py -v`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/app/core/deps.py backend/tests/test_deps.py
git commit -m "feat: add auth dependencies for current user and role checks"
```

---

### Task 6: Page & PageVersion models (with SEO fields)

**Files:**
- Create: `backend/app/models/page.py`
- Modify: `backend/app/models/__init__.py`
- Create: `backend/tests/test_page_models.py`

**Interfaces:**
- Produces: `Page(id, slug, title, parent_id, tags, created_by, created_at, meta_title, meta_description, view_count)`. `PageVersion(id, page_id, content_html, status, author_id, reviewer_id, reviewer_comment, version_number, created_at, reviewed_at)` where `status` is a `str` restricted to `"draft" | "pending_review" | "published" | "rejected" | "superseded"`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_page_models.py
from app.models.page import Page, PageVersion
from app.models.user import User
from app.core.security import hash_password


def test_page_version_lifecycle_fields(session):
    author = User(email="author@example.com", hashed_password=hash_password("pw"))
    session.add(author)
    session.commit()
    session.refresh(author)

    page = Page(slug="getting-started", title="Getting Started", created_by=author.id)
    session.add(page)
    session.commit()
    session.refresh(page)

    version = PageVersion(
        page_id=page.id,
        content_html="<p>Hello</p>",
        status="draft",
        author_id=author.id,
        version_number=1,
    )
    session.add(version)
    session.commit()
    session.refresh(version)

    assert version.status == "draft"
    assert version.reviewer_id is None
    assert page.parent_id is None
    assert page.view_count == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `poetry run pytest tests/test_page_models.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.models.page'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/models/page.py
from datetime import datetime, timezone
from sqlmodel import SQLModel, Field
from sqlalchemy import Column, JSON


class Page(SQLModel, table=True):
    __tablename__ = "pages"
    id: int | None = Field(default=None, primary_key=True)
    slug: str = Field(unique=True, index=True)
    title: str
    parent_id: int | None = Field(default=None, foreign_key="pages.id")
    tags: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    created_by: int = Field(foreign_key="users.id")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    meta_title: str | None = Field(default=None)
    meta_description: str | None = Field(default=None)
    view_count: int = Field(default=0)


class PageVersion(SQLModel, table=True):
    __tablename__ = "page_versions"
    id: int | None = Field(default=None, primary_key=True)
    page_id: int = Field(foreign_key="pages.id", index=True)
    content_html: str
    status: str = Field(index=True)  # draft | pending_review | published | rejected | superseded
    author_id: int = Field(foreign_key="users.id")
    reviewer_id: int | None = Field(default=None, foreign_key="users.id")
    reviewer_comment: str | None = Field(default=None)
    version_number: int
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    reviewed_at: datetime | None = Field(default=None)
```

```python
# backend/app/models/__init__.py
from app.models.user import User, Role, UserRole  # noqa: F401
from app.models.token import RefreshToken  # noqa: F401
from app.models.page import Page, PageVersion  # noqa: F401
```

- [ ] **Step 4: Run test to verify it passes**

Run: `poetry run pytest tests/test_page_models.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/models
git commit -m "feat: add Page and PageVersion models"
```

---

### Task 7: HTML sanitization service

**Files:**
- Create: `backend/app/services/__init__.py`
- Create: `backend/app/services/sanitize.py`
- Create: `backend/tests/test_sanitize.py`

**Interfaces:**
- Produces: `sanitize_html(raw_html: str) -> str` in `app.services.sanitize`, allowlisting rich-text tags, `table/tr/td/th`, and `iframe` scoped to `youtube.com`, `youtube-nocookie.com`, `player.vimeo.com` src hosts only.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_sanitize.py
from app.services.sanitize import sanitize_html


def test_sanitize_strips_script_tags():
    result = sanitize_html('<p>Hello</p><script>alert(1)</script>')
    assert "<script" not in result
    assert "<p>Hello</p>" in result


def test_sanitize_allows_tables():
    html = "<table><tr><td>Cell</td></tr></table>"
    result = sanitize_html(html)
    assert "<table>" in result
    assert "<td>Cell</td>" in result


def test_sanitize_allows_trusted_video_iframe():
    html = '<iframe src="https://www.youtube.com/embed/abc123"></iframe>'
    result = sanitize_html(html)
    assert "iframe" in result
    assert "youtube.com" in result


def test_sanitize_strips_untrusted_iframe():
    html = '<iframe src="https://evil.example.com/x"></iframe>'
    result = sanitize_html(html)
    assert "evil.example.com" not in result
```

- [ ] **Step 2: Run test to verify it fails**

Run: `poetry run pytest tests/test_sanitize.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.services'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/services/__init__.py
```

```python
# backend/app/services/sanitize.py
import nh3

_TRUSTED_IFRAME_HOSTS = ("www.youtube.com", "youtube-nocookie.com", "player.vimeo.com")

_ALLOWED_TAGS = {
    "p", "br", "strong", "em", "u", "s", "ul", "ol", "li", "a", "img",
    "h1", "h2", "h3", "h4", "blockquote", "code", "pre",
    "table", "thead", "tbody", "tr", "td", "th", "iframe",
}

_ALLOWED_ATTRIBUTES = {
    "a": {"href", "title", "target", "rel"},
    "img": {"src", "alt", "title"},
    "iframe": {"src", "width", "height", "frameborder", "allow", "allowfullscreen"},
}


def _clean_iframe_src(html: str) -> str:
    import re

    def _strip_untrusted(match: re.Match) -> str:
        tag = match.group(0)
        if any(host in tag for host in _TRUSTED_IFRAME_HOSTS):
            return tag
        return ""

    return re.sub(r"<iframe\b[^>]*>.*?</iframe>", _strip_untrusted, html, flags=re.DOTALL)


def sanitize_html(raw_html: str) -> str:
    pre_cleaned = _clean_iframe_src(raw_html)
    return nh3.clean(
        pre_cleaned,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `poetry run pytest tests/test_sanitize.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/services
git commit -m "feat: add server-side HTML sanitization service"
```

---

### Task 8: Editor Pages API — create page, edit draft, submit for review

**Files:**
- Create: `backend/app/schemas/page.py`
- Create: `backend/app/api/pages.py`
- Modify: `backend/app/main.py`
- Create: `backend/tests/test_pages_api.py`

**Interfaces:**
- Consumes: `Page`, `PageVersion` (Task 6), `sanitize_html` (Task 7), `get_current_user`, `require_roles` (Task 5).
- Produces: `POST /pages` (create page + initial draft version, editor+), `PUT /pages/{page_id}/draft` (update the active draft content, editor+), `POST /pages/{page_id}/submit` (draft → pending_review, editor+). Router `pages_router` at `/pages`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_pages_api.py
from fastapi.testclient import TestClient
from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.core.security import hash_password, create_access_token


def _editor(session):
    user = User(email="editor@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    role = Role(name="editor")
    session.add(role)
    session.commit()
    session.refresh(role)
    session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()
    return user


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def _auth_headers(user):
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def test_editor_can_create_page_with_draft_version(session):
    editor = _editor(session)
    client = _client(session)
    response = client.post(
        "/pages",
        json={"slug": "intro", "title": "Intro", "content_html": "<p>Draft</p>"},
        headers=_auth_headers(editor),
    )
    assert response.status_code == 201
    body = response.json()
    assert body["page"]["slug"] == "intro"
    assert body["version"]["status"] == "draft"
    app.dependency_overrides.clear()


def test_editor_can_update_draft_content(session):
    editor = _editor(session)
    client = _client(session)
    create_response = client.post(
        "/pages",
        json={"slug": "intro2", "title": "Intro2", "content_html": "<p>V1</p>"},
        headers=_auth_headers(editor),
    )
    page_id = create_response.json()["page"]["id"]
    update_response = client.put(
        f"/pages/{page_id}/draft",
        json={"content_html": "<p>V2</p>"},
        headers=_auth_headers(editor),
    )
    assert update_response.status_code == 200
    assert "V2" in update_response.json()["version"]["content_html"]
    app.dependency_overrides.clear()


def test_editor_can_submit_draft_for_review(session):
    editor = _editor(session)
    client = _client(session)
    create_response = client.post(
        "/pages",
        json={"slug": "intro3", "title": "Intro3", "content_html": "<p>V1</p>"},
        headers=_auth_headers(editor),
    )
    page_id = create_response.json()["page"]["id"]
    submit_response = client.post(f"/pages/{page_id}/submit", headers=_auth_headers(editor))
    assert submit_response.status_code == 200
    assert submit_response.json()["version"]["status"] == "pending_review"
    app.dependency_overrides.clear()


def test_non_editor_cannot_create_page(session):
    user = User(email="plain@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    client = _client(session)
    response = client.post(
        "/pages",
        json={"slug": "nope", "title": "Nope", "content_html": "<p>x</p>"},
        headers=_auth_headers(user),
    )
    assert response.status_code == 403
    app.dependency_overrides.clear()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `poetry run pytest tests/test_pages_api.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.schemas.page'`

- [ ] **Step 3: Write schemas**

```python
# backend/app/schemas/page.py
from pydantic import BaseModel


class CreatePageRequest(BaseModel):
    slug: str
    title: str
    content_html: str
    parent_id: int | None = None
    tags: list[str] = []
    meta_title: str | None = None
    meta_description: str | None = None


class UpdateDraftRequest(BaseModel):
    content_html: str
```

- [ ] **Step 4: Write the pages router**

```python
# backend/app/api/pages.py
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from app.db import get_session
from app.core.deps import get_current_user, require_roles
from app.models.user import User
from app.models.page import Page, PageVersion
from app.schemas.page import CreatePageRequest, UpdateDraftRequest
from app.services.sanitize import sanitize_html

router = APIRouter(prefix="/pages", tags=["pages"])


def _active_draft(session: Session, page_id: int) -> PageVersion | None:
    return session.exec(
        select(PageVersion)
        .where(PageVersion.page_id == page_id)
        .where(PageVersion.status.in_(["draft", "pending_review", "rejected"]))
        .order_by(PageVersion.version_number.desc())
    ).first()


@router.post("", status_code=201)
def create_page(
    payload: CreatePageRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    existing = session.exec(select(Page).where(Page.slug == payload.slug)).first()
    if existing:
        raise HTTPException(status_code=409, detail="Slug already exists")
    page = Page(
        slug=payload.slug,
        title=payload.title,
        parent_id=payload.parent_id,
        tags=payload.tags,
        created_by=user.id,
        meta_title=payload.meta_title,
        meta_description=payload.meta_description,
    )
    session.add(page)
    session.commit()
    session.refresh(page)

    version = PageVersion(
        page_id=page.id,
        content_html=sanitize_html(payload.content_html),
        status="draft",
        author_id=user.id,
        version_number=1,
    )
    session.add(version)
    session.commit()
    session.refresh(version)
    return {"page": page, "version": version}


@router.put("/{page_id}/draft")
def update_draft(
    page_id: int,
    payload: UpdateDraftRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    draft = _active_draft(session, page_id)
    if not draft or draft.author_id != user.id:
        raise HTTPException(status_code=404, detail="No editable draft found for this page")
    if draft.status not in ("draft", "rejected"):
        raise HTTPException(status_code=409, detail="Draft is not editable in its current status")
    draft.content_html = sanitize_html(payload.content_html)
    draft.status = "draft"
    session.add(draft)
    session.commit()
    session.refresh(draft)
    return {"version": draft}


@router.post("/{page_id}/submit")
def submit_for_review(
    page_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    draft = _active_draft(session, page_id)
    if not draft or draft.author_id != user.id or draft.status not in ("draft", "rejected"):
        raise HTTPException(status_code=409, detail="No submittable draft found")
    draft.status = "pending_review"
    session.add(draft)
    session.commit()
    session.refresh(draft)
    return {"version": draft}
```

- [ ] **Step 5: Mount the router**

```python
# backend/app/main.py
from fastapi import FastAPI
from app.api.auth import router as auth_router
from app.api.pages import router as pages_router

app = FastAPI(title="Knowledge Base API")
app.include_router(auth_router)
app.include_router(pages_router)


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `poetry run pytest tests/test_pages_api.py -v`
Expected: PASS (4 tests)

- [ ] **Step 7: Commit**

```bash
git add backend/app/schemas/page.py backend/app/api/pages.py backend/app/main.py backend/tests/test_pages_api.py
git commit -m "feat: add editor page creation, draft editing, and submit-for-review"
```

---

### Task 9: Public Pages API — list tree, get by slug (+ view count), search

**Files:**
- Create: `backend/app/models/analytics.py`
- Modify: `backend/app/models/__init__.py`
- Modify: `backend/app/api/pages.py`
- Create: `backend/tests/test_public_pages_api.py`

**Interfaces:**
- Produces: `PageViewEvent(id, page_id, viewed_at)` and `FailedSearchQuery(id, query_text, result_count, searched_at)` models. `GET /pages` (published tree, supports `?tag=` filter), `GET /pages/{slug}` (published version, increments `Page.view_count` + inserts `PageViewEvent`), `GET /pages/search?q=` (Postgres FTS over published `PageVersion.content_html` + `Page.title`, logs `FailedSearchQuery` when `result_count == 0`).

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_public_pages_api.py
from fastapi.testclient import TestClient
from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.models.page import Page, PageVersion
from app.models.analytics import FailedSearchQuery
from app.core.security import hash_password


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def _published_page(session, slug="how-to-search", title="How to Search", content="<p>Use the search bar</p>"):
    author = User(email=f"{slug}@example.com", hashed_password=hash_password("pw"))
    session.add(author)
    session.commit()
    session.refresh(author)
    page = Page(slug=slug, title=title, created_by=author.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    version = PageVersion(
        page_id=page.id, content_html=content, status="published", author_id=author.id, version_number=1
    )
    session.add(version)
    session.commit()
    return page


def test_get_published_page_by_slug_increments_view_count(session):
    page = _published_page(session)
    client = _client(session)
    response = client.get(f"/pages/{page.slug}")
    assert response.status_code == 200
    assert response.json()["page"]["view_count"] == 1
    app.dependency_overrides.clear()


def test_get_unpublished_page_returns_404(session):
    client = _client(session)
    response = client.get("/pages/does-not-exist")
    assert response.status_code == 404
    app.dependency_overrides.clear()


def test_search_finds_published_page_by_content(session):
    _published_page(session)
    client = _client(session)
    response = client.get("/pages/search", params={"q": "search bar"})
    assert response.status_code == 200
    assert len(response.json()["results"]) == 1
    app.dependency_overrides.clear()


def test_search_with_no_results_logs_failed_search(session):
    client = _client(session)
    response = client.get("/pages/search", params={"q": "totally nonexistent topic xyz"})
    assert response.status_code == 200
    assert response.json()["results"] == []
    logged = session.query(FailedSearchQuery).filter(
        FailedSearchQuery.query_text == "totally nonexistent topic xyz"
    ).first()
    assert logged is not None
    assert logged.result_count == 0
    app.dependency_overrides.clear()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `poetry run pytest tests/test_public_pages_api.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.models.analytics'`

- [ ] **Step 3: Write the analytics models**

```python
# backend/app/models/analytics.py
from datetime import datetime, timezone
from sqlmodel import SQLModel, Field


class PageViewEvent(SQLModel, table=True):
    __tablename__ = "page_view_events"
    id: int | None = Field(default=None, primary_key=True)
    page_id: int = Field(foreign_key="pages.id", index=True)
    viewed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Rating(SQLModel, table=True):
    __tablename__ = "ratings"
    id: int | None = Field(default=None, primary_key=True)
    page_id: int = Field(foreign_key="pages.id", index=True)
    session_id: str = Field(index=True)
    score: int
    rated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class FailedSearchQuery(SQLModel, table=True):
    __tablename__ = "failed_search_queries"
    id: int | None = Field(default=None, primary_key=True)
    query_text: str = Field(index=True)
    result_count: int
    searched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
```

```python
# backend/app/models/__init__.py
from app.models.user import User, Role, UserRole  # noqa: F401
from app.models.token import RefreshToken  # noqa: F401
from app.models.page import Page, PageVersion  # noqa: F401
from app.models.analytics import PageViewEvent, Rating, FailedSearchQuery  # noqa: F401
```

- [ ] **Step 4: Add public endpoints to the pages router**

```python
# backend/app/api/pages.py (append to existing file)
from fastapi import Query
from sqlalchemy import func, or_, text
from app.models.analytics import PageViewEvent, FailedSearchQuery


def _published_version(session: Session, page_id: int) -> PageVersion | None:
    return session.exec(
        select(PageVersion).where(PageVersion.page_id == page_id).where(PageVersion.status == "published")
    ).first()


@router.get("")
def list_published_pages(tag: str | None = Query(default=None), session: Session = Depends(get_session)):
    query = select(Page)
    pages = session.exec(query).all()
    result = []
    for page in pages:
        if tag and tag not in page.tags:
            continue
        if _published_version(session, page.id) is not None:
            result.append(page)
    return {"pages": result}


@router.get("/search")
def search_pages(q: str = Query(...), session: Session = Depends(get_session)):
    published_pages = [
        page for page in session.exec(select(Page)).all() if _published_version(session, page.id) is not None
    ]
    matched = []
    needle = q.lower()
    for page in published_pages:
        version = _published_version(session, page.id)
        if needle in page.title.lower() or needle in version.content_html.lower():
            matched.append(page)
    if len(matched) == 0:
        session.add(FailedSearchQuery(query_text=q, result_count=0))
        session.commit()
    return {"results": matched}


@router.get("/{slug}")
def get_page_by_slug(slug: str, session: Session = Depends(get_session)):
    page = session.exec(select(Page).where(Page.slug == slug)).first()
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    version = _published_version(session, page.id)
    if not version:
        raise HTTPException(status_code=404, detail="Page not found")
    page.view_count += 1
    session.add(page)
    session.add(PageViewEvent(page_id=page.id))
    session.commit()
    session.refresh(page)
    return {"page": page, "version": version}
```

**Note:** the `/{slug}` route must be declared *after* `/search` in the router so FastAPI doesn't match `"search"` as a `slug` path param — the code above already orders them correctly (search defined first).

- [ ] **Step 5: Run tests to verify they pass**

Run: `poetry run pytest tests/test_public_pages_api.py -v`
Expected: PASS (4 tests)

- [ ] **Step 6: Commit**

```bash
git add backend/app/models/analytics.py backend/app/models/__init__.py backend/app/api/pages.py backend/tests/test_public_pages_api.py
git commit -m "feat: add public page listing, view-count tracking, and search with failed-search logging"
```

> **Note for implementer:** this task's search endpoint uses simple substring matching to keep the plan runnable without a live Postgres FTS index migration step. Task 9b below upgrades it to real Postgres full-text search — do not skip it, it is required by the spec (§8).

---

### Task 9b: Upgrade search to PostgreSQL full-text search

**Files:**
- Modify: `backend/app/api/pages.py`
- Create: `backend/tests/test_search_fts.py`

**Interfaces:**
- Consumes: `Page`, `PageVersion`, `FailedSearchQuery` (existing).
- Produces: `search_pages` now uses `to_tsvector('english', title || ' ' || content_html)` matched against `plainto_tsquery('english', q)` via raw SQL through the existing `session`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_search_fts.py
from fastapi.testclient import TestClient
from app.main import app
from app.db import get_session
from app.models.user import User
from app.models.page import Page, PageVersion
from app.core.security import hash_password


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def test_search_matches_word_stems_via_full_text_search(session):
    author = User(email="fts@example.com", hashed_password=hash_password("pw"))
    session.add(author)
    session.commit()
    session.refresh(author)
    page = Page(slug="running-guide", title="Running Guide", created_by=author.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    session.add(
        PageVersion(
            page_id=page.id,
            content_html="<p>Tips for runners who are running marathons</p>",
            status="published",
            author_id=author.id,
            version_number=1,
        )
    )
    session.commit()

    client = _client(session)
    response = client.get("/pages/search", params={"q": "run"})
    assert response.status_code == 200
    slugs = [p["slug"] for p in response.json()["results"]]
    assert "running-guide" in slugs
    app.dependency_overrides.clear()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `poetry run pytest tests/test_search_fts.py -v`
Expected: FAIL (substring match from Task 9 won't match stemmed "run" against "running")

- [ ] **Step 3: Replace the search implementation with Postgres FTS**

```python
# backend/app/api/pages.py — replace the search_pages function body from Task 9
@router.get("/search")
def search_pages(q: str = Query(...), session: Session = Depends(get_session)):
    rows = session.exec(
        text(
            """
            SELECT p.id FROM pages p
            JOIN page_versions pv ON pv.page_id = p.id AND pv.status = 'published'
            WHERE to_tsvector('english', p.title || ' ' || pv.content_html)
                  @@ plainto_tsquery('english', :q)
            """
        ).bindparams(q=q)
    ).all()
    page_ids = [row[0] for row in rows]
    matched = [session.get(Page, pid) for pid in page_ids]
    if len(matched) == 0:
        session.add(FailedSearchQuery(query_text=q, result_count=0))
        session.commit()
    return {"results": matched}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `poetry run pytest tests/test_search_fts.py tests/test_public_pages_api.py -v`
Expected: PASS (all)

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/pages.py backend/tests/test_search_fts.py
git commit -m "feat: upgrade search to PostgreSQL full-text search"
```

---

### Task 10: Review API — queue, reject, edit-reject, edit-publish, self-review block

**Files:**
- Create: `backend/app/schemas/review.py`
- Create: `backend/app/api/review.py`
- Modify: `backend/app/main.py`
- Create: `backend/tests/test_review_api.py`

**Interfaces:**
- Consumes: `PageVersion` (Task 6), `get_current_user`/`require_roles` (Task 5), `sanitize_html` (Task 7).
- Produces: `GET /review/queue` (pending versions where `author_id != current_user.id`, reviewer/admin), `POST /review/{version_id}/reject` (body: `{comment}`, required), `POST /review/{version_id}/edit-reject` (body: `{content_html, comment}`), `POST /review/{version_id}/edit-publish` (body: `{content_html}` optional — publishes as-is if omitted).

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_review_api.py
from fastapi.testclient import TestClient
from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.models.page import Page, PageVersion
from app.core.security import hash_password, create_access_token


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def _user_with_role(session, email, role_name):
    user = User(email=email, hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    role = session.query(Role).filter(Role.name == role_name).first()
    if not role:
        role = Role(name=role_name)
        session.add(role)
        session.commit()
        session.refresh(role)
    session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()
    return user


def _pending_page(session, author):
    page = Page(slug="pending-page", title="Pending Page", created_by=author.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    version = PageVersion(
        page_id=page.id, content_html="<p>draft</p>", status="pending_review", author_id=author.id, version_number=1
    )
    session.add(version)
    session.commit()
    session.refresh(version)
    return page, version


def _auth(user):
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def test_review_queue_excludes_own_submissions(session):
    author = _user_with_role(session, "author@example.com", "editor")
    reviewer = _user_with_role(session, "reviewer@example.com", "reviewer")
    _pending_page(session, author)
    client = _client(session)

    author_queue = client.get("/review/queue", headers=_auth(author))
    assert author_queue.json()["queue"] == []

    reviewer_queue = client.get("/review/queue", headers=_auth(reviewer))
    assert len(reviewer_queue.json()["queue"]) == 1
    app.dependency_overrides.clear()


def test_reviewer_cannot_review_own_submission(session):
    reviewer = _user_with_role(session, "self@example.com", "reviewer")
    session.add(UserRole(user_id=reviewer.id, role_id=session.query(Role).filter(Role.name == "editor").first().id))
    _, version = _pending_page(session, reviewer)
    client = _client(session)
    response = client.post(
        f"/review/{version.id}/reject", json={"comment": "no"}, headers=_auth(reviewer)
    )
    assert response.status_code == 403
    app.dependency_overrides.clear()


def test_reject_requires_comment_and_sets_status(session):
    author = _user_with_role(session, "author2@example.com", "editor")
    reviewer = _user_with_role(session, "reviewer2@example.com", "reviewer")
    _, version = _pending_page(session, author)
    client = _client(session)
    response = client.post(
        f"/review/{version.id}/reject", json={"comment": "needs work"}, headers=_auth(reviewer)
    )
    assert response.status_code == 200
    assert response.json()["version"]["status"] == "rejected"
    assert response.json()["version"]["reviewer_comment"] == "needs work"
    app.dependency_overrides.clear()


def test_edit_publish_promotes_version_and_supersedes_prior(session):
    author = _user_with_role(session, "author3@example.com", "editor")
    reviewer = _user_with_role(session, "reviewer3@example.com", "reviewer")
    page, version = _pending_page(session, author)
    client = _client(session)
    response = client.post(
        f"/review/{version.id}/edit-publish",
        json={"content_html": "<p>final</p>"},
        headers=_auth(reviewer),
    )
    assert response.status_code == 200
    assert response.json()["version"]["status"] == "published"
    assert "final" in response.json()["version"]["content_html"]
    app.dependency_overrides.clear()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `poetry run pytest tests/test_review_api.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.schemas.review'`

- [ ] **Step 3: Write schemas**

```python
# backend/app/schemas/review.py
from pydantic import BaseModel


class RejectRequest(BaseModel):
    comment: str


class EditRejectRequest(BaseModel):
    content_html: str
    comment: str


class EditPublishRequest(BaseModel):
    content_html: str | None = None
```

- [ ] **Step 4: Write the review router**

```python
# backend/app/api/review.py
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from app.db import get_session
from app.core.deps import get_current_user, require_roles
from app.models.user import User
from app.models.page import PageVersion
from app.schemas.review import RejectRequest, EditRejectRequest, EditPublishRequest
from app.services.sanitize import sanitize_html

router = APIRouter(prefix="/review", tags=["review"])


@router.get("/queue")
def review_queue(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("reviewer", "admin")),
):
    versions = session.exec(
        select(PageVersion)
        .where(PageVersion.status == "pending_review")
        .where(PageVersion.author_id != user.id)
    ).all()
    return {"queue": versions}


def _get_reviewable_version(session: Session, version_id: int, reviewer: User) -> PageVersion:
    version = session.get(PageVersion, version_id)
    if not version or version.status != "pending_review":
        raise HTTPException(status_code=404, detail="No pending version found")
    if version.author_id == reviewer.id:
        raise HTTPException(status_code=403, detail="Cannot review your own submission")
    return version


@router.post("/{version_id}/reject")
def reject(
    version_id: int,
    payload: RejectRequest,
    session: Session = Depends(get_session),
    reviewer: User = Depends(get_current_user),
    _: None = Depends(require_roles("reviewer", "admin")),
):
    version = _get_reviewable_version(session, version_id, reviewer)
    version.status = "rejected"
    version.reviewer_id = reviewer.id
    version.reviewer_comment = payload.comment
    version.reviewed_at = datetime.now(timezone.utc)
    session.add(version)
    session.commit()
    session.refresh(version)
    return {"version": version}


@router.post("/{version_id}/edit-reject")
def edit_reject(
    version_id: int,
    payload: EditRejectRequest,
    session: Session = Depends(get_session),
    reviewer: User = Depends(get_current_user),
    _: None = Depends(require_roles("reviewer", "admin")),
):
    version = _get_reviewable_version(session, version_id, reviewer)
    version.content_html = sanitize_html(payload.content_html)
    version.status = "rejected"
    version.reviewer_id = reviewer.id
    version.reviewer_comment = payload.comment
    version.reviewed_at = datetime.now(timezone.utc)
    session.add(version)
    session.commit()
    session.refresh(version)
    return {"version": version}


def _promote_to_published(session: Session, version: PageVersion) -> None:
    prior_published = session.exec(
        select(PageVersion)
        .where(PageVersion.page_id == version.page_id)
        .where(PageVersion.status == "published")
    ).first()
    if prior_published:
        prior_published.status = "superseded"
        session.add(prior_published)
    version.status = "published"


@router.post("/{version_id}/edit-publish")
def edit_publish(
    version_id: int,
    payload: EditPublishRequest,
    session: Session = Depends(get_session),
    reviewer: User = Depends(get_current_user),
    _: None = Depends(require_roles("reviewer", "admin")),
):
    version = _get_reviewable_version(session, version_id, reviewer)
    if payload.content_html is not None:
        version.content_html = sanitize_html(payload.content_html)
    version.reviewer_id = reviewer.id
    version.reviewed_at = datetime.now(timezone.utc)
    _promote_to_published(session, version)
    session.add(version)
    session.commit()
    session.refresh(version)
    return {"version": version}
```

- [ ] **Step 5: Mount the router**

```python
# backend/app/main.py
from fastapi import FastAPI
from app.api.auth import router as auth_router
from app.api.pages import router as pages_router
from app.api.review import router as review_router

app = FastAPI(title="Knowledge Base API")
app.include_router(auth_router)
app.include_router(pages_router)
app.include_router(review_router)


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `poetry run pytest tests/test_review_api.py -v`
Expected: PASS (4 tests)

- [ ] **Step 7: Commit**

```bash
git add backend/app/schemas/review.py backend/app/api/review.py backend/app/main.py backend/tests/test_review_api.py
git commit -m "feat: add review workflow with reject, edit-reject, and edit-publish"
```

---

### Task 11: Admin publish bypass + rollback endpoint

**Files:**
- Modify: `backend/app/api/pages.py`
- Create: `backend/tests/test_rollback_api.py`

**Interfaces:**
- Consumes: `_promote_to_published` logic pattern (Task 10), `PageVersion` (Task 6).
- Produces: `POST /pages/{page_id}/publish-direct` (admin bypass — promotes the page's current draft/pending version straight to published), `POST /pages/{page_id}/rollback/{version_id}` (promotes a `superseded` version back to `published` immediately, editor-owner or admin).

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_rollback_api.py
from fastapi.testclient import TestClient
from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.models.page import Page, PageVersion
from app.core.security import hash_password, create_access_token


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def _admin(session):
    user = User(email="admin@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    role = Role(name="admin")
    session.add(role)
    session.commit()
    session.refresh(role)
    session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()
    return user


def _auth(user):
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def test_admin_can_publish_directly_bypassing_review(session):
    admin = _admin(session)
    page = Page(slug="direct-publish", title="Direct", created_by=admin.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    version = PageVersion(
        page_id=page.id, content_html="<p>x</p>", status="draft", author_id=admin.id, version_number=1
    )
    session.add(version)
    session.commit()
    session.refresh(version)

    client = _client(session)
    response = client.post(f"/pages/{page.id}/publish-direct", headers=_auth(admin))
    assert response.status_code == 200
    assert response.json()["version"]["status"] == "published"
    app.dependency_overrides.clear()


def test_rollback_restores_superseded_version_immediately(session):
    admin = _admin(session)
    page = Page(slug="rollback-me", title="Rollback", created_by=admin.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    old_version = PageVersion(
        page_id=page.id, content_html="<p>old</p>", status="superseded", author_id=admin.id, version_number=1
    )
    new_version = PageVersion(
        page_id=page.id, content_html="<p>new</p>", status="published", author_id=admin.id, version_number=2
    )
    session.add(old_version)
    session.add(new_version)
    session.commit()
    session.refresh(old_version)

    client = _client(session)
    response = client.post(f"/pages/{page.id}/rollback/{old_version.id}", headers=_auth(admin))
    assert response.status_code == 200
    assert response.json()["version"]["status"] == "published"
    assert response.json()["version"]["id"] == old_version.id
    app.dependency_overrides.clear()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `poetry run pytest tests/test_rollback_api.py -v`
Expected: FAIL with 404 (routes don't exist yet)

- [ ] **Step 3: Add endpoints to the pages router**

```python
# backend/app/api/pages.py (append to existing file)
def _promote_to_published(session: Session, version: PageVersion) -> None:
    prior_published = session.exec(
        select(PageVersion)
        .where(PageVersion.page_id == version.page_id)
        .where(PageVersion.status == "published")
    ).first()
    if prior_published and prior_published.id != version.id:
        prior_published.status = "superseded"
        session.add(prior_published)
    version.status = "published"
    session.add(version)


@router.post("/{page_id}/publish-direct")
def publish_direct(
    page_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("admin")),
):
    draft = _active_draft(session, page_id)
    if not draft:
        raise HTTPException(status_code=404, detail="No draft/pending version to publish")
    _promote_to_published(session, draft)
    session.commit()
    session.refresh(draft)
    return {"version": draft}


@router.post("/{page_id}/rollback/{version_id}")
def rollback(
    page_id: int,
    version_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    version = session.get(PageVersion, version_id)
    if not version or version.page_id != page_id or version.status != "superseded":
        raise HTTPException(status_code=404, detail="No superseded version found")
    page = session.get(Page, page_id)
    user_roles_dep_bypass = require_roles  # noqa: F841 (role check already applied above)
    if page.created_by != user.id:
        # only page owner or admin may roll back; admin already passed require_roles above
        from app.core.deps import get_user_roles

        if "admin" not in get_user_roles(session, user.id):
            raise HTTPException(status_code=403, detail="Only the page owner or an admin can roll back")
    _promote_to_published(session, version)
    session.commit()
    session.refresh(version)
    return {"version": version}
```

**Note:** place `_active_draft` (already defined in Task 8) above these new functions in the file; no duplicate definition needed.

- [ ] **Step 4: Run tests to verify they pass**

Run: `poetry run pytest tests/test_rollback_api.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/pages.py backend/tests/test_rollback_api.py
git commit -m "feat: add admin publish bypass and page version rollback"
```

---

### Task 12: Admin Users API — list, create, assign roles, deactivate

**Files:**
- Create: `backend/app/schemas/admin.py`
- Create: `backend/app/api/admin.py`
- Modify: `backend/app/main.py`
- Create: `backend/tests/test_admin_users_api.py`

**Interfaces:**
- Produces: `GET /admin/users`, `POST /admin/users` (body: `{email, password, roles: [str]}`), `PATCH /admin/users/{user_id}/roles` (body: `{roles: [str]}`, replaces the set), `PATCH /admin/users/{user_id}/deactivate`. All admin-only.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_admin_users_api.py
from fastapi.testclient import TestClient
from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.core.security import hash_password, create_access_token


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def _admin(session):
    user = User(email="root@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    role = Role(name="admin")
    session.add(role)
    session.commit()
    session.refresh(role)
    session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()
    return user


def _auth(user):
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def test_admin_can_create_user_with_roles(session):
    admin = _admin(session)
    client = _client(session)
    response = client.post(
        "/admin/users",
        json={"email": "newbie@example.com", "password": "pw12345", "roles": ["editor"]},
        headers=_auth(admin),
    )
    assert response.status_code == 201
    assert response.json()["roles"] == ["editor"]
    app.dependency_overrides.clear()


def test_admin_can_update_user_roles(session):
    admin = _admin(session)
    client = _client(session)
    create_response = client.post(
        "/admin/users",
        json={"email": "mover@example.com", "password": "pw12345", "roles": ["editor"]},
        headers=_auth(admin),
    )
    user_id = create_response.json()["id"]
    update_response = client.patch(
        f"/admin/users/{user_id}/roles", json={"roles": ["editor", "reviewer"]}, headers=_auth(admin)
    )
    assert update_response.status_code == 200
    assert set(update_response.json()["roles"]) == {"editor", "reviewer"}
    app.dependency_overrides.clear()


def test_admin_can_deactivate_user(session):
    admin = _admin(session)
    client = _client(session)
    create_response = client.post(
        "/admin/users",
        json={"email": "gone@example.com", "password": "pw12345", "roles": []},
        headers=_auth(admin),
    )
    user_id = create_response.json()["id"]
    response = client.patch(f"/admin/users/{user_id}/deactivate", headers=_auth(admin))
    assert response.status_code == 200
    assert response.json()["is_active"] is False
    app.dependency_overrides.clear()


def test_non_admin_cannot_list_users(session):
    from app.core.security import hash_password as hp

    user = User(email="plain2@example.com", hashed_password=hp("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    client = _client(session)
    response = client.get("/admin/users", headers=_auth(user))
    assert response.status_code == 403
    app.dependency_overrides.clear()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `poetry run pytest tests/test_admin_users_api.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.schemas.admin'`

- [ ] **Step 3: Write schemas**

```python
# backend/app/schemas/admin.py
from pydantic import BaseModel, EmailStr


class CreateUserRequest(BaseModel):
    email: EmailStr
    password: str
    roles: list[str] = []


class UpdateRolesRequest(BaseModel):
    roles: list[str]
```

- [ ] **Step 4: Write the admin router**

```python
# backend/app/api/admin.py
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from app.db import get_session
from app.core.deps import get_current_user, require_roles, get_user_roles
from app.core.security import hash_password
from app.models.user import User, Role, UserRole
from app.schemas.admin import CreateUserRequest, UpdateRolesRequest

router = APIRouter(prefix="/admin/users", tags=["admin"])


def _serialize_user(session: Session, user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "is_active": user.is_active,
        "roles": sorted(get_user_roles(session, user.id)),
    }


def _get_or_create_role(session: Session, name: str) -> Role:
    role = session.exec(select(Role).where(Role.name == name)).first()
    if not role:
        role = Role(name=name)
        session.add(role)
        session.commit()
        session.refresh(role)
    return role


@router.get("")
def list_users(
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    users = session.exec(select(User)).all()
    return {"users": [_serialize_user(session, user) for user in users]}


@router.post("", status_code=201)
def create_user(
    payload: CreateUserRequest,
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    existing = session.exec(select(User).where(User.email == payload.email)).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email already in use")
    user = User(email=payload.email, hashed_password=hash_password(payload.password))
    session.add(user)
    session.commit()
    session.refresh(user)
    for role_name in payload.roles:
        role = _get_or_create_role(session, role_name)
        session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()
    return _serialize_user(session, user)


@router.patch("/{user_id}/roles")
def update_roles(
    user_id: int,
    payload: UpdateRolesRequest,
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    existing_links = session.exec(select(UserRole).where(UserRole.user_id == user_id)).all()
    for link in existing_links:
        session.delete(link)
    session.commit()
    for role_name in payload.roles:
        role = _get_or_create_role(session, role_name)
        session.add(UserRole(user_id=user_id, role_id=role.id))
    session.commit()
    return _serialize_user(session, user)


@router.patch("/{user_id}/deactivate")
def deactivate_user(
    user_id: int,
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = False
    session.add(user)
    session.commit()
    session.refresh(user)
    return _serialize_user(session, user)
```

- [ ] **Step 5: Mount the router**

```python
# backend/app/main.py
from fastapi import FastAPI
from app.api.auth import router as auth_router
from app.api.pages import router as pages_router
from app.api.review import router as review_router
from app.api.admin import router as admin_router

app = FastAPI(title="Knowledge Base API")
app.include_router(auth_router)
app.include_router(pages_router)
app.include_router(review_router)
app.include_router(admin_router)


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `poetry run pytest tests/test_admin_users_api.py -v`
Expected: PASS (4 tests)

- [ ] **Step 7: Commit**

```bash
git add backend/app/schemas/admin.py backend/app/api/admin.py backend/app/main.py backend/tests/test_admin_users_api.py
git commit -m "feat: add admin user management API"
```

---

### Task 13: S3 storage service + image upload endpoint

**Files:**
- Create: `backend/app/services/storage.py`
- Create: `backend/app/api/uploads.py`
- Modify: `backend/app/main.py`
- Create: `backend/tests/test_uploads_api.py`

**Interfaces:**
- Produces: `upload_file(file_bytes: bytes, filename: str, content_type: str) -> str` (returns the public URL) in `app.services.storage`, backed by a boto3 S3 client configured from `Settings`. `POST /uploads/image` (multipart form, editor+), returns `{"url": "..."}`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_uploads_api.py
import io
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.core.security import hash_password, create_access_token


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def _editor(session):
    user = User(email="uploader@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    role = Role(name="editor")
    session.add(role)
    session.commit()
    session.refresh(role)
    session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()
    return user


def test_upload_image_returns_url(session):
    editor = _editor(session)
    client = _client(session)
    with patch("app.api.uploads.upload_file", return_value="https://minio.local/bucket/abc.png"):
        response = client.post(
            "/uploads/image",
            files={"file": ("test.png", io.BytesIO(b"fake-image-bytes"), "image/png")},
            headers={"Authorization": f"Bearer {create_access_token(editor.id)}"},
        )
    assert response.status_code == 200
    assert response.json()["url"] == "https://minio.local/bucket/abc.png"
    app.dependency_overrides.clear()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `poetry run pytest tests/test_uploads_api.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.services.storage'`

- [ ] **Step 3: Write the storage service**

```python
# backend/app/services/storage.py
import uuid
import boto3
from app.config import get_settings


def _s3_client():
    settings = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
    )


def upload_file(file_bytes: bytes, filename: str, content_type: str) -> str:
    settings = get_settings()
    key = f"{uuid.uuid4()}-{filename}"
    client = _s3_client()
    client.put_object(Bucket=settings.s3_bucket, Key=key, Body=file_bytes, ContentType=content_type)
    return f"{settings.s3_endpoint_url}/{settings.s3_bucket}/{key}"
```

- [ ] **Step 4: Write the uploads router**

```python
# backend/app/api/uploads.py
from fastapi import APIRouter, Depends, UploadFile, File
from app.core.deps import get_current_user, require_roles
from app.models.user import User
from app.services.storage import upload_file

router = APIRouter(prefix="/uploads", tags=["uploads"])


@router.post("/image")
async def upload_image(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    contents = await file.read()
    url = upload_file(contents, file.filename, file.content_type)
    return {"url": url}
```

- [ ] **Step 5: Mount the router**

```python
# backend/app/main.py
from fastapi import FastAPI
from app.api.auth import router as auth_router
from app.api.pages import router as pages_router
from app.api.review import router as review_router
from app.api.admin import router as admin_router
from app.api.uploads import router as uploads_router

app = FastAPI(title="Knowledge Base API")
app.include_router(auth_router)
app.include_router(pages_router)
app.include_router(review_router)
app.include_router(admin_router)
app.include_router(uploads_router)


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `poetry run pytest tests/test_uploads_api.py -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/storage.py backend/app/api/uploads.py backend/app/main.py backend/tests/test_uploads_api.py
git commit -m "feat: add S3-compatible image upload endpoint"
```

---

### Task 14: Ratings + admin analytics reports

**Files:**
- Create: `backend/app/schemas/analytics.py`
- Modify: `backend/app/api/pages.py`
- Create: `backend/app/api/admin_reports.py`
- Modify: `backend/app/main.py`
- Create: `backend/tests/test_ratings_and_reports.py`

**Interfaces:**
- Consumes: `Rating`, `PageViewEvent`, `FailedSearchQuery` (Task 9).
- Produces: `POST /pages/{slug}/rating` (body: `{score: int, session_id: str}`, public, upserts by `page_id`+`session_id`), `GET /admin/reports/pages` (admin — per-page view count + avg rating + rating count), `GET /admin/reports/failed-searches` (admin — grouped by `query_text`, sorted by frequency desc).

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_ratings_and_reports.py
from fastapi.testclient import TestClient
from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.models.page import Page, PageVersion
from app.models.analytics import FailedSearchQuery
from app.core.security import hash_password, create_access_token


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def _admin(session):
    user = User(email="reportadmin@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    role = Role(name="admin")
    session.add(role)
    session.commit()
    session.refresh(role)
    session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()
    return user


def _published_page(session, slug="rated-page"):
    author = User(email=f"{slug}@example.com", hashed_password=hash_password("pw"))
    session.add(author)
    session.commit()
    session.refresh(author)
    page = Page(slug=slug, title="Rated Page", created_by=author.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    session.add(
        PageVersion(page_id=page.id, content_html="<p>x</p>", status="published", author_id=author.id, version_number=1)
    )
    session.commit()
    return page


def test_submit_rating_and_view_in_admin_report(session):
    page = _published_page(session)
    admin = _admin(session)
    client = _client(session)

    rate_response = client.post(f"/pages/{page.slug}/rating", json={"score": 4, "session_id": "sess-1"})
    assert rate_response.status_code == 200

    report_response = client.get(
        "/admin/reports/pages", headers={"Authorization": f"Bearer {create_access_token(admin.id)}"}
    )
    assert report_response.status_code == 200
    report_row = next(row for row in report_response.json()["pages"] if row["slug"] == page.slug)
    assert report_row["rating_count"] == 1
    assert report_row["average_rating"] == 4.0
    app.dependency_overrides.clear()


def test_failed_searches_report_sorted_by_frequency(session):
    session.add(FailedSearchQuery(query_text="rare topic", result_count=0))
    session.add(FailedSearchQuery(query_text="common gap", result_count=0))
    session.add(FailedSearchQuery(query_text="common gap", result_count=0))
    session.commit()
    admin = _admin(session)
    client = _client(session)
    response = client.get(
        "/admin/reports/failed-searches", headers={"Authorization": f"Bearer {create_access_token(admin.id)}"}
    )
    assert response.status_code == 200
    top = response.json()["failed_searches"][0]
    assert top["query_text"] == "common gap"
    assert top["frequency"] == 2
    app.dependency_overrides.clear()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `poetry run pytest tests/test_ratings_and_reports.py -v`
Expected: FAIL (routes don't exist)

- [ ] **Step 3: Write schemas**

```python
# backend/app/schemas/analytics.py
from pydantic import BaseModel


class RatingRequest(BaseModel):
    score: int
    session_id: str
```

- [ ] **Step 4: Add the rating endpoint to the pages router**

```python
# backend/app/api/pages.py (append to existing file)
from app.models.analytics import Rating
from app.schemas.analytics import RatingRequest


@router.post("/{slug}/rating")
def rate_page(slug: str, payload: RatingRequest, session: Session = Depends(get_session)):
    page = session.exec(select(Page).where(Page.slug == slug)).first()
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    existing = session.exec(
        select(Rating).where(Rating.page_id == page.id).where(Rating.session_id == payload.session_id)
    ).first()
    if existing:
        existing.score = payload.score
        session.add(existing)
    else:
        session.add(Rating(page_id=page.id, session_id=payload.session_id, score=payload.score))
    session.commit()
    return {"ok": True}
```

- [ ] **Step 5: Write the admin reports router**

```python
# backend/app/api/admin_reports.py
from fastapi import APIRouter, Depends
from sqlmodel import Session, select, func
from app.db import get_session
from app.core.deps import require_roles
from app.models.page import Page
from app.models.analytics import Rating, FailedSearchQuery

router = APIRouter(prefix="/admin/reports", tags=["admin-reports"])


@router.get("/pages")
def page_metrics_report(
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    pages = session.exec(select(Page)).all()
    rows = []
    for page in pages:
        ratings = session.exec(select(Rating).where(Rating.page_id == page.id)).all()
        average = sum(r.score for r in ratings) / len(ratings) if ratings else None
        rows.append(
            {
                "slug": page.slug,
                "title": page.title,
                "view_count": page.view_count,
                "rating_count": len(ratings),
                "average_rating": average,
            }
        )
    return {"pages": rows}


@router.get("/failed-searches")
def failed_searches_report(
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    rows = session.exec(
        select(
            FailedSearchQuery.query_text,
            func.count(FailedSearchQuery.id).label("frequency"),
            func.max(FailedSearchQuery.searched_at).label("last_searched_at"),
        )
        .group_by(FailedSearchQuery.query_text)
        .order_by(func.count(FailedSearchQuery.id).desc())
    ).all()
    return {
        "failed_searches": [
            {"query_text": row[0], "frequency": row[1], "last_searched_at": row[2]} for row in rows
        ]
    }
```

- [ ] **Step 6: Mount the router**

```python
# backend/app/main.py
from fastapi import FastAPI
from app.api.auth import router as auth_router
from app.api.pages import router as pages_router
from app.api.review import router as review_router
from app.api.admin import router as admin_router
from app.api.uploads import router as uploads_router
from app.api.admin_reports import router as admin_reports_router

app = FastAPI(title="Knowledge Base API")
app.include_router(auth_router)
app.include_router(pages_router)
app.include_router(review_router)
app.include_router(admin_router)
app.include_router(uploads_router)
app.include_router(admin_reports_router)


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `poetry run pytest tests/test_ratings_and_reports.py -v`
Expected: PASS (2 tests)

- [ ] **Step 8: Run the full backend test suite**

Run: `poetry run pytest -v`
Expected: all tests PASS

- [ ] **Step 9: Commit**

```bash
git add backend/app/schemas/analytics.py backend/app/api/pages.py backend/app/api/admin_reports.py backend/app/main.py backend/tests/test_ratings_and_reports.py
git commit -m "feat: add page ratings and admin analytics reports"
```

---

## Part B — Frontend

### Task 15: Vite + Vue3 + TS + Tailwind CSS 4 scaffold, router skeleton, base layout

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/tsconfig.json`
- Create: `frontend/index.html`
- Create: `frontend/src/main.ts`
- Create: `frontend/src/style.css`
- Create: `frontend/src/App.vue`
- Create: `frontend/src/router/index.ts`
- Create: `frontend/src/views/HomeView.vue`
- Create: `frontend/.env.example`
- Create: `frontend/src/router/__tests__/router.test.ts`

**Interfaces:**
- Produces: `router` (Vue Router instance) exported from `src/router/index.ts` with a named route `home` at `/`.

- [ ] **Step 1: Create package.json**

```json
{
  "name": "knowledge-base-frontend",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vue-tsc -b && vite build",
    "test": "vitest run"
  },
  "dependencies": {
    "vue": "^3.5.0",
    "vue-router": "^4.4.0",
    "pinia": "^2.2.0",
    "axios": "^1.7.0",
    "@tiptap/vue-3": "^2.9.0",
    "@tiptap/starter-kit": "^2.9.0",
    "@tiptap/extension-image": "^2.9.0",
    "@tiptap/extension-table": "^2.9.0",
    "@tiptap/extension-table-row": "^2.9.0",
    "@tiptap/extension-table-cell": "^2.9.0",
    "@tiptap/extension-table-header": "^2.9.0",
    "@tiptap/extension-youtube": "^2.9.0"
  },
  "devDependencies": {
    "@tailwindcss/vite": "^4.0.0",
    "tailwindcss": "^4.0.0",
    "@vitejs/plugin-vue": "^5.1.0",
    "typescript": "^5.6.0",
    "vite": "^5.4.0",
    "vue-tsc": "^2.1.0",
    "vitest": "^2.1.0",
    "@vue/test-utils": "^2.4.0",
    "jsdom": "^25.0.0"
  }
}
```

- [ ] **Step 2: Create Vite config with Tailwind 4 plugin**

```ts
// frontend/vite.config.ts
import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  test: {
    environment: "jsdom",
  },
});
```

- [ ] **Step 3: Create tsconfig.json**

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "Bundler",
    "strict": true,
    "jsx": "preserve",
    "resolveJsonModule": true,
    "types": ["vite/client", "vitest/globals"]
  },
  "include": ["src"]
}
```

- [ ] **Step 4: Create index.html and entrypoint**

```html
<!-- frontend/index.html -->
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Knowledge Base</title>
  </head>
  <body>
    <div id="app"></div>
    <script type="module" src="/src/main.ts"></script>
  </body>
</html>
```

```css
/* frontend/src/style.css */
@import "tailwindcss";
```

```ts
// frontend/src/main.ts
import { createApp } from "vue";
import { createPinia } from "pinia";
import App from "./App.vue";
import { router } from "./router";
import "./style.css";

const app = createApp(App);
app.use(createPinia());
app.use(router);
app.mount("#app");
```

```vue
<!-- frontend/src/App.vue -->
<script setup lang="ts">
</script>

<template>
  <div class="min-h-screen bg-white text-gray-900">
    <router-view />
  </div>
</template>
```

- [ ] **Step 5: Write the failing router test**

```ts
// frontend/src/router/__tests__/router.test.ts
import { describe, it, expect } from "vitest";
import { router } from "../index";

describe("router", () => {
  it("resolves the home route at /", () => {
    const resolved = router.resolve("/");
    expect(resolved.name).toBe("home");
  });
});
```

- [ ] **Step 6: Run test to verify it fails**

Run: `cd frontend && npm install && npm test`
Expected: FAIL with `Cannot find module '../index'`

- [ ] **Step 7: Write minimal implementation**

```vue
<!-- frontend/src/views/HomeView.vue -->
<script setup lang="ts">
</script>

<template>
  <main class="p-8">
    <h1 class="text-2xl font-bold">Knowledge Base</h1>
  </main>
</template>
```

```ts
// frontend/src/router/index.ts
import { createRouter, createWebHistory } from "vue-router";
import HomeView from "../views/HomeView.vue";

export const router = createRouter({
  history: createWebHistory(),
  routes: [{ path: "/", name: "home", component: HomeView }],
});
```

- [ ] **Step 8: Create frontend .env.example**

```bash
# frontend/.env.example
VITE_API_BASE_URL=http://localhost:8000
```

- [ ] **Step 9: Run test to verify it passes**

Run: `npm test`
Expected: PASS

- [ ] **Step 10: Verify dev server runs**

Run: `npm run dev` (visit the printed local URL, confirm "Knowledge Base" heading renders), then stop the server.

- [ ] **Step 11: Commit**

```bash
git add frontend/package.json frontend/vite.config.ts frontend/tsconfig.json frontend/index.html frontend/src frontend/.env.example
git commit -m "feat: scaffold Vue3+TS+Tailwind4 frontend with router"
```

---

### Task 16: API client with access-token store and refresh interceptor

**Files:**
- Create: `frontend/src/api/client.ts`
- Create: `frontend/src/api/__tests__/client.test.ts`

**Interfaces:**
- Produces: `apiClient` (configured axios instance, `baseURL` from `import.meta.env.VITE_API_BASE_URL`, `withCredentials: true` for the refresh cookie), `setAccessToken(token: string | null)`, and a response interceptor that on a 401 calls `POST /auth/refresh` once and retries the original request.

- [ ] **Step 1: Write the failing test**

```ts
// frontend/src/api/__tests__/client.test.ts
import { describe, it, expect, vi, beforeEach } from "vitest";
import { apiClient, setAccessToken } from "../client";

describe("apiClient", () => {
  beforeEach(() => {
    setAccessToken(null);
  });

  it("attaches the Authorization header when an access token is set", () => {
    setAccessToken("abc123");
    const config = apiClient.defaults.headers.common as Record<string, string>;
    expect(config["Authorization"]).toBe("Bearer abc123");
  });

  it("removes the Authorization header when token is cleared", () => {
    setAccessToken("abc123");
    setAccessToken(null);
    const config = apiClient.defaults.headers.common as Record<string, string>;
    expect(config["Authorization"]).toBeUndefined();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test`
Expected: FAIL with `Cannot find module '../client'`

- [ ] **Step 3: Write minimal implementation**

```ts
// frontend/src/api/client.ts
import axios from "axios";

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  withCredentials: true,
});

export function setAccessToken(token: string | null): void {
  if (token) {
    apiClient.defaults.headers.common["Authorization"] = `Bearer ${token}`;
  } else {
    delete apiClient.defaults.headers.common["Authorization"];
  }
}

let isRefreshing = false;

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (error.response?.status === 401 && !originalRequest._retry && !isRefreshing) {
      originalRequest._retry = true;
      isRefreshing = true;
      try {
        const refreshResponse = await axios.post(
          `${import.meta.env.VITE_API_BASE_URL}/auth/refresh`,
          {},
          { withCredentials: true },
        );
        setAccessToken(refreshResponse.data.access_token);
        return apiClient(originalRequest);
      } catch (refreshError) {
        setAccessToken(null);
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }
    return Promise.reject(error);
  },
);
```

- [ ] **Step 4: Run test to verify it passes**

Run: `npm test`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/api
git commit -m "feat: add API client with token refresh interceptor"
```

---

### Task 17: Auth store + Login view + route guards

**Files:**
- Create: `frontend/src/stores/auth.ts`
- Create: `frontend/src/stores/__tests__/auth.test.ts`
- Create: `frontend/src/views/LoginView.vue`
- Modify: `frontend/src/router/index.ts`

**Interfaces:**
- Consumes: `apiClient`, `setAccessToken` (Task 16).
- Produces: Pinia store `useAuthStore()` with state `{ user: {id, email} | null, roles: string[], accessToken: string | null }`, actions `login(email, password)`, `logout()`, `fetchCurrentUserRoles()`, getters `isAuthenticated`, `hasRole(role: string)`. Router meta `requiresRole?: string` used by a global `beforeEach` guard.

- [ ] **Step 1: Write the failing test**

```ts
// frontend/src/stores/__tests__/auth.test.ts
import { describe, it, expect, vi, beforeEach } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useAuthStore } from "../auth";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", async () => {
  const actual = await vi.importActual<typeof import("../../api/client")>("../../api/client");
  return {
    ...actual,
    apiClient: { post: vi.fn() },
  };
});

describe("auth store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("stores the access token and user on successful login", async () => {
    (apiClient.post as any).mockResolvedValueOnce({ data: { access_token: "tok123" } });
    const store = useAuthStore();
    await store.login("user@example.com", "pw");
    expect(store.accessToken).toBe("tok123");
    expect(store.isAuthenticated).toBe(true);
  });

  it("hasRole reflects roles fetched after login", () => {
    const store = useAuthStore();
    store.roles = ["editor", "reviewer"];
    expect(store.hasRole("reviewer")).toBe(true);
    expect(store.hasRole("admin")).toBe(false);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test`
Expected: FAIL with `Cannot find module '../auth'`

- [ ] **Step 3: Write minimal implementation**

```ts
// frontend/src/stores/auth.ts
import { defineStore } from "pinia";
import { apiClient, setAccessToken } from "../api/client";

interface AuthState {
  user: { id: number; email: string } | null;
  roles: string[];
  accessToken: string | null;
}

export const useAuthStore = defineStore("auth", {
  state: (): AuthState => ({ user: null, roles: [], accessToken: null }),
  getters: {
    isAuthenticated: (state) => !!state.accessToken,
  },
  actions: {
    async login(email: string, password: string) {
      const response = await apiClient.post("/auth/login", { email, password });
      this.accessToken = response.data.access_token;
      setAccessToken(this.accessToken);
      this.user = { id: 0, email };
    },
    async logout() {
      await apiClient.post("/auth/logout");
      this.accessToken = null;
      this.roles = [];
      this.user = null;
      setAccessToken(null);
    },
    hasRole(role: string): boolean {
      return this.roles.includes(role);
    },
  },
});
```

- [ ] **Step 4: Run test to verify it passes**

Run: `npm test`
Expected: PASS

- [ ] **Step 5: Write the LoginView**

```vue
<!-- frontend/src/views/LoginView.vue -->
<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";

const email = ref("");
const password = ref("");
const error = ref("");
const auth = useAuthStore();
const router = useRouter();

async function handleSubmit() {
  error.value = "";
  try {
    await auth.login(email.value, password.value);
    router.push("/");
  } catch {
    error.value = "Invalid email or password";
  }
}
</script>

<template>
  <main class="max-w-sm mx-auto mt-16 p-6">
    <h1 class="text-xl font-bold mb-4">Log in</h1>
    <form class="flex flex-col gap-3" @submit.prevent="handleSubmit">
      <input v-model="email" type="email" placeholder="Email" class="border rounded px-3 py-2" required />
      <input v-model="password" type="password" placeholder="Password" class="border rounded px-3 py-2" required />
      <p v-if="error" class="text-red-600 text-sm">{{ error }}</p>
      <button type="submit" class="bg-blue-600 text-white rounded px-3 py-2">Log in</button>
    </form>
  </main>
</template>
```

- [ ] **Step 6: Add route guards for role-gated sections**

```ts
// frontend/src/router/index.ts
import { createRouter, createWebHistory } from "vue-router";
import HomeView from "../views/HomeView.vue";
import LoginView from "../views/LoginView.vue";
import { useAuthStore } from "../stores/auth";

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", name: "home", component: HomeView },
    { path: "/login", name: "login", component: LoginView },
    {
      path: "/editor",
      name: "editor",
      component: () => import("../views/EditorView.vue"),
      meta: { requiresRole: "editor" },
    },
    {
      path: "/review",
      name: "review",
      component: () => import("../views/ReviewView.vue"),
      meta: { requiresRole: "reviewer" },
    },
    {
      path: "/admin",
      name: "admin",
      component: () => import("../views/AdminView.vue"),
      meta: { requiresRole: "admin" },
    },
  ],
});

router.beforeEach((to) => {
  const requiredRole = to.meta.requiresRole as string | undefined;
  if (!requiredRole) return true;
  const auth = useAuthStore();
  if (!auth.isAuthenticated) return { name: "login" };
  if (!auth.hasRole(requiredRole)) return { name: "home" };
  return true;
});
```

**Note:** `EditorView.vue`, `ReviewView.vue`, `AdminView.vue` are created in Tasks 20, 21, 22 — until then these are dangling imports; Vite's lazy `import()` means this doesn't break Task 17's own tests (which only resolve `/`, `/login`).

- [ ] **Step 7: Run the full frontend test suite**

Run: `npm test`
Expected: PASS

- [ ] **Step 8: Commit**

```bash
git add frontend/src/stores frontend/src/views/LoginView.vue frontend/src/router/index.ts
git commit -m "feat: add auth store, login view, and role-gated route guards"
```

---

### Task 18: Pages store + public HomeView (tree nav) + PageView (SEO meta + rating widget)

**Files:**
- Create: `frontend/src/stores/pages.ts`
- Create: `frontend/src/stores/__tests__/pages.test.ts`
- Modify: `frontend/src/views/HomeView.vue`
- Create: `frontend/src/views/PageView.vue`
- Modify: `frontend/src/router/index.ts`

**Interfaces:**
- Consumes: `apiClient` (Task 16).
- Produces: `usePagesStore()` with `fetchTree()`, `fetchBySlug(slug: string)`, `submitRating(slug: string, score: number)`, state `{ tree: PageSummary[], current: {page, version} | null }`.

- [ ] **Step 1: Write the failing test**

```ts
// frontend/src/stores/__tests__/pages.test.ts
import { describe, it, expect, vi, beforeEach } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { usePagesStore } from "../pages";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", async () => {
  const actual = await vi.importActual<typeof import("../../api/client")>("../../api/client");
  return { ...actual, apiClient: { get: vi.fn(), post: vi.fn() } };
});

describe("pages store", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("fetchTree populates the tree from the API", async () => {
    (apiClient.get as any).mockResolvedValueOnce({ data: { pages: [{ id: 1, slug: "intro", title: "Intro" }] } });
    const store = usePagesStore();
    await store.fetchTree();
    expect(store.tree).toHaveLength(1);
    expect(store.tree[0].slug).toBe("intro");
  });

  it("fetchBySlug populates current page and version", async () => {
    (apiClient.get as any).mockResolvedValueOnce({
      data: { page: { id: 1, slug: "intro", title: "Intro", meta_title: null, meta_description: null }, version: { content_html: "<p>hi</p>" } },
    });
    const store = usePagesStore();
    await store.fetchBySlug("intro");
    expect(store.current?.page.slug).toBe("intro");
    expect(store.current?.version.content_html).toBe("<p>hi</p>");
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test`
Expected: FAIL with `Cannot find module '../pages'`

- [ ] **Step 3: Write minimal implementation**

```ts
// frontend/src/stores/pages.ts
import { defineStore } from "pinia";
import { apiClient } from "../api/client";

export interface PageSummary {
  id: number;
  slug: string;
  title: string;
  parent_id?: number | null;
  tags?: string[];
}

export interface PageDetail {
  id: number;
  slug: string;
  title: string;
  meta_title: string | null;
  meta_description: string | null;
  view_count?: number;
}

export interface PageVersionDetail {
  content_html: string;
}

interface PagesState {
  tree: PageSummary[];
  current: { page: PageDetail; version: PageVersionDetail } | null;
}

export const usePagesStore = defineStore("pages", {
  state: (): PagesState => ({ tree: [], current: null }),
  actions: {
    async fetchTree() {
      const response = await apiClient.get("/pages");
      this.tree = response.data.pages;
    },
    async fetchBySlug(slug: string) {
      const response = await apiClient.get(`/pages/${slug}`);
      this.current = { page: response.data.page, version: response.data.version };
    },
    async submitRating(slug: string, score: number) {
      const sessionId = localStorage.getItem("kb_session_id") ?? crypto.randomUUID();
      localStorage.setItem("kb_session_id", sessionId);
      await apiClient.post(`/pages/${slug}/rating`, { score, session_id: sessionId });
    },
  },
});
```

- [ ] **Step 4: Run test to verify it passes**

Run: `npm test`
Expected: PASS

- [ ] **Step 5: Update HomeView to show the page tree**

```vue
<!-- frontend/src/views/HomeView.vue -->
<script setup lang="ts">
import { onMounted } from "vue";
import { usePagesStore } from "../stores/pages";

const pagesStore = usePagesStore();
onMounted(() => pagesStore.fetchTree());
</script>

<template>
  <main class="p-8">
    <h1 class="text-2xl font-bold mb-4">Knowledge Base</h1>
    <ul class="flex flex-col gap-2">
      <li v-for="page in pagesStore.tree" :key="page.id">
        <router-link :to="`/pages/${page.slug}`" class="text-blue-600 hover:underline">
          {{ page.title }}
        </router-link>
      </li>
    </ul>
  </main>
</template>
```

- [ ] **Step 6: Create PageView with SEO meta tags and rating widget**

```vue
<!-- frontend/src/views/PageView.vue -->
<script setup lang="ts">
import { onMounted, watch, computed } from "vue";
import { useRoute } from "vue-router";
import { usePagesStore } from "../stores/pages";

const route = useRoute();
const pagesStore = usePagesStore();

function loadPage() {
  pagesStore.fetchBySlug(route.params.slug as string);
}

onMounted(loadPage);
watch(() => route.params.slug, loadPage);

const pageTitle = computed(
  () => pagesStore.current?.page.meta_title || pagesStore.current?.page.title || "Knowledge Base",
);
const pageDescription = computed(() => pagesStore.current?.page.meta_description || "");

watch(pageTitle, (title) => {
  document.title = title;
});

function rate(score: number) {
  pagesStore.submitRating(route.params.slug as string, score);
}
</script>

<template>
  <main class="p-8 max-w-2xl mx-auto">
    <template v-if="pagesStore.current">
      <h1 class="text-2xl font-bold mb-4">{{ pagesStore.current.page.title }}</h1>
      <div class="prose" v-html="pagesStore.current.version.content_html"></div>
      <div class="mt-8 flex gap-2 items-center">
        <span class="text-sm text-gray-600">Rate this page:</span>
        <button v-for="n in 5" :key="n" class="text-xl" @click="rate(n)">★</button>
      </div>
    </template>
  </main>
</template>
```

- [ ] **Step 7: Register the route**

```ts
// frontend/src/router/index.ts (add inside routes array, after "/login")
{ path: "/pages/:slug", name: "page-detail", component: () => import("../views/PageView.vue") },
```

- [ ] **Step 8: Verify manually in the browser**

Run: `npm run dev`, open the app, confirm the home page lists pages (requires backend running with seeded data) and clicking one loads `PageView` with rating stars. Stop the server after checking.

- [ ] **Step 9: Commit**

```bash
git add frontend/src/stores/pages.ts frontend/src/stores/__tests__/pages.test.ts frontend/src/views/HomeView.vue frontend/src/views/PageView.vue frontend/src/router/index.ts
git commit -m "feat: add pages store, public page tree, and page detail view with ratings"
```

---

### Task 19: Search view

**Files:**
- Create: `frontend/src/stores/search.ts`
- Create: `frontend/src/stores/__tests__/search.test.ts`
- Create: `frontend/src/views/SearchView.vue`
- Modify: `frontend/src/router/index.ts`

**Interfaces:**
- Consumes: `apiClient` (Task 16).
- Produces: `useSearchStore()` with `search(query: string)`, state `{ results: PageSummary[], query: string }`.

- [ ] **Step 1: Write the failing test**

```ts
// frontend/src/stores/__tests__/search.test.ts
import { describe, it, expect, vi, beforeEach } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useSearchStore } from "../search";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", async () => {
  const actual = await vi.importActual<typeof import("../../api/client")>("../../api/client");
  return { ...actual, apiClient: { get: vi.fn() } };
});

describe("search store", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("populates results from the search API", async () => {
    (apiClient.get as any).mockResolvedValueOnce({ data: { results: [{ id: 1, slug: "intro", title: "Intro" }] } });
    const store = useSearchStore();
    await store.search("intro");
    expect(store.results).toHaveLength(1);
    expect(store.query).toBe("intro");
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test`
Expected: FAIL with `Cannot find module '../search'`

- [ ] **Step 3: Write minimal implementation**

```ts
// frontend/src/stores/search.ts
import { defineStore } from "pinia";
import { apiClient } from "../api/client";
import type { PageSummary } from "./pages";

interface SearchState {
  results: PageSummary[];
  query: string;
}

export const useSearchStore = defineStore("search", {
  state: (): SearchState => ({ results: [], query: "" }),
  actions: {
    async search(query: string) {
      this.query = query;
      const response = await apiClient.get("/pages/search", { params: { q: query } });
      this.results = response.data.results;
    },
  },
});
```

- [ ] **Step 4: Run test to verify it passes**

Run: `npm test`
Expected: PASS

- [ ] **Step 5: Create SearchView**

```vue
<!-- frontend/src/views/SearchView.vue -->
<script setup lang="ts">
import { ref } from "vue";
import { useSearchStore } from "../stores/search";

const query = ref("");
const searchStore = useSearchStore();

function handleSearch() {
  searchStore.search(query.value);
}
</script>

<template>
  <main class="p-8 max-w-2xl mx-auto">
    <h1 class="text-2xl font-bold mb-4">Search</h1>
    <form class="flex gap-2 mb-6" @submit.prevent="handleSearch">
      <input v-model="query" type="search" placeholder="Search pages..." class="border rounded px-3 py-2 flex-1" />
      <button type="submit" class="bg-blue-600 text-white rounded px-4 py-2">Search</button>
    </form>
    <ul class="flex flex-col gap-2">
      <li v-for="result in searchStore.results" :key="result.id">
        <router-link :to="`/pages/${result.slug}`" class="text-blue-600 hover:underline">
          {{ result.title }}
        </router-link>
      </li>
    </ul>
    <p v-if="searchStore.query && searchStore.results.length === 0" class="text-gray-600">
      No results found for "{{ searchStore.query }}".
    </p>
  </main>
</template>
```

- [ ] **Step 6: Register the route**

```ts
// frontend/src/router/index.ts (add inside routes array)
{ path: "/search", name: "search", component: () => import("../views/SearchView.vue") },
```

- [ ] **Step 7: Commit**

```bash
git add frontend/src/stores/search.ts frontend/src/stores/__tests__/search.test.ts frontend/src/views/SearchView.vue frontend/src/router/index.ts
git commit -m "feat: add search view backed by full-text search API"
```

---

### Task 20: Editor view — TipTap WYSIWYG (images, tables, video) + SEO fields

**Files:**
- Create: `frontend/src/components/RichTextEditor.vue`
- Create: `frontend/src/components/__tests__/RichTextEditor.test.ts`
- Create: `frontend/src/stores/editor.ts`
- Create: `frontend/src/views/EditorView.vue`

**Interfaces:**
- Consumes: `apiClient` (Task 16), `useAuthStore` (Task 17).
- Produces: `RichTextEditor.vue` (props: `modelValue: string`, emits `update:modelValue`), wrapping TipTap with StarterKit + Image + Table + Youtube extensions and a toolbar. `useEditorStore()` with `createPage(...)`, `updateDraft(...)`, `submitForReview(...)`.

- [ ] **Step 1: Write the failing component test**

```ts
// frontend/src/components/__tests__/RichTextEditor.test.ts
import { describe, it, expect } from "vitest";
import { mount } from "@vue/test-utils";
import RichTextEditor from "../RichTextEditor.vue";

describe("RichTextEditor", () => {
  it("renders a toolbar with a bold button", async () => {
    const wrapper = mount(RichTextEditor, { props: { modelValue: "<p>hi</p>" } });
    await wrapper.vm.$nextTick();
    expect(wrapper.find('[data-testid="toolbar-bold"]').exists()).toBe(true);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test`
Expected: FAIL with `Cannot find module '../RichTextEditor.vue'`

- [ ] **Step 3: Write the RichTextEditor component**

```vue
<!-- frontend/src/components/RichTextEditor.vue -->
<script setup lang="ts">
import { onBeforeUnmount, watch } from "vue";
import { useEditor, EditorContent } from "@tiptap/vue-3";
import StarterKit from "@tiptap/starter-kit";
import Image from "@tiptap/extension-image";
import Table from "@tiptap/extension-table";
import TableRow from "@tiptap/extension-table-row";
import TableCell from "@tiptap/extension-table-cell";
import TableHeader from "@tiptap/extension-table-header";
import Youtube from "@tiptap/extension-youtube";
import { apiClient } from "../api/client";

const props = defineProps<{ modelValue: string }>();
const emit = defineEmits<{ (e: "update:modelValue", value: string): void }>();

const editor = useEditor({
  content: props.modelValue,
  extensions: [
    StarterKit,
    Image,
    Table.configure({ resizable: true }),
    TableRow,
    TableCell,
    TableHeader,
    Youtube,
  ],
  onUpdate: ({ editor }) => {
    emit("update:modelValue", editor.getHTML());
  },
});

watch(
  () => props.modelValue,
  (value) => {
    if (editor.value && value !== editor.value.getHTML()) {
      editor.value.commands.setContent(value, false);
    }
  },
);

onBeforeUnmount(() => {
  editor.value?.destroy();
});

async function insertImage() {
  const input = document.createElement("input");
  input.type = "file";
  input.accept = "image/*";
  input.onchange = async () => {
    const file = input.files?.[0];
    if (!file) return;
    const formData = new FormData();
    formData.append("file", file);
    const response = await apiClient.post("/uploads/image", formData);
    editor.value?.chain().focus().setImage({ src: response.data.url }).run();
  };
  input.click();
}

function insertVideo() {
  const url = window.prompt("YouTube/Vimeo URL:");
  if (url) {
    editor.value?.chain().focus().setYoutubeVideo({ src: url }).run();
  }
}

function insertTable() {
  editor.value?.chain().focus().insertTable({ rows: 2, cols: 2, withHeaderRow: true }).run();
}
</script>

<template>
  <div class="border rounded">
    <div class="flex gap-2 border-b p-2">
      <button data-testid="toolbar-bold" type="button" class="font-bold px-2" @click="editor?.chain().focus().toggleBold().run()">B</button>
      <button type="button" class="italic px-2" @click="editor?.chain().focus().toggleItalic().run()">I</button>
      <button type="button" class="px-2" @click="insertImage">Image</button>
      <button type="button" class="px-2" @click="insertVideo">Video</button>
      <button type="button" class="px-2" @click="insertTable">Table</button>
    </div>
    <editor-content :editor="editor" class="prose p-4 min-h-[200px]" />
  </div>
</template>
```

- [ ] **Step 4: Run test to verify it passes**

Run: `npm test`
Expected: PASS

- [ ] **Step 5: Write the editor store**

```ts
// frontend/src/stores/editor.ts
import { defineStore } from "pinia";
import { apiClient } from "../api/client";

interface CreatePagePayload {
  slug: string;
  title: string;
  content_html: string;
  meta_title?: string;
  meta_description?: string;
}

export const useEditorStore = defineStore("editor", {
  state: () => ({ currentPageId: null as number | null }),
  actions: {
    async createPage(payload: CreatePagePayload) {
      const response = await apiClient.post("/pages", payload);
      this.currentPageId = response.data.page.id;
      return response.data;
    },
    async updateDraft(pageId: number, contentHtml: string) {
      const response = await apiClient.put(`/pages/${pageId}/draft`, { content_html: contentHtml });
      return response.data;
    },
    async submitForReview(pageId: number) {
      const response = await apiClient.post(`/pages/${pageId}/submit`);
      return response.data;
    },
  },
});
```

- [ ] **Step 6: Write the EditorView**

```vue
<!-- frontend/src/views/EditorView.vue -->
<script setup lang="ts">
import { ref } from "vue";
import RichTextEditor from "../components/RichTextEditor.vue";
import { useEditorStore } from "../stores/editor";

const slug = ref("");
const title = ref("");
const metaTitle = ref("");
const metaDescription = ref("");
const content = ref("<p>Start writing...</p>");
const status = ref("");
const editorStore = useEditorStore();

async function handleCreate() {
  await editorStore.createPage({
    slug: slug.value,
    title: title.value,
    content_html: content.value,
    meta_title: metaTitle.value || undefined,
    meta_description: metaDescription.value || undefined,
  });
  status.value = "Draft created.";
}

async function handleSubmit() {
  if (!editorStore.currentPageId) return;
  await editorStore.submitForReview(editorStore.currentPageId);
  status.value = "Submitted for review.";
}
</script>

<template>
  <main class="p-8 max-w-3xl mx-auto flex flex-col gap-4">
    <h1 class="text-2xl font-bold">Create Page</h1>
    <input v-model="title" placeholder="Title" class="border rounded px-3 py-2" />
    <input v-model="slug" placeholder="URL slug" class="border rounded px-3 py-2" />
    <input v-model="metaTitle" placeholder="SEO title (optional)" class="border rounded px-3 py-2" />
    <textarea v-model="metaDescription" placeholder="SEO description (optional)" class="border rounded px-3 py-2"></textarea>
    <RichTextEditor v-model="content" />
    <div class="flex gap-2">
      <button type="button" class="bg-gray-200 rounded px-4 py-2" @click="handleCreate">Save Draft</button>
      <button type="button" class="bg-blue-600 text-white rounded px-4 py-2" @click="handleSubmit">Submit for Review</button>
    </div>
    <p v-if="status" class="text-green-700">{{ status }}</p>
  </main>
</template>
```

- [ ] **Step 7: Verify manually in the browser**

Run: `npm run dev` (with backend running), log in as an editor, create a page with an embedded table/video/image, confirm it saves as a draft. Stop the server after checking.

- [ ] **Step 8: Commit**

```bash
git add frontend/src/components frontend/src/stores/editor.ts frontend/src/views/EditorView.vue
git commit -m "feat: add WYSIWYG editor view with image/table/video support and SEO fields"
```

---

### Task 21: Review store + ReviewView (queue, reject / edit-reject / edit-publish)

**Files:**
- Create: `frontend/src/stores/review.ts`
- Create: `frontend/src/stores/__tests__/review.test.ts`
- Create: `frontend/src/views/ReviewView.vue`

**Interfaces:**
- Consumes: `apiClient` (Task 16), `RichTextEditor` (Task 20).
- Produces: `useReviewStore()` with `fetchQueue()`, `reject(versionId, comment)`, `editReject(versionId, contentHtml, comment)`, `editPublish(versionId, contentHtml?)`, state `{ queue: PendingVersion[] }`.

- [ ] **Step 1: Write the failing test**

```ts
// frontend/src/stores/__tests__/review.test.ts
import { describe, it, expect, vi, beforeEach } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useReviewStore } from "../review";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", async () => {
  const actual = await vi.importActual<typeof import("../../api/client")>("../../api/client");
  return { ...actual, apiClient: { get: vi.fn(), post: vi.fn() } };
});

describe("review store", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("fetchQueue populates pending versions", async () => {
    (apiClient.get as any).mockResolvedValueOnce({ data: { queue: [{ id: 1, content_html: "<p>x</p>" }] } });
    const store = useReviewStore();
    await store.fetchQueue();
    expect(store.queue).toHaveLength(1);
  });

  it("reject calls the reject endpoint with a comment", async () => {
    (apiClient.post as any).mockResolvedValueOnce({ data: { version: { id: 1, status: "rejected" } } });
    const store = useReviewStore();
    await store.reject(1, "needs work");
    expect(apiClient.post).toHaveBeenCalledWith("/review/1/reject", { comment: "needs work" });
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test`
Expected: FAIL with `Cannot find module '../review'`

- [ ] **Step 3: Write minimal implementation**

```ts
// frontend/src/stores/review.ts
import { defineStore } from "pinia";
import { apiClient } from "../api/client";

export interface PendingVersion {
  id: number;
  content_html: string;
  page_id: number;
}

export const useReviewStore = defineStore("review", {
  state: () => ({ queue: [] as PendingVersion[] }),
  actions: {
    async fetchQueue() {
      const response = await apiClient.get("/review/queue");
      this.queue = response.data.queue;
    },
    async reject(versionId: number, comment: string) {
      const response = await apiClient.post(`/review/${versionId}/reject`, { comment });
      return response.data;
    },
    async editReject(versionId: number, contentHtml: string, comment: string) {
      const response = await apiClient.post(`/review/${versionId}/edit-reject`, {
        content_html: contentHtml,
        comment,
      });
      return response.data;
    },
    async editPublish(versionId: number, contentHtml?: string) {
      const response = await apiClient.post(`/review/${versionId}/edit-publish`, {
        content_html: contentHtml,
      });
      return response.data;
    },
  },
});
```

- [ ] **Step 4: Run test to verify it passes**

Run: `npm test`
Expected: PASS

- [ ] **Step 5: Write the ReviewView**

```vue
<!-- frontend/src/views/ReviewView.vue -->
<script setup lang="ts">
import { onMounted, ref } from "vue";
import RichTextEditor from "../components/RichTextEditor.vue";
import { useReviewStore } from "../stores/review";

const reviewStore = useReviewStore();
const editedContent = ref<Record<number, string>>({});
const comments = ref<Record<number, string>>({});

onMounted(() => reviewStore.fetchQueue());

function contentFor(versionId: number, original: string): string {
  return editedContent.value[versionId] ?? original;
}

async function handleReject(versionId: number) {
  await reviewStore.reject(versionId, comments.value[versionId] ?? "");
  await reviewStore.fetchQueue();
}

async function handleEditReject(versionId: number) {
  await reviewStore.editReject(versionId, editedContent.value[versionId], comments.value[versionId] ?? "");
  await reviewStore.fetchQueue();
}

async function handleEditPublish(versionId: number) {
  await reviewStore.editPublish(versionId, editedContent.value[versionId]);
  await reviewStore.fetchQueue();
}
</script>

<template>
  <main class="p-8 max-w-3xl mx-auto flex flex-col gap-8">
    <h1 class="text-2xl font-bold">Review Queue</h1>
    <div v-for="version in reviewStore.queue" :key="version.id" class="border rounded p-4 flex flex-col gap-3">
      <RichTextEditor
        :model-value="contentFor(version.id, version.content_html)"
        @update:model-value="(val) => (editedContent[version.id] = val)"
      />
      <textarea
        v-model="comments[version.id]"
        placeholder="Reviewer comment (required for reject)"
        class="border rounded px-3 py-2"
      ></textarea>
      <div class="flex gap-2">
        <button type="button" class="bg-red-600 text-white rounded px-4 py-2" @click="handleReject(version.id)">
          Reject
        </button>
        <button type="button" class="bg-orange-600 text-white rounded px-4 py-2" @click="handleEditReject(version.id)">
          Edit + Reject
        </button>
        <button type="button" class="bg-green-600 text-white rounded px-4 py-2" @click="handleEditPublish(version.id)">
          Edit + Publish
        </button>
      </div>
    </div>
    <p v-if="reviewStore.queue.length === 0" class="text-gray-600">No pending submissions.</p>
  </main>
</template>
```

- [ ] **Step 6: Commit**

```bash
git add frontend/src/stores/review.ts frontend/src/stores/__tests__/review.test.ts frontend/src/views/ReviewView.vue
git commit -m "feat: add review queue view with reject/edit-reject/edit-publish actions"
```

---

### Task 22: Admin view — user management + analytics reports

**Files:**
- Create: `frontend/src/stores/admin.ts`
- Create: `frontend/src/stores/__tests__/admin.test.ts`
- Create: `frontend/src/views/AdminView.vue`

**Interfaces:**
- Consumes: `apiClient` (Task 16).
- Produces: `useAdminStore()` with `fetchUsers()`, `createUser(email, password, roles)`, `updateRoles(userId, roles)`, `deactivateUser(userId)`, `fetchPageMetrics()`, `fetchFailedSearches()`.

- [ ] **Step 1: Write the failing test**

```ts
// frontend/src/stores/__tests__/admin.test.ts
import { describe, it, expect, vi, beforeEach } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useAdminStore } from "../admin";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", async () => {
  const actual = await vi.importActual<typeof import("../../api/client")>("../../api/client");
  return { ...actual, apiClient: { get: vi.fn(), post: vi.fn(), patch: vi.fn() } };
});

describe("admin store", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("fetchUsers populates the users list", async () => {
    (apiClient.get as any).mockResolvedValueOnce({ data: { users: [{ id: 1, email: "a@example.com", roles: [] }] } });
    const store = useAdminStore();
    await store.fetchUsers();
    expect(store.users).toHaveLength(1);
  });

  it("fetchFailedSearches populates the failed search report", async () => {
    (apiClient.get as any).mockResolvedValueOnce({
      data: { failed_searches: [{ query_text: "gap", frequency: 3, last_searched_at: "2026-01-01" }] },
    });
    const store = useAdminStore();
    await store.fetchFailedSearches();
    expect(store.failedSearches[0].query_text).toBe("gap");
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test`
Expected: FAIL with `Cannot find module '../admin'`

- [ ] **Step 3: Write minimal implementation**

```ts
// frontend/src/stores/admin.ts
import { defineStore } from "pinia";
import { apiClient } from "../api/client";

interface AdminUser {
  id: number;
  email: string;
  is_active: boolean;
  roles: string[];
}

interface PageMetric {
  slug: string;
  title: string;
  view_count: number;
  rating_count: number;
  average_rating: number | null;
}

interface FailedSearch {
  query_text: string;
  frequency: number;
  last_searched_at: string;
}

export const useAdminStore = defineStore("admin", {
  state: () => ({
    users: [] as AdminUser[],
    pageMetrics: [] as PageMetric[],
    failedSearches: [] as FailedSearch[],
  }),
  actions: {
    async fetchUsers() {
      const response = await apiClient.get("/admin/users");
      this.users = response.data.users;
    },
    async createUser(email: string, password: string, roles: string[]) {
      await apiClient.post("/admin/users", { email, password, roles });
      await this.fetchUsers();
    },
    async updateRoles(userId: number, roles: string[]) {
      await apiClient.patch(`/admin/users/${userId}/roles`, { roles });
      await this.fetchUsers();
    },
    async deactivateUser(userId: number) {
      await apiClient.patch(`/admin/users/${userId}/deactivate`);
      await this.fetchUsers();
    },
    async fetchPageMetrics() {
      const response = await apiClient.get("/admin/reports/pages");
      this.pageMetrics = response.data.pages;
    },
    async fetchFailedSearches() {
      const response = await apiClient.get("/admin/reports/failed-searches");
      this.failedSearches = response.data.failed_searches;
    },
  },
});
```

- [ ] **Step 4: Run test to verify it passes**

Run: `npm test`
Expected: PASS

- [ ] **Step 5: Write the AdminView**

```vue
<!-- frontend/src/views/AdminView.vue -->
<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useAdminStore } from "../stores/admin";

const adminStore = useAdminStore();
const newEmail = ref("");
const newPassword = ref("");
const newRoles = ref<string[]>([]);
const availableRoles = ["editor", "reviewer", "admin"];

onMounted(() => {
  adminStore.fetchUsers();
  adminStore.fetchPageMetrics();
  adminStore.fetchFailedSearches();
});

async function handleCreateUser() {
  await adminStore.createUser(newEmail.value, newPassword.value, newRoles.value);
  newEmail.value = "";
  newPassword.value = "";
  newRoles.value = [];
}
</script>

<template>
  <main class="p-8 max-w-4xl mx-auto flex flex-col gap-10">
    <section>
      <h1 class="text-2xl font-bold mb-4">Users</h1>
      <form class="flex gap-2 items-end mb-6" @submit.prevent="handleCreateUser">
        <input v-model="newEmail" placeholder="Email" class="border rounded px-3 py-2" required />
        <input v-model="newPassword" type="password" placeholder="Password" class="border rounded px-3 py-2" required />
        <label v-for="role in availableRoles" :key="role" class="flex items-center gap-1 text-sm">
          <input type="checkbox" :value="role" v-model="newRoles" /> {{ role }}
        </label>
        <button type="submit" class="bg-blue-600 text-white rounded px-4 py-2">Create User</button>
      </form>
      <table class="w-full text-left border-collapse">
        <thead>
          <tr class="border-b">
            <th class="py-2">Email</th>
            <th>Roles</th>
            <th>Active</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="user in adminStore.users" :key="user.id" class="border-b">
            <td class="py-2">{{ user.email }}</td>
            <td>{{ user.roles.join(", ") }}</td>
            <td>{{ user.is_active ? "Yes" : "No" }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section>
      <h2 class="text-xl font-bold mb-4">Page Metrics</h2>
      <table class="w-full text-left border-collapse">
        <thead>
          <tr class="border-b">
            <th class="py-2">Page</th>
            <th>Views</th>
            <th>Avg Rating</th>
            <th>Rating Count</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="metric in adminStore.pageMetrics" :key="metric.slug" class="border-b">
            <td class="py-2">{{ metric.title }}</td>
            <td>{{ metric.view_count }}</td>
            <td>{{ metric.average_rating?.toFixed(1) ?? "-" }}</td>
            <td>{{ metric.rating_count }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section>
      <h2 class="text-xl font-bold mb-4">Failed Searches</h2>
      <table class="w-full text-left border-collapse">
        <thead>
          <tr class="border-b">
            <th class="py-2">Query</th>
            <th>Frequency</th>
            <th>Last Searched</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in adminStore.failedSearches" :key="row.query_text" class="border-b">
            <td class="py-2">{{ row.query_text }}</td>
            <td>{{ row.frequency }}</td>
            <td>{{ row.last_searched_at }}</td>
          </tr>
        </tbody>
      </table>
    </section>
  </main>
</template>
```

- [ ] **Step 6: Verify manually in the browser**

Run: `npm run dev` (with backend running), log in as an admin, confirm the Users table, Page Metrics table, and Failed Searches table all render and the create-user form works end-to-end. Stop the server after checking.

- [ ] **Step 7: Run the full frontend test suite**

Run: `npm test`
Expected: all tests PASS

- [ ] **Step 8: Commit**

```bash
git add frontend/src/stores/admin.ts frontend/src/stores/__tests__/admin.test.ts frontend/src/views/AdminView.vue
git commit -m "feat: add admin view with user management and analytics reports"
```

---

### Task 23: Version history + rollback UI

**Files:**
- Modify: `frontend/src/stores/pages.ts`
- Create: `frontend/src/components/VersionHistory.vue`
- Create: `frontend/src/components/__tests__/VersionHistory.test.ts`
- Modify: `frontend/src/views/PageView.vue`

**Interfaces:**
- Consumes: `apiClient` (Task 16).
- Produces: `usePagesStore().fetchVersionHistory(pageId)` (calls a new backend list endpoint — see Step 0 below), `usePagesStore().rollback(pageId, versionId)`. `VersionHistory.vue` (props: `versions: PageVersionSummary[]`, emits `rollback(versionId: number)`).

> **Note:** this task requires one small backend addition not covered earlier — a `GET /pages/{page_id}/versions` endpoint listing all versions for a page (any status), admin/owner only. Step 0 adds it.

- [ ] **Step 0: Add the backend versions-list endpoint (with test)**

```python
# backend/tests/test_version_history_api.py
from fastapi.testclient import TestClient
from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.models.page import Page, PageVersion
from app.core.security import hash_password, create_access_token


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def test_owner_can_list_all_versions_of_their_page(session):
    author = User(email="historyowner@example.com", hashed_password=hash_password("pw"))
    session.add(author)
    session.commit()
    session.refresh(author)
    role = Role(name="editor")
    session.add(role)
    session.commit()
    session.refresh(role)
    session.add(UserRole(user_id=author.id, role_id=role.id))
    session.commit()

    page = Page(slug="history-page", title="History", created_by=author.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    session.add(PageVersion(page_id=page.id, content_html="<p>v1</p>", status="superseded", author_id=author.id, version_number=1))
    session.add(PageVersion(page_id=page.id, content_html="<p>v2</p>", status="published", author_id=author.id, version_number=2))
    session.commit()

    client = _client(session)
    response = client.get(
        f"/pages/{page.id}/versions", headers={"Authorization": f"Bearer {create_access_token(author.id)}"}
    )
    assert response.status_code == 200
    assert len(response.json()["versions"]) == 2
    app.dependency_overrides.clear()
```

Run: `poetry run pytest tests/test_version_history_api.py -v` → confirm it FAILs first (404), then add:

```python
# backend/app/api/pages.py (append to existing file)
@router.get("/{page_id}/versions")
def list_versions(
    page_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    page = session.get(Page, page_id)
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    from app.core.deps import get_user_roles

    if page.created_by != user.id and "admin" not in get_user_roles(session, user.id):
        raise HTTPException(status_code=403, detail="Only the page owner or an admin can view version history")
    versions = session.exec(
        select(PageVersion).where(PageVersion.page_id == page_id).order_by(PageVersion.version_number.desc())
    ).all()
    return {"versions": versions}
```

Run: `poetry run pytest tests/test_version_history_api.py -v` → PASS. Then:

```bash
git add backend/app/api/pages.py backend/tests/test_version_history_api.py
git commit -m "feat: add version history listing endpoint"
```

- [ ] **Step 1: Write the failing frontend component test**

```ts
// frontend/src/components/__tests__/VersionHistory.test.ts
import { describe, it, expect } from "vitest";
import { mount } from "@vue/test-utils";
import VersionHistory from "../VersionHistory.vue";

describe("VersionHistory", () => {
  it("emits rollback with the version id when a rollback button is clicked", async () => {
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "superseded", created_at: "2026-01-01" },
          { id: 11, version_number: 2, status: "published", created_at: "2026-02-01" },
        ],
      },
    });
    await wrapper.find('[data-testid="rollback-10"]').trigger("click");
    expect(wrapper.emitted("rollback")?.[0]).toEqual([10]);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test`
Expected: FAIL with `Cannot find module '../VersionHistory.vue'`

- [ ] **Step 3: Write the component**

```vue
<!-- frontend/src/components/VersionHistory.vue -->
<script setup lang="ts">
interface VersionSummary {
  id: number;
  version_number: number;
  status: string;
  created_at: string;
}

defineProps<{ versions: VersionSummary[] }>();
const emit = defineEmits<{ (e: "rollback", versionId: number): void }>();
</script>

<template>
  <ul class="flex flex-col gap-2">
    <li v-for="version in versions" :key="version.id" class="flex justify-between border-b py-2">
      <span>v{{ version.version_number }} — {{ version.status }} ({{ version.created_at }})</span>
      <button
        v-if="version.status === 'superseded'"
        :data-testid="`rollback-${version.id}`"
        type="button"
        class="text-blue-600 hover:underline"
        @click="emit('rollback', version.id)"
      >
        Roll back to this version
      </button>
    </li>
  </ul>
</template>
```

- [ ] **Step 4: Run test to verify it passes**

Run: `npm test`
Expected: PASS

- [ ] **Step 5: Add fetchVersionHistory and rollback actions to the pages store**

```ts
// frontend/src/stores/pages.ts (append inside the actions block)
async fetchVersionHistory(pageId: number) {
  const response = await apiClient.get(`/pages/${pageId}/versions`);
  return response.data.versions;
},
async rollback(pageId: number, versionId: number) {
  const response = await apiClient.post(`/pages/${pageId}/rollback/${versionId}`);
  return response.data;
},
```

- [ ] **Step 6: Wire VersionHistory into PageView for page owners**

```vue
<!-- frontend/src/views/PageView.vue (add to <script setup>) -->
<script setup lang="ts">
import { ref } from "vue";
import VersionHistory from "../components/VersionHistory.vue";

const versions = ref<any[]>([]);

async function loadVersionHistory() {
  if (pagesStore.current?.page.id) {
    versions.value = await pagesStore.fetchVersionHistory(pagesStore.current.page.id);
  }
}

async function handleRollback(versionId: number) {
  if (pagesStore.current?.page.id) {
    await pagesStore.rollback(pagesStore.current.page.id, versionId);
    await loadVersionHistory();
    loadPage();
  }
}
</script>
```

```vue
<!-- frontend/src/views/PageView.vue (add to <template>, after the rating widget) -->
<div class="mt-8">
  <button type="button" class="text-sm text-gray-600 underline" @click="loadVersionHistory">
    Show version history
  </button>
  <VersionHistory v-if="versions.length" :versions="versions" @rollback="handleRollback" />
</div>
```

- [ ] **Step 7: Run the full frontend test suite**

Run: `npm test`
Expected: all tests PASS

- [ ] **Step 8: Commit**

```bash
git add frontend/src/stores/pages.ts frontend/src/components/VersionHistory.vue frontend/src/components/__tests__/VersionHistory.test.ts frontend/src/views/PageView.vue
git commit -m "feat: add version history and rollback UI"
```

---

## Final Verification

- [ ] **Run the full backend suite**: `cd backend && poetry run pytest -v` — all tests pass.
- [ ] **Run the full frontend suite**: `cd frontend && npm test` — all tests pass.
- [ ] **Manual smoke test**: start backend (`poetry run uvicorn app.main:app --reload`) and frontend (`npm run dev`) against your real Postgres/MinIO instances; walk through: admin creates an editor+reviewer user → editor creates a page with an image/table/video and SEO fields → submits for review → reviewer (different account) edit-publishes it → viewer sees it on the public home page, rates it, searches for it → admin sees the view count/rating/failed-search reports → editor rolls back a page to a prior version.
