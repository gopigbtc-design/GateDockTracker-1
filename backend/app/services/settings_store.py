"""Key/value application settings kept in the database (business settings).

Server settings that must be known before the database opens (port, https, db connection)
live in config.json instead.
"""
from __future__ import annotations

import json
import threading
from typing import Any

from sqlalchemy.orm import Session

from ..models import Setting

DEFAULTS: dict[str, Any] = {
    "company_name": "HL Mando Anand India Private Limited",
    "plant_name": "Main Plant",
    "pwa_install_enabled": True,
    "default_validity_hours": 24,
    "overstay_minutes": 120,
    "dock_overstay_minutes": 90,
    "session_timeout_minutes": 720,
    "password_min_length": 8,
    "lockout_attempts": 5,
    "lockout_minutes": 15,
    "vehicle_types": ["Truck - 6 wheeler", "Truck - 10 wheeler", "Truck - 12 wheeler", "Trailer", "Container",
                      "Mini truck / LCV", "Tempo", "Tanker"],
    "purposes": ["Unloading", "Loading", "Loading & Unloading", "Return / Rejection", "Other"],
    # notification gateways (all optional; the plant runs without internet)
    "email_enabled": False, "smtp_host": "", "smtp_port": 25, "smtp_tls": False, "smtp_user": "",
    "smtp_password_enc": "", "smtp_from": "gatepass@localhost",
    "message_template": "Dear {driver_name}, your gate pass for vehicle {vehicle_no} is ready. "
                        "Gate code: {code}. Valid till {valid_until}. Show the QR code at the security gate.",
    "backup_enabled": True, "backup_keep": 14,
}

_cache: dict[str, Any] | None = None
_lock = threading.Lock()


def all_settings(db: Session) -> dict[str, Any]:
    global _cache
    with _lock:
        if _cache is None:
            data = dict(DEFAULTS)
            for row in db.query(Setting).all():
                if row.key not in DEFAULTS:
                    continue
                try:
                    data[row.key] = json.loads(row.value)
                except ValueError:
                    data[row.key] = row.value
            _cache = data
        return dict(_cache)


def get(db: Session, key: str) -> Any:
    return all_settings(db).get(key, DEFAULTS.get(key))


def update(db: Session, values: dict[str, Any]) -> None:
    global _cache
    for k, v in values.items():
        if k not in DEFAULTS:
            continue
        row = db.get(Setting, k)
        enc = json.dumps(v)
        if row:
            row.value = enc
        else:
            db.add(Setting(key=k, value=enc))
    db.commit()
    with _lock:
        _cache = None


def invalidate() -> None:
    global _cache
    with _lock:
        _cache = None
