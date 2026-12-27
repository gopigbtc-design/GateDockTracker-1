"""Endpoints used by the security / dock mobile app and the web scan console."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import DOCKING, Dock, Trip, TripEvent, User, utcnow
from ..security import SCAN, audit, require
from ..services import trips as svc
from .trips import trip_out

router = APIRouter(prefix="/api/scan", tags=["scan"])


class CodeIn(BaseModel):
    code: str = Field(min_length=1, max_length=64)


class ActionIn(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    action: str = Field(pattern="^(gate_in|dock_start|dock_end|gate_out)$")
    dock_id: int | None = None
    source: str = Field(default="web", max_length=20)
    note: str = Field(default="", max_length=300)


@router.post("/lookup")
def lookup(body: CodeIn, user: User = Depends(require(*SCAN)), db: Session = Depends(get_db)):
    r = svc.lookup(db, body.code, user)
    return {"trip": trip_out(r["trip"]), "next_action": r["next_action"], "next_label": r["next_label"],
            "message": r["message"], "hint": r["hint"]}


@router.post("/action")
def action(body: ActionIn, request: Request, user: User = Depends(require(*SCAN)), db: Session = Depends(get_db)):
    t = svc.perform(db, body.code, body.action, user, body.dock_id, body.source, body.note)
    audit(db, request, user, f"scan_{body.action}", t.ref_no, t.vehicle_no)
    nxt = svc.NEXT_ACTION.get(t.status)
    allowed = nxt if nxt in svc.ROLE_ACTIONS.get(user.role, set()) else None
    return {"trip": trip_out(t), "message": svc.status_message(t), "done": body.action,
            "next_action": allowed, "next_label": svc.ACTION_LABELS.get(allowed or "", "")}


@router.get("/today")
def today(user: User = Depends(require(*SCAN)), db: Session = Depends(get_db)):
    """Today's activity for the signed-in staff role plus vehicles currently relevant to them."""
    start = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    if user.role == "security":
        expected = db.scalars(select(Trip).where(Trip.status == "registered").order_by(Trip.expected_arrival)).unique().all()
        entered = db.scalars(select(Trip).where(Trip.gate_in_at >= start).order_by(Trip.gate_in_at.desc())).unique().all()
        return {"role": "security", "counts": {"entries_today": len(entered), "expected": len(expected)},
                "expected": [trip_out(t) for t in expected[:50]], "done": [trip_out(t) for t in entered[:100]]}
    on_site = db.scalars(select(Trip).where(Trip.status.in_(["inside", "docking", "docked"]))
                         .order_by(Trip.gate_in_at)).unique().all()
    mine = db.scalars(select(TripEvent).where(TripEvent.user_id == user.id, TripEvent.at >= start,
                                              TripEvent.event.in_(["dock_start", "dock_end", "gate_out", "gate_in"]))
                      .order_by(TripEvent.id.desc())).all()
    return {"role": user.role,
            "counts": {"waiting": sum(1 for t in on_site if t.status == "inside"),
                       "docking": sum(1 for t in on_site if t.status == DOCKING),
                       "ready_to_exit": sum(1 for t in on_site if t.status == "docked"),
                       "my_actions_today": len(mine)},
            "on_site": [trip_out(t) for t in on_site],
            "my_actions": [{"event": e.event, "at": e.at.isoformat() + "Z", "vehicle_no": e.trip.vehicle_no,
                            "ref_no": e.trip.ref_no} for e in mine[:100]]}


@router.get("/docks")
def docks(user: User = Depends(require(*SCAN)), db: Session = Depends(get_db)):
    busy = {t.dock_id: t for t in db.scalars(select(Trip).where(Trip.status == DOCKING)).unique().all()}
    return [{"id": d.id, "code": d.code, "name": d.name,
             "occupied_by": busy[d.id].vehicle_no if d.id in busy else None}
            for d in db.scalars(select(Dock).where(Dock.active.is_(True)).order_by(Dock.code)).all()]
