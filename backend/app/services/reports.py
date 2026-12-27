"""Report queries and Excel/CSV export."""
from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import datetime, timedelta

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from ..models import Dock, Trip
from .trips import durations

REPORTS = {
    "turnaround": "Vehicle Turnaround Report",
    "dock_utilisation": "Dock Utilisation Report",
    "transporter": "Transporter Performance Report",
    "gate_register": "Gate Entry & Exit Register",
    "overstay": "Vehicles Inside / Overstay Report",
    "registrations": "Registrations & Pass Status Report",
}


def _fmt_dt(d: datetime | None, tz_offset_min: int) -> str:
    if not d:
        return ""
    return (d + timedelta(minutes=tz_offset_min)).strftime("%d-%m-%Y %H:%M")


def _avg(vals: list[int]) -> float | None:
    v = [x for x in vals if x is not None]
    return round(sum(v) / len(v), 1) if v else None


def _trips(db: Session, start: datetime, end: datetime, f: dict, by: str = "created") -> list[Trip]:
    col = Trip.gate_in_at if by == "gate" else Trip.created_at
    q = select(Trip).where(col >= start, col < end)
    if f.get("transporter"):
        q = q.where(Trip.transporter == f["transporter"])
    if f.get("dock_id"):
        q = q.where(Trip.dock_id == int(f["dock_id"]))
    if f.get("status"):
        q = q.where(Trip.status == f["status"])
    if f.get("vehicle_no"):
        q = q.where(Trip.vehicle_no.like(f"%{f['vehicle_no'].upper()}%"))
    return list(db.scalars(q.order_by(col)).unique().all())


def build(db: Session, kind: str, start: datetime, end: datetime, f: dict, tz: int, overstay_min: int = 120) -> dict:
    if kind not in REPORTS:
        raise ValueError("Unknown report")
    cols: list[str]
    rows: list[list] = []
    if kind == "turnaround":
        cols = ["Ref no", "Vehicle no", "Transporter", "Driver", "Purpose", "Dock", "Gate in", "Dock start",
                "Dock end", "Gate out", "Waiting (min)", "Dock (min)", "Post-dock (min)", "Total (min)", "Status"]
        for t in _trips(db, start, end, f, by="gate"):
            d = durations(t)
            rows.append([t.ref_no, t.vehicle_no, t.transporter, t.driver_name, t.purpose, t.dock.code if t.dock else "",
                         _fmt_dt(t.gate_in_at, tz), _fmt_dt(t.dock_start_at, tz), _fmt_dt(t.dock_end_at, tz),
                         _fmt_dt(t.gate_out_at, tz), d["waiting_min"], d["dock_min"], d["post_dock_min"],
                         d["total_min"], t.status])
    elif kind == "gate_register":
        cols = ["Ref no", "Vehicle no", "Vehicle type", "Transporter", "Driver", "Mobile", "Gate in", "Gate out",
                "Total (min)", "Status"]
        for t in _trips(db, start, end, f, by="gate"):
            rows.append([t.ref_no, t.vehicle_no, t.vehicle_type, t.transporter, t.driver_name, t.driver_mobile,
                         _fmt_dt(t.gate_in_at, tz), _fmt_dt(t.gate_out_at, tz), durations(t)["total_min"], t.status])
    elif kind == "registrations":
        cols = ["Ref no", "Registered", "Vehicle no", "Transporter", "Driver", "Mobile", "Purpose", "PO ref",
                "Valid until", "Gate code", "Status"]
        for t in _trips(db, start, end, f, by="created"):
            rows.append([t.ref_no, _fmt_dt(t.created_at, tz), t.vehicle_no, t.transporter, t.driver_name,
                         t.driver_mobile, t.purpose, t.po_ref, _fmt_dt(t.valid_until, tz), t.code, t.status])
    elif kind == "dock_utilisation":
        cols = ["Dock", "Name", "Trips", "Total dock time (min)", "Avg dock time (min)", "Max dock time (min)",
                "Utilisation %"]
        period_min = max(1, int((end - start).total_seconds() // 60))
        stats: dict = defaultdict(list)
        for t in _trips(db, start, end, f, by="gate"):
            if t.dock_id:
                stats[t.dock_id].append(durations(t)["dock_min"])
        for dock in db.scalars(select(Dock).order_by(Dock.code)).all():
            vals = [v for v in stats.get(dock.id, []) if v is not None]
            tot = sum(vals)
            rows.append([dock.code, dock.name, len(vals), tot, _avg(vals), max(vals) if vals else None,
                         round(tot / period_min * 100, 1)])
    elif kind == "transporter":
        cols = ["Transporter", "Trips", "Completed", "Avg waiting (min)", "Avg dock (min)", "Avg turnaround (min)",
                "Max turnaround (min)"]
        g: dict = defaultdict(list)
        for t in _trips(db, start, end, f, by="gate"):
            g[t.transporter or "(not set)"].append(t)
        for name, ts in sorted(g.items()):
            ds = [durations(t) for t in ts]
            done = [t for t in ts if t.gate_out_at]
            tot = [d["total_min"] for t, d in zip(ts, ds) if t.gate_out_at]
            rows.append([name, len(ts), len(done), _avg([d["waiting_min"] for d in ds]), _avg([d["dock_min"] for d in ds]),
                         _avg(tot), max(tot) if tot else None])
    elif kind == "overstay":
        cols = ["Ref no", "Vehicle no", "Transporter", "Driver", "Mobile", "Status", "Dock", "Gate in",
                "Inside for (min)", "Overstay"]
        q = select(Trip).where(Trip.status.in_(["inside", "docking", "docked"])).order_by(Trip.gate_in_at)
        for t in db.scalars(q).unique().all():
            d = durations(t)
            rows.append([t.ref_no, t.vehicle_no, t.transporter, t.driver_name, t.driver_mobile, t.status,
                         t.dock.code if t.dock else "", _fmt_dt(t.gate_in_at, tz), d["total_min"],
                         "YES" if (d["total_min"] or 0) > overstay_min else ""])
    summary = {"rows": len(rows)}
    return {"kind": kind, "title": REPORTS[kind], "columns": cols, "rows": rows, "summary": summary}


def to_csv(rep: dict) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(rep["columns"])
    for r in rep["rows"]:
        w.writerow(["" if v is None else v for v in r])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def to_xlsx(rep: dict, company: str, period: str) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = rep["title"][:31]
    ws["A1"] = rep["title"]
    ws["A1"].font = Font(bold=True, size=14, color="2C2F8C")
    ws["A2"] = f"{company}  |  {period}"
    ws["A2"].font = Font(color="666666")
    hdr_fill = PatternFill("solid", fgColor="2C2F8C")
    for i, c in enumerate(rep["columns"], 1):
        cell = ws.cell(row=4, column=i, value=c)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = hdr_fill
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    for r_i, row in enumerate(rep["rows"], 5):
        for c_i, v in enumerate(row, 1):
            ws.cell(row=r_i, column=c_i, value=v)
    for i, c in enumerate(rep["columns"], 1):
        width = max([len(str(c))] + [len(str(r[i - 1] or "")) for r in rep["rows"][:500]]) + 2
        ws.column_dimensions[get_column_letter(i)].width = min(40, max(10, width))
    ws.freeze_panes = "A5"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
