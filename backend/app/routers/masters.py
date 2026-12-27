from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import DOCKING, Dock, Transporter, Trip, User
from ..security import ALL, MANAGE, audit, require
from ..services import settings_store

router = APIRouter(prefix="/api/masters", tags=["masters"])


class DockIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=80)
    location: str = Field(default="", max_length=120)
    active: bool = True


class TransporterIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    contact_person: str = Field(default="", max_length=120)
    phone: str = Field(default="", max_length=30)
    email: str = Field(default="", max_length=160)
    active: bool = True


def dock_out(d: Dock, busy: Trip | None = None) -> dict:
    return {"id": d.id, "code": d.code, "name": d.name, "location": d.location, "active": d.active,
            "occupied_by": {"vehicle_no": busy.vehicle_no, "since": busy.dock_start_at.isoformat() + "Z", "trip_id": busy.id}
            if busy else None}


@router.get("/docks")
def list_docks(user: User = Depends(require(*ALL)), db: Session = Depends(get_db)):
    busy = {t.dock_id: t for t in db.scalars(select(Trip).where(Trip.status == DOCKING)).unique().all()}
    return [dock_out(d, busy.get(d.id)) for d in db.scalars(select(Dock).order_by(Dock.code)).all()]


@router.post("/docks")
def create_dock(body: DockIn, request: Request, user: User = Depends(require(*MANAGE)), db: Session = Depends(get_db)):
    code = body.code.strip().upper()
    if db.scalars(select(Dock).where(func.upper(Dock.code) == code)).first():
        raise HTTPException(409, "Dock code already exists.")
    d = Dock(code=code, name=body.name.strip(), location=body.location.strip(), active=body.active)
    db.add(d)
    db.commit()
    audit(db, request, user, "dock_created", d.code)
    return dock_out(d)


@router.put("/docks/{did}")
def update_dock(did: int, body: DockIn, request: Request, user: User = Depends(require(*MANAGE)), db: Session = Depends(get_db)):
    d = db.get(Dock, did)
    if not d:
        raise HTTPException(404, "Dock not found")
    code = body.code.strip().upper()
    dup = db.scalars(select(Dock).where(func.upper(Dock.code) == code, Dock.id != did)).first()
    if dup:
        raise HTTPException(409, "Dock code already exists.")
    d.code, d.name, d.location, d.active = code, body.name.strip(), body.location.strip(), body.active
    db.commit()
    audit(db, request, user, "dock_updated", d.code)
    return dock_out(d)


@router.get("/transporters")
def list_transporters(user: User = Depends(require(*ALL)), db: Session = Depends(get_db)):
    return [{"id": t.id, "name": t.name, "contact_person": t.contact_person, "phone": t.phone, "email": t.email,
             "active": t.active} for t in db.scalars(select(Transporter).order_by(Transporter.name)).all()]


@router.post("/transporters")
def create_transporter(body: TransporterIn, request: Request, user: User = Depends(require(*MANAGE)), db: Session = Depends(get_db)):
    if db.scalars(select(Transporter).where(func.lower(Transporter.name) == body.name.strip().lower())).first():
        raise HTTPException(409, "Transporter already exists.")
    t = Transporter(**{k: (v.strip() if isinstance(v, str) else v) for k, v in body.model_dump().items()})
    db.add(t)
    db.commit()
    audit(db, request, user, "transporter_created", t.name)
    return {"id": t.id}


@router.put("/transporters/{tid}")
def update_transporter(tid: int, body: TransporterIn, request: Request, user: User = Depends(require(*MANAGE)),
                       db: Session = Depends(get_db)):
    t = db.get(Transporter, tid)
    if not t:
        raise HTTPException(404, "Transporter not found")
    for k, v in body.model_dump().items():
        setattr(t, k, v.strip() if isinstance(v, str) else v)
    db.commit()
    audit(db, request, user, "transporter_updated", t.name)
    return {"id": t.id}


@router.get("/lookups")
def lookups(user: User = Depends(require(*ALL)), db: Session = Depends(get_db)):
    s = settings_store.all_settings(db)
    return {"vehicle_types": s["vehicle_types"], "purposes": s["purposes"],
            "default_validity_hours": s["default_validity_hours"],
            "transporters": [t.name for t in db.scalars(select(Transporter).where(Transporter.active.is_(True))
                                                         .order_by(Transporter.name)).all()]}
