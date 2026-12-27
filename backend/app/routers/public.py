from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from .. import config
from ..db import get_db
from ..licensing import service as lic
from ..services import settings_store, system

router = APIRouter(tags=["public"])

LOGOS = {"client": "client_logo", "isens": "isens_logo", "isens-white": "isens_logo_white", "icon": "app_icon"}


def logo_path(kind: str) -> Path | None:
    base = LOGOS.get(kind)
    if not base:
        return None
    if kind != "client":  # application (iSENS) logos are fixed
        p = config.resource_dir() / "assets" / f"{base}.png"
        return p if p.exists() else None
    custom = config.data_dir() / "branding"
    for ext in ("png", "jpg", "webp"):
        p = custom / f"{base}.{ext}"
        if p.exists():
            return p
    p = config.resource_dir() / "assets" / f"{base}.png"
    return p if p.exists() else None


def logo_version(kind: str) -> int:
    p = logo_path(kind)
    return int(p.stat().st_mtime) if p else 0


@router.get("/api/health")
def health():
    return {"ok": True, "version": config.APP_VERSION}


@router.get("/api/public/config")
def public_config(db: Session = Depends(get_db)):
    s = settings_store.all_settings(db)
    st = lic.status()
    cfg = config.load()
    return {
        "app_name": config.APP_NAME, "version": config.APP_VERSION,
        "company_name": s["company_name"], "plant_name": s["plant_name"],
        "pwa_install_enabled": bool(s["pwa_install_enabled"]), "https": cfg["https"],
        "license": {"licensed": st.get("licensed", False), "reason": st.get("reason"), "message": st.get("message"),
                    "days_left": st.get("days_left"), "valid_until": st.get("valid_until"),
                    "expiry_warning": st.get("expiry_warning", False)},
        "logos": {k: f"/api/public/logo/{k}?v={logo_version(k)}" for k in LOGOS},
    }


@router.get("/api/public/logo/{kind}")
def logo(kind: str):
    p = logo_path(kind)
    if not p:
        raise HTTPException(404, "Not found")
    return FileResponse(p, headers={"Cache-Control": "public, max-age=86400"})


@router.get("/api/public/ca.crt")
def ca_cert():
    ca, _, _ = system.cert_paths()
    if not ca.exists():
        raise HTTPException(404, "HTTPS is not set up on this server.")
    return Response(ca.read_bytes(), media_type="application/x-x509-ca-cert",
                    headers={"Content-Disposition": 'attachment; filename="GateDockTracker-RootCA.crt"'})
