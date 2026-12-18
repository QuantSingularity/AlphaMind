import datetime
import os
import secrets
import uuid
from typing import Any, Dict, Optional

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from db.models.login_failure import LoginFailure
from db.models.revoked_token import RevokedToken
from db.models.user import User
from db.repositories.user_repository import UserRepository
from db.session import get_db
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/api/auth", tags=["auth"])

security = HTTPBearer()


class RegisterRequest(BaseModel):
    # The mobile client registers with name/email; the original API used
    # username. Accept either so both clients work (email preferred as the id).
    username: Optional[str] = None
    email: Optional[str] = None
    name: Optional[str] = None
    password: str


class LoginRequest(BaseModel):
    username: Optional[str] = None
    email: Optional[str] = None
    password: str


DEMO_USERNAME = "demo@alphamind.io"


class AuthenticationSystem:
    """
    Password hashing and JWT handling for the AlphaMind API. Accounts are
    stored in the ``users`` table (see db/models/user.py), so every method
    that touches a user takes the request's database session.
    """

    def __init__(self, secret_key: str, token_expiration: float = 24) -> None:
        self.secret_key = secret_key
        self.token_expiration = token_expiration

    # -- passwords and tokens (no database) ---------------------------------

    @staticmethod
    def hash_password(password: str) -> str:
        return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode()

    @staticmethod
    def check_password(password: str, password_hash: str) -> bool:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode())

    def generate_token(self, username: str) -> str:
        now = datetime.datetime.now(datetime.timezone.utc)
        payload = {
            "exp": now + datetime.timedelta(hours=self.token_expiration),
            "iat": now,
            "sub": username,
            "jti": uuid.uuid4().hex,
        }
        return jwt.encode(payload, self.secret_key, algorithm="HS256")

    def decode_token(self, token: str) -> Dict[str, Any]:
        return jwt.decode(token, self.secret_key, algorithms=["HS256"])

    def verify_token(self, token: str) -> str:
        return self.decode_token(token)["sub"]

    @staticmethod
    def public_user(user: User) -> Dict[str, Any]:
        """A user without sensitive fields."""
        return {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "name": user.name,
        }

    def _session_response(self, message: str, user: User) -> Dict[str, Any]:
        return {
            "message": message,
            "token": self.generate_token(user.username),
            "username": user.username,
            "user": self.public_user(user),
        }

    # -- accounts (database) -------------------------------------------------

    async def register_user(
        self,
        session: AsyncSession,
        username: str,
        password: str,
        name: Optional[str] = None,
        email: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not username or not password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing username or password",
            )
        repo = UserRepository(session)
        if await repo.get_by_username(username):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User already exists",
            )
        user = await repo.create(
            id=uuid.uuid4().hex,
            username=username,
            email=email or username,
            name=name or username,
            password_hash=self.hash_password(password),
        )
        await session.commit()
        return self._session_response("User registered successfully", user)

    async def login_user(
        self, session: AsyncSession, username: str, password: str
    ) -> Dict[str, Any]:
        if not username or not password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing username or password",
            )
        user = await UserRepository(session).get_by_username(username)
        if user is None or not self.check_password(password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
            )
        return self._session_response("Login successful", user)

    async def demo_session(self, session: AsyncSession) -> Dict[str, Any]:
        """Sign in as the shared demo user, creating it on first use. The demo
        account has a random password nobody knows, so it can only be entered
        through this development-only path."""
        repo = UserRepository(session)
        user = await repo.get_by_username(DEMO_USERNAME)
        if user is None:
            user = await repo.create(
                id=uuid.uuid4().hex,
                username=DEMO_USERNAME,
                email=DEMO_USERNAME,
                name="Demo Trader",
                password_hash=self.hash_password(secrets.token_urlsafe(32)),
            )
            await session.commit()
        return self._session_response("Demo session started", user)

    async def get_current_user(
        self, session: AsyncSession, credentials: HTTPAuthorizationCredentials
    ) -> User:
        invalid = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token is invalid or expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
        try:
            payload = self.decode_token(credentials.credentials)
        except jwt.InvalidTokenError:  # includes ExpiredSignatureError
            raise invalid
        jti = payload.get("jti")
        if jti and await session.get(RevokedToken, jti) is not None:
            raise invalid
        user = await UserRepository(session).get_by_username(payload["sub"])
        if user is None:
            raise invalid
        return user


def is_production() -> bool:
    environment = os.getenv("ENVIRONMENT", os.getenv("APP_ENV", "development"))
    return environment.lower() in {"production", "prod", "staging"}


_auth_system: Optional[AuthenticationSystem] = None


def get_auth_system() -> AuthenticationSystem:
    global _auth_system
    if _auth_system is None:
        default_secret = "change-this-secret-key-in-production"
        secret_key = os.getenv("SECRET_KEY", default_secret)
        # Fail closed: never run a real deployment on the placeholder secret.
        if is_production() and (secret_key == default_secret or len(secret_key) < 32):
            raise RuntimeError(
                "SECRET_KEY must be set to a strong (>=32 char) value outside "
                "development. Refusing to start the auth system with an insecure key."
            )
        token_expiration = float(os.getenv("JWT_EXPIRATION_HOURS", "24"))
        _auth_system = AuthenticationSystem(
            secret_key=secret_key,
            token_expiration=token_expiration,
        )
    return _auth_system


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    request: RegisterRequest, session: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    # Use email as the identifier when provided (mobile client), else username.
    identifier = request.email or request.username
    if not identifier:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either email or username is required",
        )
    return await get_auth_system().register_user(
        session, identifier, request.password, name=request.name, email=request.email
    )


class LoginRateLimiter:
    """Refuse logins for an account after too many failures in a window
    (LOGIN_MAX_ATTEMPTS, default 5, per LOGIN_WINDOW_SECONDS, default 900).
    Failures are stored in the database (login_failures), so the limit holds
    across server processes. Each method commits its own write, because the
    request session is rolled back when the login raises."""

    def __init__(self, clock=None) -> None:
        self._clock = clock or (lambda: datetime.datetime.now(datetime.timezone.utc))

    @staticmethod
    def _limits() -> tuple[int, float]:
        return (
            int(os.getenv("LOGIN_MAX_ATTEMPTS", "5")),
            float(os.getenv("LOGIN_WINDOW_SECONDS", "900")),
        )

    def _since(self) -> datetime.datetime:
        return self._clock() - datetime.timedelta(seconds=self._limits()[1])

    async def retry_after(self, session: AsyncSession, key: str) -> Optional[int]:
        """Seconds until the next attempt is allowed, or None if allowed."""
        limit, window = self._limits()
        result = await session.execute(
            select(LoginFailure.failed_at)
            .where(LoginFailure.key == key)
            .where(LoginFailure.failed_at > self._since())
            .order_by(LoginFailure.failed_at)
        )
        rows = result.scalars().all()
        if len(rows) < limit:
            return None
        oldest = rows[-limit]
        if oldest.tzinfo is None:  # SQLite returns naive UTC datetimes
            oldest = oldest.replace(tzinfo=datetime.timezone.utc)
        elapsed = (self._clock() - oldest).total_seconds()
        return max(1, int(window - elapsed))

    async def failed(self, session: AsyncSession, key: str) -> None:
        await session.execute(
            delete(LoginFailure).where(LoginFailure.failed_at <= self._since())
        )
        session.add(LoginFailure(key=key, failed_at=self._clock()))
        await session.commit()

    async def succeeded(self, session: AsyncSession, key: str) -> None:
        await session.execute(delete(LoginFailure).where(LoginFailure.key == key))
        await session.commit()


login_limiter = LoginRateLimiter()


@router.post("/login")
async def login(
    request: LoginRequest, session: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    identifier = request.email or request.username
    if not identifier:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either email or username is required",
        )
    key = identifier.strip().lower()
    wait = await login_limiter.retry_after(session, key)
    if wait is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed logins; try again in {wait} seconds",
            headers={"Retry-After": str(wait)},
        )
    try:
        result = await get_auth_system().login_user(
            session, identifier, request.password
        )
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            await login_limiter.failed(session, key)
        raise
    await login_limiter.succeeded(session, key)
    return result


@router.post("/demo")
async def demo(session: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    """Development only: a session for the shared demo user, so the dashboard
    can be explored without registering. Disabled in production and staging."""
    if is_production():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")
    return await get_auth_system().demo_session(session)


@router.get("/profile")
async def profile(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    session: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    auth = get_auth_system()
    user = await auth.get_current_user(session, credentials)
    return auth.public_user(user)


@router.post("/refresh")
async def refresh(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    session: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    auth = get_auth_system()
    user = await auth.get_current_user(session, credentials)
    return {"token": auth.generate_token(user.username), "user": auth.public_user(user)}


@router.post("/logout")
async def logout(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(
        HTTPBearer(auto_error=False)
    ),
    session: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Revoke the presented token: it is refused from now until it would
    have expired. Expired revocations are pruned here."""
    if credentials is not None:
        try:
            payload = get_auth_system().decode_token(credentials.credentials)
        except jwt.InvalidTokenError:
            payload = None
        if payload and payload.get("jti"):
            now = datetime.datetime.now(datetime.timezone.utc)
            await session.execute(
                delete(RevokedToken).where(RevokedToken.expires_at < now)
            )
            if await session.get(RevokedToken, payload["jti"]) is None:
                session.add(
                    RevokedToken(
                        jti=payload["jti"],
                        expires_at=datetime.datetime.fromtimestamp(
                            payload["exp"], datetime.timezone.utc
                        ),
                    )
                )
            await session.commit()
    return {"message": "Logged out successfully"}
