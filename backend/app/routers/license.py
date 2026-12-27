from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import config
from ..db import get_db
from ..licensing import service as lic
from ..licensing.license_client import LicenseError, mask
from ..models import User
from ..security import ALL, OWNER, audit, require

router = APIRouter(prefix="/api/license", tags=["license"])


def _err(e: LicenseError):
    raise HTTPException(400, {"error": e.code, "message": str(e)})


@router.get("/status")
def status(user: User = Depends(require(*ALL))):
    st = lic.status(force=True)
    if user.role != "owner":
        return {k: st.get(k) for k in ("licensed", "reason", "message", "valid_until", "days_left", "expiry_warning", "model")}
    return st


class KeyIn(BaseModel):
    license_key: str = Field(min_length=5, max_length=60)


class OfflineIn(BaseModel):
    license_key: str = Field(min_length=5, max_length=60)
    activation_key: str = Field(min_length=10, max_length=300)


@router.post("/activate-online")
def activate_online(body: KeyIn, request: Request, user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    try:
        st = lic.client().activate_online(body.license_key, config.APP_VERSION)
    except LicenseError as e:
        audit(db, request, user, "license_activation_failed", mask(body.license_key), e.code)
        _err(e)
    lic.invalidate()
    audit(db, request, user, "license_activated", mask(body.license_key), "online")
    return st


@router.get("/request")
def request_code(user: User = Depends(require(*OWNER))):
    return lic.client().pending_request()


@router.post("/request/refresh")
def refresh_request(request: Request, user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    r = lic.client().refresh_request()
    audit(db, request, user, "license_request_refreshed")
    return r


@router.post("/activate-offline")
def activate_offline(body: OfflineIn, request: Request, user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    try:
        st = lic.client().activate_offline(body.license_key, body.activation_key)
    except LicenseError as e:
        audit(db, request, user, "license_activation_failed", mask(body.license_key), e.code)
        _err(e)
    lic.invalidate()
    audit(db, request, user, "license_activated", mask(body.license_key), "offline")
    return st


@router.post("/import")
async def import_file(request: Request, file: UploadFile = File(...), user: User = Depends(require(*OWNER)),
                      db: Session = Depends(get_db)):
    data = await file.read(64 * 1024)
    try:
        st = lic.client().import_license_file(data.decode("utf-8", "ignore"))
    except LicenseError as e:
        audit(db, request, user, "license_activation_failed", "file", e.code)
        _err(e)
    lic.invalidate()
    audit(db, request, user, "license_activated", "file", "offline")
    return st


@router.post("/check")
def check(request: Request, user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    try:
        st = lic.client().validate_online(config.APP_VERSION)
    except LicenseError as e:
        _err(e)
    lic.invalidate()
    return st


@router.post("/deactivate")
def deactivate(request: Request, user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    try:
        st = lic.client().deactivate(config.APP_VERSION)
    except LicenseError as e:
        _err(e)
    lic.invalidate()
    audit(db, request, user, "license_deactivated")
    return st
