from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CANCELLED, REGISTERED, NotificationLog, Trip, User, utcnow
from ..security import ALL, OFFICE, VIEW, audit, require
from ..services import notify, settings_store
from ..services import trips as svc

router = APIRouter(prefix="/api/trips", tags=["trips"])
MOBILE_RE = re.compile(r"^\+?[0-9 \-]{7,20}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def iso(d: datetime | None) -> str | None:
    return d.isoformat() + "Z" if d else None


def to_utc(d: datetime | None) -> datetime | None:
    if d is None:
        return None
    if d.tzinfo:
        d = d.astimezone(timezone.utc).replace(tzinfo=None)
    return d


def trip_out(t: Trip, full: bool = False) -> dict:
    d = {
        "id": t.id, "ref_no": t.ref_no, "code": t.code, "status": t.status, "vehicle_no": t.vehicle_no,
        "vehicle_type": t.vehicle_type, "transporter": t.transporter, "driver_name": t.driver_name,
        "driver_mobile": t.driver_mobile, "driver_email": t.driver_email, "purpose": t.purpose,
        "expected_arrival": iso(t.expected_arrival), "valid_until": iso(t.valid_until), "po_ref": t.po_ref,
        "remarks": t.remarks, "gps_url": t.gps_url, "notify_channels": [c for c in t.notify_channels.split(",") if c],
        "dock": {"id": t.dock.id, "code": t.dock.code, "name": t.dock.name} if t.dock else None,
        "gate_in_at": iso(t.gate_in_at), "dock_start_at": iso(t.dock_start_at), "dock_end_at": iso(t.dock_end_at),
        "gate_out_at": iso(t.gate_out_at), "created_at": iso(t.created_at), "cancel_reason": t.cancel_reason,
        **svc.durations(t),
    }
    if full:
        d["events"] = [{"event": e.event, "at": iso(e.at), "user": e.user_name, "source": e.source, "note": e.note}
                       for e in t.events]
    return d


class TripIn(BaseModel):
    vehicle_no: str = Field(min_length=4, max_length=20)
    vehicle_type: str = Field(default="", max_length=60)
    transporter: str = Field(default="", max_length=120)
    driver_name: str = Field(min_length=2, max_length=120)
    driver_mobile: str = Field(max_length=30)
    driver_email: str = Field(default="", max_length=160)
    purpose: str = Field(default="Unloading", max_length=30)
    expected_arrival: datetime | None = None
    valid_until: datetime | None = None
    po_ref: str = Field(default="", max_length=60)
    remarks: str = Field(default="", max_length=1000)
    gps_url: str = Field(default="", max_length=500)
    notify_channels: list[str] = Field(default_factory=lambda: ["email"])

    @field_validator("driver_mobile")
    @classmethod
    def _mobile(cls, v: str) -> str:
        v = v.strip()
        if not MOBILE_RE.match(v):
            raise ValueError("Enter a valid mobile number")
        return v

    @field_validator("driver_email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip()
        if v and not EMAIL_RE.match(v):
            raise ValueError("Enter a valid email address")
        return v

    @field_validator("gps_url")
    @classmethod
    def _gps(cls, v: str) -> str:
        v = v.strip()
        if v and not re.match(r"^https?://[^\s<>\"']+$", v, re.I):
            raise ValueError("GPS tracking URL must start with http:// or https://")
        return v

    @field_validator("notify_channels")
    @classmethod
    def _ch(cls, v: list[str]) -> list[str]:
        return [c for c in v if c in ("email",)]


def _apply(t: Trip, body: TripIn, db: Session) -> None:
    hours = int(settings_store.get(db, "default_validity_hours") or 24)
    t.vehicle_no = svc.normalise_vehicle(body.vehicle_no)
    t.vehicle_type = body.vehicle_type.strip()
    t.transporter = body.transporter.strip()
    t.driver_name = body.driver_name.strip()
    t.driver_mobile = body.driver_mobile
    t.driver_email = body.driver_email
    t.purpose = body.purpose.strip() or "Unloading"
    t.expected_arrival = to_utc(body.expected_arrival)
    vu = to_utc(body.valid_until) or ((t.expected_arrival or utcnow()) + timedelta(hours=hours))
    if vu <= utcnow():
        raise HTTPException(400, "Pass validity must be in the future.")
    t.valid_until = vu
    t.po_ref = body.po_ref.strip()
    t.remarks = body.remarks.strip()
    t.gps_url = body.gps_url
    t.notify_channels = ",".join(body.notify_channels)


@router.get("")
def list_trips(user: User = Depends(require(*VIEW)), db: Session = Depends(get_db),
               q: str = "", status: str = "", date_from: datetime | None = None, date_to: datetime | None = None,
               transporter: str = "", page: int = Query(1, ge=1), size: int = Query(25, ge=1, le=200)):
    svc.expire_old(db)
    stmt = select(Trip)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Trip.vehicle_no.ilike(like), Trip.driver_name.ilike(like), Trip.ref_no.ilike(like),
                              Trip.driver_mobile.ilike(like), Trip.code == q.strip(), Trip.po_ref.ilike(like)))
    if status == "active":
        stmt = stmt.where(Trip.status.in_(["registered", "inside", "docking", "docked"]))
    elif status == "on_site":
        stmt = stmt.where(Trip.status.in_(["inside", "docking", "docked"]))
    elif status:
        stmt = stmt.where(Trip.status == status)
    if date_from:
        stmt = stmt.where(Trip.created_at >= to_utc(date_from))
    if date_to:
        stmt = stmt.where(Trip.created_at < to_utc(date_to))
    if transporter:
        stmt = stmt.where(Trip.transporter == transporter)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Trip.id.desc()).offset((page - 1) * size).limit(size)).unique().all()
    return {"total": total, "page": page, "size": size, "items": [trip_out(t) for t in rows]}


@router.post("")
def create(body: TripIn, request: Request, bg: BackgroundTasks, user: User = Depends(require(*OFFICE)),
           db: Session = Depends(get_db)):
    svc.expire_old(db)
    data = Trip()
    _apply(data, body, db)
    dup = db.scalars(select(Trip).where(Trip.vehicle_no == data.vehicle_no,
                                        Trip.status.in_(["registered", "inside", "docking", "docked"]))).first()
    if dup:
        raise HTTPException(409, f"Vehicle {data.vehicle_no} already has an open pass ({dup.ref_no}, {dup.status}). "
                                 "Close or cancel it first.")
    fields = {c: getattr(data, c) for c in ("vehicle_no", "vehicle_type", "transporter", "driver_name", "driver_mobile",
                                            "driver_email", "purpose", "expected_arrival", "valid_until", "po_ref",
                                            "remarks", "gps_url", "notify_channels")}
    t = svc.create_trip(db, fields, user)
    audit(db, request, user, "trip_registered", t.ref_no, t.vehicle_no)
    bg.add_task(notify.send_gate_pass, t.id)
    return trip_out(t, full=True)


@router.get("/{tid}")
def get_trip(tid: int, user: User = Depends(require(*ALL)), db: Session = Depends(get_db)):
    t = db.get(Trip, tid)
    if not t:
        raise HTTPException(404, "Trip not found")
    d = trip_out(t, full=True)
    d["notifications"] = [{"channel": n.channel, "recipient": n.recipient, "status": n.status, "detail": n.detail,
                           "at": iso(n.at)} for n in db.scalars(select(NotificationLog).where(NotificationLog.trip_id == tid)
                                                                 .order_by(NotificationLog.id.desc()).limit(30)).all()]
    return d


@router.put("/{tid}")
def update(tid: int, body: TripIn, request: Request, user: User = Depends(require(*OFFICE)), db: Session = Depends(get_db)):
    t = db.get(Trip, tid)
    if not t:
        raise HTTPException(404, "Trip not found")
    if t.status != REGISTERED:
        # after gate entry only remarks / GPS link / PO can change
        t.remarks, t.gps_url, t.po_ref = body.remarks.strip(), body.gps_url, body.po_ref.strip()
    else:
        _apply(t, body, db)
    svc.add_event(db, t, "updated", user)
    db.commit()
    audit(db, request, user, "trip_updated", t.ref_no)
    return trip_out(t, full=True)


class CancelIn(BaseModel):
    reason: str = Field(min_length=2, max_length=200)


@router.post("/{tid}/cancel")
def cancel(tid: int, body: CancelIn, request: Request, user: User = Depends(require(*OFFICE)), db: Session = Depends(get_db)):
    t = db.get(Trip, tid)
    if not t:
        raise HTTPException(404, "Trip not found")
    if t.status != REGISTERED:
        raise HTTPException(409, "Only a pass that has not entered the gate can be cancelled.")
    t.status, t.active_code, t.cancel_reason = CANCELLED, None, body.reason.strip()
    svc.add_event(db, t, "cancelled", user, note=body.reason)
    db.commit()
    audit(db, request, user, "trip_cancelled", t.ref_no, body.reason)
    return trip_out(t, full=True)


class ExtendIn(BaseModel):
    valid_until: datetime


@router.post("/{tid}/extend")
def extend(tid: int, body: ExtendIn, request: Request, user: User = Depends(require(*OFFICE)), db: Session = Depends(get_db)):
    t = db.get(Trip, tid)
    if not t:
        raise HTTPException(404, "Trip not found")
    if t.status not in ("registered",):
        raise HTTPException(409, "Validity can be extended only before gate entry.")
    vu = to_utc(body.valid_until)
    if vu <= utcnow():
        raise HTTPException(400, "Validity must be in the future.")
    t.valid_until = vu
    svc.add_event(db, t, "validity_extended", user, note=vu.isoformat())
    db.commit()
    audit(db, request, user, "trip_extended", t.ref_no)
    return trip_out(t, full=True)


@router.post("/{tid}/resend")
def resend(tid: int, request: Request, bg: BackgroundTasks, user: User = Depends(require(*OFFICE)), db: Session = Depends(get_db)):
    t = db.get(Trip, tid)
    if not t:
        raise HTTPException(404, "Trip not found")
    if t.status != REGISTERED:
        raise HTTPException(409, "The pass can be re-sent only before gate entry.")
    bg.add_task(notify.send_gate_pass, t.id)
    svc.add_event(db, t, "pass_resent", user)
    db.commit()
    audit(db, request, user, "pass_resent", t.ref_no)
    return {"ok": True}


@router.get("/{tid}/qr.png")
def qr(tid: int, user: User = Depends(require(*ALL)), db: Session = Depends(get_db)):
    t = db.get(Trip, tid)
    if not t:
        raise HTTPException(404, "Trip not found")
    return Response(svc.qr_png(t.code), media_type="image/png", headers={"Cache-Control": "private, max-age=300"})


@router.get("/{tid}/qr.svg")
def qr_svg(tid: int, user: User = Depends(require(*ALL)), db: Session = Depends(get_db)):
    t = db.get(Trip, tid)
    if not t:
        raise HTTPException(404, "Trip not found")
    return Response(svc.qr_svg(t.code), media_type="image/svg+xml")
