from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import VIEW, audit, require
from ..services import reports, settings_store

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _range(date_from: str, date_to: str, tz: int) -> tuple[datetime, datetime]:
    try:
        d0 = datetime.fromisoformat(date_from)
        d1 = datetime.fromisoformat(date_to) + timedelta(days=1)
    except ValueError:
        raise HTTPException(400, "Use dates in YYYY-MM-DD format.")
    if d1 <= d0:
        raise HTTPException(400, "'To' date must be on or after 'From' date.")
    if (d1 - d0).days > 370:
        raise HTTPException(400, "Choose a period of at most one year.")
    off = timedelta(minutes=tz)
    return d0 - off, d1 - off


@router.get("")
def list_reports(user: User = Depends(require(*VIEW))):
    return [{"kind": k, "title": v} for k, v in reports.REPORTS.items()]


@router.get("/{kind}")
def run(kind: str, date_from: str, date_to: str, tz: int = 330, transporter: str = "", dock_id: str = "",
        status: str = "", vehicle_no: str = "", user: User = Depends(require(*VIEW)), db: Session = Depends(get_db)):
    start, end = _range(date_from, date_to, tz)
    try:
        return reports.build(db, kind, start, end, {"transporter": transporter, "dock_id": dock_id, "status": status,
                                                    "vehicle_no": vehicle_no}, tz,
                             int(settings_store.get(db, "overstay_minutes")))
    except ValueError as e:
        raise HTTPException(404, str(e))


@router.get("/{kind}/export")
def export(kind: str, date_from: str, date_to: str, request: Request, fmt: str = "xlsx", tz: int = 330,
           transporter: str = "", dock_id: str = "", status: str = "", vehicle_no: str = "",
           user: User = Depends(require(*VIEW)), db: Session = Depends(get_db)):
    rep = run(kind, date_from, date_to, tz, transporter, dock_id, status, vehicle_no, user, db)
    name = f"{kind}_{date_from}_{date_to}"
    audit(db, request, user, "report_exported", kind, fmt)
    if fmt == "csv":
        return Response(reports.to_csv(rep), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})
    company = settings_store.get(db, "company_name")
    return Response(reports.to_xlsx(rep, company, f"{date_from} to {date_to}"),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}.xlsx"'})
