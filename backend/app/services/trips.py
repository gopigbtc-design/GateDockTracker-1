"""Trip (vehicle registration) business rules: gate codes, status transitions, time calculations."""
from __future__ import annotations

import io
import re
import secrets
from datetime import datetime

import segno
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import (ACTIVE_STATUSES, CANCELLED, DOCKED, DOCKING, EXITED, EXPIRED, INSIDE, REGISTERED, Dock, Trip,
                      TripEvent, User, utcnow)

VEHICLE_RE = re.compile(r"[^A-Z0-9]")


def normalise_vehicle(no: str) -> str:
    s = VEHICLE_RE.sub("", (no or "").upper())
    # pretty format Indian style: TN09AB2231 -> TN 09 AB 2231
    m = re.fullmatch(r"([A-Z]{2})(\d{1,2})([A-Z]{0,3})(\d{1,4})", s)
    if m:
        return " ".join(p for p in m.groups() if p)
    return (no or "").strip().upper()[:20]


def normalise_code(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    return digits[-4:] if len(digits) >= 4 else digits


def new_ref(db: Session) -> str:
    today = utcnow().strftime("%y%m%d")
    n = db.scalar(select(func.count(Trip.id)).where(Trip.ref_no.like(f"GP{today}%"))) or 0
    return f"GP{today}{n + 1:04d}"


def allocate_code(db: Session) -> str:
    used = set(db.scalars(select(Trip.active_code).where(Trip.active_code.is_not(None))).all())
    if len(used) >= 9000:
        raise HTTPException(409, "No free gate codes. Close or cancel old passes first.")
    while True:
        code = f"{secrets.randbelow(9000) + 1000}"
        if code not in used:
            return code


def add_event(db: Session, trip: Trip, event: str, user: User | None, source: str = "web", note: str = "") -> None:
    trip.events.append(TripEvent(event=event, user_id=user.id if user else None,
                                 user_name=user.full_name if user else "system", source=source, note=note[:300]))


def create_trip(db: Session, data: dict, user: User) -> Trip:
    for attempt in range(5):
        trip = Trip(**data)
        trip.ref_no = new_ref(db)
        trip.code = allocate_code(db)
        trip.active_code = trip.code
        trip.status = REGISTERED
        trip.created_by = user.id
        add_event(db, trip, "registered", user, note=f"Gate code issued")
        db.add(trip)
        try:
            db.commit()
            db.refresh(trip)
            return trip
        except IntegrityError:
            db.rollback()
    raise HTTPException(409, "Could not allocate a unique gate code, please retry.")


def expire_old(db: Session) -> int:
    """Mark registered passes whose validity has passed as expired (frees their code)."""
    now = utcnow()
    rows = db.scalars(select(Trip).where(Trip.status == REGISTERED, Trip.valid_until < now)).all()
    for t in rows:
        t.status = EXPIRED
        t.active_code = None
        add_event(db, t, "expired", None, source="system")
    if rows:
        db.commit()
    return len(rows)


def minutes(a: datetime | None, b: datetime | None) -> int | None:
    if a and b:
        return max(0, int((b - a).total_seconds() // 60))
    return None


def durations(t: Trip, now: datetime | None = None) -> dict:
    now = now or utcnow()
    return {
        "waiting_min": minutes(t.gate_in_at, t.dock_start_at or (now if t.status == INSIDE else None)),
        "dock_min": minutes(t.dock_start_at, t.dock_end_at or (now if t.status == DOCKING else None)),
        "post_dock_min": minutes(t.dock_end_at, t.gate_out_at or (now if t.status == DOCKED else None)),
        "total_min": minutes(t.gate_in_at, t.gate_out_at or (now if t.status in (INSIDE, DOCKING, DOCKED) else None)),
    }


ACTION_LABELS = {"gate_in": "Confirm Gate Entry", "dock_start": "Start Docking",
                 "dock_end": "End Docking", "gate_out": "Mark Gate Exit"}
ROLE_ACTIONS = {
    "security": {"gate_in"},
    "dock": {"dock_start", "dock_end", "gate_out"},
    "owner": {"gate_in", "dock_start", "dock_end", "gate_out"},
    "admin": {"gate_in", "dock_start", "dock_end", "gate_out"},
}
NEXT_ACTION = {REGISTERED: "gate_in", INSIDE: "dock_start", DOCKING: "dock_end", DOCKED: "gate_out"}


def status_message(t: Trip) -> str:
    return {
        REGISTERED: "Pass valid. Vehicle can enter.",
        INSIDE: "Vehicle is inside. Waiting for a dock.",
        DOCKING: "Docking in progress.",
        DOCKED: "Docking completed. Ready for gate exit.",
        EXITED: "Trip closed. Vehicle has already exited.",
        CANCELLED: "This pass was cancelled.",
        EXPIRED: "This pass has expired.",
    }.get(t.status, t.status)


def find_active_by_code(db: Session, code: str) -> Trip | None:
    code = normalise_code(code)
    if len(code) != 4:
        return None
    return db.scalars(select(Trip).where(Trip.active_code == code)).first()


def lookup(db: Session, raw: str, user: User) -> dict:
    expire_old(db)
    code = normalise_code(raw)
    if len(code) != 4:
        raise HTTPException(400, "Enter a valid 4-digit gate code.")
    trip = find_active_by_code(db, code)
    if not trip:
        # last closed trip with this code, for a helpful message
        last = db.scalars(select(Trip).where(Trip.code == code).order_by(Trip.id.desc())).first()
        if last and (utcnow() - last.updated_at).total_seconds() < 2 * 86400:
            raise HTTPException(404, f"Pass not valid. {status_message(last)}")
        raise HTTPException(404, "Invalid or expired gate code. Contact the admin office.")
    nxt = NEXT_ACTION.get(trip.status)
    allowed = nxt if nxt in ROLE_ACTIONS.get(user.role, set()) else None
    hint = ""
    if nxt and not allowed:
        hint = ("Gate entry is already logged. Docking actions are done by dock staff."
                if user.role == "security" else "Gate entry must be logged by security first.")
    return {"trip": trip, "next_action": allowed, "next_label": ACTION_LABELS.get(allowed or "", ""),
            "message": status_message(trip), "hint": hint}


def perform(db: Session, raw: str, action: str, user: User, dock_id: int | None, source: str, note: str = "") -> Trip:
    trip = find_active_by_code(db, raw)
    if not trip:
        raise HTTPException(404, "Invalid or expired gate code.")
    if action not in ROLE_ACTIONS.get(user.role, set()):
        raise HTTPException(403, "Your role cannot perform this action.")
    expected = NEXT_ACTION.get(trip.status)
    if action != expected:
        raise HTTPException(409, f"Action not allowed now. {status_message(trip)}")
    now = utcnow()
    if action == "gate_in":
        if trip.valid_until < now:
            trip.status = EXPIRED
            trip.active_code = None
            add_event(db, trip, "expired", None, source="system")
            db.commit()
            raise HTTPException(409, "This pass has expired. Ask the office to issue a new pass.")
        trip.status, trip.gate_in_at, trip.gate_in_by = INSIDE, now, user.id
    elif action == "dock_start":
        if not dock_id:
            raise HTTPException(400, "Select the dock.")
        dock = db.get(Dock, dock_id)
        if not dock or not dock.active:
            raise HTTPException(400, "Selected dock is not available.")
        busy = db.scalars(select(Trip).where(Trip.dock_id == dock_id, Trip.status == DOCKING)).first()
        if busy:
            raise HTTPException(409, f"Dock {dock.code} is occupied by {busy.vehicle_no}. End that docking first.")
        trip.status, trip.dock_id, trip.dock_start_at, trip.dock_start_by = DOCKING, dock_id, now, user.id
    elif action == "dock_end":
        trip.status, trip.dock_end_at, trip.dock_end_by = DOCKED, now, user.id
    elif action == "gate_out":
        trip.status, trip.gate_out_at, trip.gate_out_by = EXITED, now, user.id
        trip.active_code = None
    add_event(db, trip, action, user, source=source, note=note)
    db.commit()
    db.refresh(trip)
    return trip


def qr_png(code: str, scale: int = 10) -> bytes:
    buf = io.BytesIO()
    segno.make_qr(code, error="m").save(buf, kind="png", scale=scale, border=2, dark="#1d2160")
    return buf.getvalue()


def qr_svg(code: str) -> str:
    buf = io.BytesIO()
    segno.make_qr(code, error="m").save(buf, kind="svg", scale=8, border=2, dark="#1d2160", xmldecl=False)
    return buf.getvalue().decode()
