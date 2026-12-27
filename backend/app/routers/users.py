from __future__ import annotations

import re
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ROLES, Dock, User
from ..security import MANAGE, audit, hash_password, password_problems, require
from ..services import settings_store

router = APIRouter(prefix="/api/users", tags=["users"])
USERNAME_RE = re.compile(r"^[A-Za-z0-9._-]{3,60}$")


def out(u: User) -> dict:
    return {"id": u.id, "username": u.username, "full_name": u.full_name, "email": u.email, "mobile": u.mobile,
            "role": u.role, "active": u.active, "locked": bool(u.locked_until), "default_dock_id": u.default_dock_id,
            "must_change_password": u.must_change_password,
            "last_login_at": u.last_login_at.isoformat() + "Z" if u.last_login_at else None,
            "created_at": u.created_at.isoformat() + "Z"}


def _can_manage(actor: User, role: str) -> bool:
    if actor.role == "owner":
        return True
    return role not in ("owner", "admin")


class UserIn(BaseModel):
    username: str = Field(max_length=60)
    full_name: str = Field(min_length=1, max_length=120)
    email: str = Field(default="", max_length=160)
    mobile: str = Field(default="", max_length=30)
    role: str
    password: str = Field(default="", max_length=200)
    active: bool = True
    default_dock_id: int | None = None

    @field_validator("role")
    @classmethod
    def _role(cls, v: str) -> str:
        if v not in ROLES:
            raise ValueError("Invalid role")
        return v


@router.get("")
def list_users(user: User = Depends(require(*MANAGE)), db: Session = Depends(get_db)):
    return [out(u) for u in db.scalars(select(User).order_by(User.role, User.username)).all()]


@router.post("")
def create_user(body: UserIn, request: Request, actor: User = Depends(require(*MANAGE)), db: Session = Depends(get_db)):
    if not USERNAME_RE.match(body.username):
        raise HTTPException(400, "Username: 3-60 letters, numbers, dot, dash or underscore.")
    if not _can_manage(actor, body.role):
        raise HTTPException(403, "Only the owner can create owner or admin accounts.")
    if db.scalars(select(User).where(func.lower(User.username) == body.username.lower())).first():
        raise HTTPException(409, "Username already exists.")
    pw = body.password or ""
    prob = password_problems(pw, int(settings_store.get(db, "password_min_length")))
    if prob:
        raise HTTPException(400, prob)
    if body.default_dock_id and not db.get(Dock, body.default_dock_id):
        raise HTTPException(400, "Dock not found")
    u = User(username=body.username, full_name=body.full_name.strip(), email=body.email.strip(), mobile=body.mobile.strip(),
             role=body.role, password_hash=hash_password(pw), active=body.active, must_change_password=True,
             default_dock_id=body.default_dock_id)
    db.add(u)
    db.commit()
    audit(db, request, actor, "user_created", u.username, u.role)
    return out(u)


@router.put("/{uid}")
def update_user(uid: int, body: UserIn, request: Request, actor: User = Depends(require(*MANAGE)), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "User not found")
    if not _can_manage(actor, u.role) or not _can_manage(actor, body.role):
        raise HTTPException(403, "Only the owner can change owner or admin accounts.")
    if u.role == "owner" and (body.role != "owner" or not body.active):
        owners = db.scalar(select(func.count(User.id)).where(User.role == "owner", User.active.is_(True)))
        if owners <= 1:
            raise HTTPException(400, "At least one active owner account is required.")
    u.full_name, u.email, u.mobile = body.full_name.strip(), body.email.strip(), body.mobile.strip()
    if u.role != body.role or u.active != body.active:
        u.token_version += 1
    u.role, u.active, u.default_dock_id = body.role, body.active, body.default_dock_id
    if body.password:
        prob = password_problems(body.password, int(settings_store.get(db, "password_min_length")))
        if prob:
            raise HTTPException(400, prob)
        u.password_hash = hash_password(body.password)
        u.must_change_password = True
        u.token_version += 1
    db.commit()
    audit(db, request, actor, "user_updated", u.username, f"role={u.role} active={u.active}")
    return out(u)


@router.post("/{uid}/reset-password")
def reset_password(uid: int, request: Request, actor: User = Depends(require(*MANAGE)), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "User not found")
    if not _can_manage(actor, u.role):
        raise HTTPException(403, "Only the owner can reset owner or admin passwords.")
    temp = "Gd" + secrets.token_urlsafe(6).replace("-", "x").replace("_", "y") + str(secrets.randbelow(90) + 10)
    u.password_hash = hash_password(temp)
    u.must_change_password = True
    u.token_version += 1
    u.locked_until = None
    u.failed_attempts = 0
    db.commit()
    audit(db, request, actor, "password_reset", u.username)
    return {"temporary_password": temp}


@router.post("/{uid}/unlock")
def unlock(uid: int, request: Request, actor: User = Depends(require(*MANAGE)), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "User not found")
    u.locked_until = None
    u.failed_attempts = 0
    db.commit()
    audit(db, request, actor, "user_unlocked", u.username)
    return out(u)
