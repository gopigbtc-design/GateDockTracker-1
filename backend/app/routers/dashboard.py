from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import DOCKING, Dock, Trip, User, utcnow
from ..security import VIEW, require
from ..services import settings_store
from ..services import trips as svc
from .trips import trip_out

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


def _avg(vals):
    v = [x for x in vals if x is not None]
    return round(sum(v) / len(v)) if v else None


@router.get("")
def dashboard(tz: int = 330, user: User = Depends(require(*VIEW)), db: Session = Depends(get_db)):
    """tz = browser offset from UTC in minutes (India = 330) so 'today' follows local time."""
    svc.expire_old(db)
    s = settings_store.all_settings(db)
    now = utcnow()
    local_now = now + timedelta(minutes=tz)
    start = local_now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(minutes=tz)
    registered_today = db.scalars(select(Trip).where(Trip.created_at >= start)).unique().all()
    gate_today = db.scalars(select(Trip).where(Trip.gate_in_at >= start)).unique().all()
    on_site = db.scalars(select(Trip).where(Trip.status.in_(["inside", "docking", "docked"]))
                         .order_by(Trip.gate_in_at)).unique().all()
    expected = db.scalars(select(Trip).where(Trip.status == "registered").order_by(Trip.expected_arrival)).unique().all()
    exited_today = [t for t in gate_today if t.gate_out_at]
    ds = [svc.durations(t, now) for t in gate_today]
    done = [svc.durations(t, now) for t in exited_today]
    overstay = int(s["overstay_minutes"])
    dock_over = int(s["dock_overstay_minutes"])
    busy = {t.dock_id: t for t in on_site if t.status == DOCKING}
    docks = []
    for d in db.scalars(select(Dock).where(Dock.active.is_(True)).order_by(Dock.code)).all():
        t = busy.get(d.id)
        mins = svc.minutes(t.dock_start_at, now) if t else None
        docks.append({"id": d.id, "code": d.code, "name": d.name,
                      "trip": {"id": t.id, "vehicle_no": t.vehicle_no, "transporter": t.transporter, "minutes": mins,
                               "since": t.dock_start_at.isoformat() + "Z"} if t else None,
                      "state": "free" if not t else ("late" if (mins or 0) > dock_over else "busy")})
    hourly = [0] * 24
    for t in gate_today:
        hourly[(t.gate_in_at + timedelta(minutes=tz)).hour] += 1
    # last 7 days trend
    trend = []
    for i in range(6, -1, -1):
        d0 = start - timedelta(days=i)
        d1 = d0 + timedelta(days=1)
        rows = db.scalars(select(Trip).where(Trip.gate_in_at >= d0, Trip.gate_in_at < d1)).unique().all()
        dd = [svc.durations(t, now) for t in rows if t.gate_out_at]
        trend.append({"date": (d0 + timedelta(minutes=tz)).strftime("%d %b"), "entries": len(rows),
                      "avg_turnaround": _avg([x["total_min"] for x in dd])})
    inside = []
    for t in on_site:
        o = trip_out(t)
        o["overstay"] = (o["total_min"] or 0) > overstay
        inside.append(o)
    return {
        "kpis": {
            "registered_today": len(registered_today), "gate_entries": len(gate_today),
            "on_site": len(on_site), "at_dock": len(busy), "waiting": sum(1 for t in on_site if t.status == "inside"),
            "ready_to_exit": sum(1 for t in on_site if t.status == "docked"), "exited": len(exited_today),
            "expected": len(expected), "avg_waiting": _avg([x["waiting_min"] for x in ds]),
            "avg_dock": _avg([x["dock_min"] for x in ds if x["dock_min"] is not None]),
            "avg_turnaround": _avg([x["total_min"] for x in done]),
            "overstay": sum(1 for x in inside if x["overstay"]),
        },
        "docks": docks, "inside": inside, "expected": [trip_out(t) for t in expected[:10]],
        "hourly": hourly, "trend": trend, "overstay_minutes": overstay, "server_time": now.isoformat() + "Z",
    }
