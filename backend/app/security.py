"""Authentication: bcrypt password hashing, JWT access tokens, role checks, login throttling."""
from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from . import config
from .db import get_db
from .models import AuditLog, User
from .services import settings_store

ALGO = "HS256"


def _secret() -> bytes:
    return config.secret_file("jwt.key", 64)


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode()[:72], bcrypt.gensalt(rounds=12)).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode()[:72], hashed.encode())
    except ValueError:
        return False


def password_problems(pw: str, min_len: int) -> str | None:
    if len(pw) < min_len:
        return f"Password must be at least {min_len} characters."
    if not any(c.isalpha() for c in pw) or not any(c.isdigit() for c in pw):
        return "Password must contain letters and numbers."
    return None


def create_token(user: User, minutes: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user.id), "role": user.role, "tv": user.token_version,
               "iat": int(now.timestamp()), "exp": int((now + timedelta(minutes=minutes)).timestamp())}
    return jwt.encode(payload, _secret(), algorithm=ALGO)


def _token_from_request(request: Request) -> str | None:
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.query_params.get("token") if request.url.path.endswith(("/export", "/qr.png", "/gatepass")) else None


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = _token_from_request(request)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    try:
        payload = jwt.decode(token, _secret(), algorithms=[ALGO])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired. Please sign in again.")
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid session")
    user = db.get(User, int(payload.get("sub", 0)))
    if not user or not user.active or user.token_version != payload.get("tv"):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session is no longer valid")
    request.state.user = user
    return user


def require(*roles: str):
    def dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have permission for this action")
        return user
    return dep


# role groups
OWNER = ("owner",)
MANAGE = ("owner", "admin")
OFFICE = ("owner", "admin", "operator")
VIEW = ("owner", "admin", "operator", "viewer")
ALL = ("owner", "admin", "operator", "viewer", "security", "dock")
SCAN = ("owner", "admin", "security", "dock")


def client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


def audit(db: Session, request: Request | None, user: User | None, action: str, target: str = "", detail: str = "") -> None:
    db.add(AuditLog(user_id=user.id if user else None, username=user.username if user else "",
                    action=action, target=target[:200], detail=detail[:500],
                    ip=client_ip(request) if request else ""))
    db.commit()


# ---- simple per-IP throttle for the login endpoint ----
_attempts: dict[str, list[float]] = {}
_alock = threading.Lock()


def throttle_login(ip: str, limit: int = 20, window: int = 300) -> None:
    now = time.time()
    with _alock:
        lst = [t for t in _attempts.get(ip, []) if now - t < window]
        if len(lst) >= limit:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many sign-in attempts. Try again in a few minutes.")
        lst.append(now)
        _attempts[ip] = lst


def session_minutes(db: Session) -> int:
    return int(settings_store.get(db, "session_timeout_minutes") or 720)
