"""Gate pass delivery by e-mail through the plant's internal mail server (SMTP).

The gate pass can always be printed or shown on screen as well. Delivery results are written to
notification_log; failures never block registration. (WhatsApp / SMS gateways can be added later as
extra channels in this module once their APIs are available.)
"""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage

from .. import config
from ..db import session_scope
from ..models import NotificationLog, Trip
from . import settings_store
from .trips import qr_png

CHANNELS = ("email",)


def _fmt(tpl: str, t: Trip, s: dict) -> str:
    vals = {
        "driver_name": t.driver_name, "vehicle_no": t.vehicle_no, "code": t.code, "ref_no": t.ref_no,
        "valid_until": t.valid_until.strftime("%d %b %Y %H:%M") + " UTC" if t.valid_until else "",
        "valid_date": t.valid_until.strftime("%d-%b-%Y") if t.valid_until else "",
        "company": s.get("company_name", ""), "plant": s.get("plant_name", ""), "purpose": t.purpose,
        "transporter": t.transporter,
    }
    try:
        return tpl.format(**vals)
    except (KeyError, IndexError, ValueError):
        return tpl


def _log(trip_id: int | None, channel: str, recipient: str, ok: bool, detail: str) -> None:
    with session_scope() as db:
        db.add(NotificationLog(trip_id=trip_id, channel=channel, recipient=recipient[:160],
                               status="sent" if ok else "failed", detail=detail[:400]))


def send_email(s: dict, to: str, subject: str, text: str, qr: bytes | None) -> str:
    msg = EmailMessage()
    msg["From"] = s.get("smtp_from") or "gatepass@localhost"
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    if qr:
        msg.add_attachment(qr, maintype="image", subtype="png", filename="gate-pass-qr.png")
    host, port = s.get("smtp_host"), int(s.get("smtp_port") or 25)
    with smtplib.SMTP(host, port, timeout=15) as smtp:
        if s.get("smtp_tls"):
            smtp.starttls(context=ssl.create_default_context())
        if s.get("smtp_user"):
            smtp.login(s["smtp_user"], config.decrypt(s.get("smtp_password_enc", "")))
        smtp.send_message(msg)
    return "sent"


def send_gate_pass(trip_id: int) -> None:
    with session_scope() as db:
        t = db.get(Trip, trip_id)
        if not t:
            return
        s = settings_store.all_settings(db)
        db.expunge(t)
    if "email" not in (t.notify_channels or "").split(",") or not t.driver_email:
        return
    if not (s.get("email_enabled") and s.get("smtp_host")):
        _log(t.id, "email", t.driver_email, False, "Email (SMTP) is not configured in Settings > Notifications")
        return
    try:
        text = _fmt(s.get("message_template", ""), t, s)
        send_email(s, t.driver_email, f"Gate Entry Pass - {t.vehicle_no}", text, qr_png(t.code))
        _log(t.id, "email", t.driver_email, True, "sent")
    except Exception as e:  # noqa: BLE001
        _log(t.id, "email", t.driver_email, False, str(e))


def test_channel(s: dict, channel: str, to: str) -> str:
    if channel != "email":
        raise ValueError("Unknown channel")
    return send_email(s, to, "Gate & Dock Tracker test", "Test message from Gate & Dock Tracker.", None)
