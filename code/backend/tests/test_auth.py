"""
Tests for authentication: accounts stored in the database, JWTs, and the
token requirement on every data endpoint (Task 3).
"""

from __future__ import annotations

import time
import uuid

import jwt
import pytest
from app.main import app
from db.models.user import User
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient
from infrastructure.auth.authentication import AuthenticationSystem
from sqlalchemy import select

client = TestClient(app)
SECRET_KEY = "test-secret-key-pytest"


@pytest.fixture
def auth() -> AuthenticationSystem:
    return AuthenticationSystem(secret_key=SECRET_KEY, token_expiration=24)


def bearer(token: str) -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def unique(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}@example.com"


# -- AuthenticationSystem against a database session ------------------------


async def test_register_stores_user_with_hashed_password(auth, db_session):
    result = await auth.register_user(db_session, "user1", "password1", name="U One")
    assert result["username"] == "user1"
    assert result["token"]
    row = (
        await db_session.execute(select(User).where(User.username == "user1"))
    ).scalar_one()
    assert row.name == "U One"
    assert row.password_hash != "password1"
    assert row.password_hash.startswith("$2")
    assert "password" not in str(result["user"]).lower()


async def test_register_duplicate_is_rejected(auth, db_session):
    await auth.register_user(db_session, "dupe", "pw")
    with pytest.raises(HTTPException) as exc:
        await auth.register_user(db_session, "dupe", "pw2")
    assert exc.value.status_code == 409


async def test_register_requires_username_and_password(auth, db_session):
    with pytest.raises(HTTPException) as exc:
        await auth.register_user(db_session, "", "pw")
    assert exc.value.status_code == 400


async def test_login_success_and_failures(auth, db_session):
    await auth.register_user(db_session, "loginuser", "secret")
    ok = await auth.login_user(db_session, "loginuser", "secret")
    assert auth.verify_token(ok["token"]) == "loginuser"
    for username, password in (("loginuser", "wrong"), ("nobody", "secret")):
        with pytest.raises(HTTPException) as exc:
            await auth.login_user(db_session, username, password)
        assert exc.value.status_code == 401


async def test_current_user_from_token(auth, db_session):
    reg = await auth.register_user(db_session, "me", "pw")
    user = await auth.get_current_user(db_session, bearer(reg["token"]))
    assert user.username == "me"


async def test_token_for_deleted_or_unknown_user_is_rejected(auth, db_session):
    token = auth.generate_token("ghost")
    with pytest.raises(HTTPException) as exc:
        await auth.get_current_user(db_session, bearer(token))
    assert exc.value.status_code == 401


async def test_token_signed_with_other_key_is_rejected(auth, db_session):
    await auth.register_user(db_session, "victim", "pw")
    forged = AuthenticationSystem("another-secret").generate_token("victim")
    with pytest.raises(HTTPException) as exc:
        await auth.get_current_user(db_session, bearer(forged))
    assert exc.value.status_code == 401


def test_token_expiration():
    short = AuthenticationSystem(secret_key=SECRET_KEY, token_expiration=1 / 3600)
    token = short.generate_token("expuser")
    time.sleep(1.1)
    with pytest.raises(jwt.ExpiredSignatureError):
        short.verify_token(token)


async def test_demo_session_reuses_one_demo_user(auth, db_session):
    first = await auth.demo_session(db_session)
    second = await auth.demo_session(db_session)
    assert first["user"]["id"] == second["user"]["id"]
    assert first["username"] == "demo@alphamind.io"


async def test_accounts_survive_a_new_auth_instance(db_session):
    """Users live in the database, not in the AuthenticationSystem object, so a
    restart (a new instance) still knows them."""
    await AuthenticationSystem(SECRET_KEY).register_user(db_session, "keeper", "pw")
    result = await AuthenticationSystem(SECRET_KEY).login_user(
        db_session, "keeper", "pw"
    )
    assert result["username"] == "keeper"


# -- HTTP endpoints -----------------------------------------------------------


def test_register_login_profile_refresh_flow(real_auth):
    email = unique("flow")
    reg = client.post(
        "/api/auth/register", json={"email": email, "name": "Flow", "password": "pw1"}
    )
    assert reg.status_code == 201, reg.text
    login = client.post("/api/auth/login", json={"email": email, "password": "pw1"})
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['token']}"}
    profile = client.get("/api/auth/profile", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["email"] == email
    refreshed = client.post("/api/auth/refresh", headers=headers)
    assert refreshed.status_code == 200 and refreshed.json()["token"]


def test_login_with_username_field(real_auth):
    name = unique("plain")
    client.post("/api/auth/register", json={"username": name, "password": "pw"})
    resp = client.post("/api/auth/login", json={"username": name, "password": "pw"})
    assert resp.status_code == 200


def test_register_requires_an_identifier():
    resp = client.post("/api/auth/register", json={"password": "pw"})
    assert resp.status_code == 400


PROTECTED = [
    ("GET", "/api/v1/portfolio/"),
    ("GET", "/api/v1/portfolio/positions"),
    ("POST", "/api/v1/portfolio/positions/pos-001/close"),
    ("GET", "/api/v1/strategies/"),
    ("DELETE", "/api/v1/strategies/strat-001"),
    ("POST", "/api/v1/backtest/"),
    ("GET", "/api/v1/risk/metrics"),
    ("GET", "/api/v1/market-data/quotes"),
    ("GET", "/api/v1/trading/orders"),
    ("POST", "/api/v1/trading/orders"),
    ("GET", "/api/v1/alternative-data/sources"),
    ("GET", "/api/portfolio/"),
    ("GET", "/api/strategies/"),
]


@pytest.mark.parametrize("method,path", PROTECTED)
def test_data_endpoints_require_a_token(real_auth, method, path):
    resp = client.request(method, path)
    assert resp.status_code == 401, f"{method} {path} -> {resp.status_code}"
    bad = client.request(method, path, headers={"Authorization": "Bearer not-a-jwt"})
    assert bad.status_code == 401


def test_every_schema_endpoint_outside_auth_and_health_is_protected(real_auth):
    """No data endpoint may be added without the token requirement."""
    schema = app.openapi()
    open_paths = {"/health", "/"}
    unprotected = []
    for path, ops in schema["paths"].items():
        # The research library is published references, deliberately public.
        if (
            path in open_paths
            or path.startswith("/api/auth/")
            or path.startswith("/api/v1/research/")
        ):
            continue
        for method in ops:
            filled = path.replace("{", "").replace("}", "")
            resp = client.request(method.upper(), filled)
            if resp.status_code != 401:
                unprotected.append(f"{method.upper()} {path} -> {resp.status_code}")
    assert not unprotected, unprotected


def test_valid_token_reaches_data(real_auth):
    email = unique("data")
    token = client.post(
        "/api/auth/register", json={"email": email, "password": "pw"}
    ).json()["token"]
    resp = client.get(
        "/api/v1/strategies/", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200


def test_demo_endpoint_gives_a_working_token(real_auth):
    resp = client.post("/api/auth/demo")
    assert resp.status_code == 200
    token = resp.json()["token"]
    data = client.get(
        "/api/v1/portfolio/", headers={"Authorization": f"Bearer {token}"}
    )
    assert data.status_code == 200


def test_demo_endpoint_is_disabled_in_production(real_auth, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    assert client.post("/api/auth/demo").status_code == 404


def test_health_stays_public(real_auth):
    assert client.get("/health").status_code == 200


def test_login_is_rate_limited_after_repeated_failures(real_auth, monkeypatch):
    monkeypatch.setenv("LOGIN_MAX_ATTEMPTS", "3")
    email = unique("brute")
    client.post("/api/auth/register", json={"email": email, "password": "right"})
    for _ in range(3):
        bad = client.post("/api/auth/login", json={"email": email, "password": "x"})
        assert bad.status_code == 401
    blocked = client.post("/api/auth/login", json={"email": email, "password": "right"})
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0


@pytest.mark.asyncio
async def test_rate_limit_window_expires_and_success_resets(db_session):
    import datetime as dt

    from infrastructure.auth.authentication import LoginRateLimiter

    now = [dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)]
    limiter = LoginRateLimiter(clock=lambda: now[0])
    for _ in range(5):
        await limiter.failed(db_session, "a")
    assert await limiter.retry_after(db_session, "a") == 900
    now[0] += dt.timedelta(seconds=901)
    assert await limiter.retry_after(db_session, "a") is None
    await limiter.failed(db_session, "b")
    await limiter.succeeded(db_session, "b")
    assert await limiter.retry_after(db_session, "b") is None


@pytest.mark.asyncio
async def test_rate_limit_is_shared_between_limiter_instances(db_session):
    """Two server processes each have their own limiter object; the count
    lives in the database, so both see it."""
    from infrastructure.auth.authentication import LoginRateLimiter

    first, second = LoginRateLimiter(), LoginRateLimiter()
    for _ in range(5):
        await first.failed(db_session, "shared")
    assert await second.retry_after(db_session, "shared") is not None


def test_401_keeps_www_authenticate_header(real_auth):
    resp = client.get("/api/v1/portfolio/")
    assert resp.status_code == 401
    assert resp.headers.get("WWW-Authenticate") == "Bearer"


def test_logout_revokes_the_token(real_auth):
    email = unique("logout")
    client.post("/api/auth/register", json={"email": email, "password": "pw-123456"})
    token = client.post(
        "/api/auth/login", json={"email": email, "password": "pw-123456"}
    ).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/portfolio/", headers=headers).status_code == 200
    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/v1/portfolio/", headers=headers).status_code == 401
    # A fresh login still works.
    again = client.post(
        "/api/auth/login", json={"email": email, "password": "pw-123456"}
    ).json()["token"]
    ok = client.get("/api/v1/portfolio/", headers={"Authorization": f"Bearer {again}"})
    assert ok.status_code == 200


def test_research_library_is_public_with_real_links(real_auth):
    resp = client.get("/api/v1/research/papers")
    assert resp.status_code == 200
    papers = resp.json()
    assert papers and all(p["url"].startswith("https://") for p in papers)
    assert all(p["usedIn"].startswith("code/") for p in papers)


def test_api_sends_security_headers():
    resp = client.get("/health")
    assert resp.headers["x-frame-options"] == "DENY"
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in resp.headers["content-security-policy"]
    # Swagger UI loads from a CDN, so /docs has no CSP.
    assert "content-security-policy" not in client.get("/docs").headers
