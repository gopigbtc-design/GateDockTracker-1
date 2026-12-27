from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User, utcnow
from ..security import (audit, client_ip, create_token, get_current_user, hash_password, password_problems,
                        session_minutes, throttle_login, verify_password)
from ..services import settings_store

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=1, max_length=200)
    client: str = Field(default="web", max_length=20)


def user_out(u: User) -> dict:
    return {"id": u.id, "username": u.username, "full_name": u.full_name, "role": u.role, "email": u.email,
            "mobile": u.mobile, "must_change_password": u.must_change_password, "default_dock_id": u.default_dock_id}


@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    throttle_login(client_ip(request))
    s = settings_store.all_settings(db)
    user = db.scalars(select(User).where(func.lower(User.username) == body.username.strip().lower())).first()
    now = utcnow()
    if user and user.locked_until and user.locked_until > now:
        mins = int((user.locked_until - now).total_seconds() // 60) + 1
        raise HTTPException(423, f"Account locked after too many failed attempts. Try again in {mins} minute(s).")
    if not user or not verify_password(body.password, user.password_hash):
        if user:
            user.failed_attempts += 1
            if user.failed_attempts >= int(s["lockout_attempts"]):
                user.locked_until = now + timedelta(minutes=int(s["lockout_minutes"]))
                user.failed_attempts = 0
            db.commit()
            audit(db, request, user, "login_failed", user.username)
        raise HTTPException(401, "Incorrect username or password.")
    if not user.active:
        raise HTTPException(403, "This account is disabled. Contact the administrator.")
    if body.client == "mobile" and user.role not in ("security", "dock", "owner", "admin"):
        raise HTTPException(403, "The mobile app is for security and dock staff.")
    user.failed_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    db.commit()
    audit(db, request, user, "login", body.client)
    minutes = session_minutes(db)
    return {"token": create_token(user, minutes), "expires_in": minutes * 60, "user": user_out(user)}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user_out(user)


class ChangePw(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(max_length=200)


@router.post("/change-password")
def change_password(body: ChangePw, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect.")
    prob = password_problems(body.new_password, int(settings_store.get(db, "password_min_length")))
    if prob:
        raise HTTPException(400, prob)
    if body.new_password == body.current_password:
        raise HTTPException(400, "New password must be different.")
    u = db.get(User, user.id)
    u.password_hash = hash_password(body.new_password)
    u.must_change_password = False
    u.token_version += 1
    db.commit()
    audit(db, request, u, "password_changed", u.username)
    return {"token": create_token(u, session_minutes(db)), "user": user_out(u)}


@router.post("/logout-all")
def logout_all(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    u = db.get(User, user.id)
    u.token_version += 1
    db.commit()
    audit(db, request, u, "logout_all", u.username)
    return {"ok": True}
