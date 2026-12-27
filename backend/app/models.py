from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, Unicode, UnicodeText, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


ROLES = ("owner", "admin", "operator", "security", "dock", "viewer")

# trip statuses
REGISTERED = "registered"
INSIDE = "inside"
DOCKING = "docking"
DOCKED = "docked"          # docking completed, waiting to exit
EXITED = "exited"
CANCELLED = "cancelled"
EXPIRED = "expired"
ACTIVE_STATUSES = (REGISTERED, INSIDE, DOCKING, DOCKED)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(Unicode(60), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(Unicode(120))
    email: Mapped[str] = mapped_column(Unicode(160), default="")
    mobile: Mapped[str] = mapped_column(Unicode(30), default="")
    role: Mapped[str] = mapped_column(Unicode(20), index=True)
    password_hash: Mapped[str] = mapped_column(Unicode(200))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    token_version: Mapped[int] = mapped_column(Integer, default=0)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    default_dock_id: Mapped[int | None] = mapped_column(ForeignKey("docks.id", ondelete="SET NULL"), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Dock(Base):
    __tablename__ = "docks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(Unicode(20), unique=True)
    name: Mapped[str] = mapped_column(Unicode(80))
    location: Mapped[str] = mapped_column(Unicode(120), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Transporter(Base):
    __tablename__ = "transporters"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Unicode(120), unique=True)
    contact_person: Mapped[str] = mapped_column(Unicode(120), default="")
    phone: Mapped[str] = mapped_column(Unicode(30), default="")
    email: Mapped[str] = mapped_column(Unicode(160), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Trip(Base):
    """One registration of a third-party vehicle = one trip with one gate code."""
    __tablename__ = "trips"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ref_no: Mapped[str] = mapped_column(Unicode(20), unique=True)
    code: Mapped[str] = mapped_column(Unicode(4), index=True)
    active_code: Mapped[str | None] = mapped_column(Unicode(4), nullable=True)
    status: Mapped[str] = mapped_column(Unicode(20), index=True, default=REGISTERED)
    vehicle_no: Mapped[str] = mapped_column(Unicode(20), index=True)
    vehicle_type: Mapped[str] = mapped_column(Unicode(60), default="")
    transporter: Mapped[str] = mapped_column(Unicode(120), default="", index=True)
    driver_name: Mapped[str] = mapped_column(Unicode(120))
    driver_mobile: Mapped[str] = mapped_column(Unicode(30))
    driver_email: Mapped[str] = mapped_column(Unicode(160), default="")
    purpose: Mapped[str] = mapped_column(Unicode(30), default="Unloading")
    expected_arrival: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    valid_until: Mapped[datetime] = mapped_column(DateTime)
    po_ref: Mapped[str] = mapped_column(Unicode(60), default="")
    remarks: Mapped[str] = mapped_column(UnicodeText, default="")
    gps_url: Mapped[str] = mapped_column(Unicode(500), default="")
    notify_channels: Mapped[str] = mapped_column(Unicode(40), default="email")
    dock_id: Mapped[int | None] = mapped_column(ForeignKey("docks.id", ondelete="SET NULL"), nullable=True, index=True)
    gate_in_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    dock_start_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    dock_end_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    gate_out_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    gate_in_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    dock_start_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dock_end_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gate_out_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cancel_reason: Mapped[str] = mapped_column(Unicode(200), default="")
    created_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    dock: Mapped[Dock | None] = relationship(lazy="joined")
    events: Mapped[list["TripEvent"]] = relationship(back_populates="trip", order_by="TripEvent.id",
                                                     cascade="all, delete-orphan")

    __table_args__ = (
        Index("ux_trips_active_code", "active_code", unique=True,
              sqlite_where=text("active_code IS NOT NULL"), mssql_where=text("active_code IS NOT NULL")),
    )


class TripEvent(Base):
    __tablename__ = "trip_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id", ondelete="CASCADE"), index=True)
    event: Mapped[str] = mapped_column(Unicode(30))
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    user_name: Mapped[str] = mapped_column(Unicode(120), default="")
    source: Mapped[str] = mapped_column(Unicode(20), default="web")
    note: Mapped[str] = mapped_column(Unicode(300), default="")
    trip: Mapped[Trip] = relationship(back_populates="events")


class NotificationLog(Base):
    __tablename__ = "notification_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trip_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    channel: Mapped[str] = mapped_column(Unicode(20))
    recipient: Mapped[str] = mapped_column(Unicode(160))
    status: Mapped[str] = mapped_column(Unicode(20))
    detail: Mapped[str] = mapped_column(Unicode(400), default="")
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(Unicode(80), primary_key=True)
    value: Mapped[str] = mapped_column(UnicodeText, default="")


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    username: Mapped[str] = mapped_column(Unicode(60), default="")
    action: Mapped[str] = mapped_column(Unicode(60), index=True)
    target: Mapped[str] = mapped_column(Unicode(200), default="")
    detail: Mapped[str] = mapped_column(Unicode(500), default="")
    ip: Mapped[str] = mapped_column(Unicode(60), default="")


class SchemaVersion(Base):
    __tablename__ = "schema_version"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version: Mapped[int] = mapped_column(Integer)
    applied_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
