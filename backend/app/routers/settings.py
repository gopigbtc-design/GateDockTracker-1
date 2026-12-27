from __future__ import annotations

import io
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..db import engine, get_db, make_engine
from ..models import AuditLog, NotificationLog, User
from ..security import MANAGE, OWNER, audit, require, verify_password
from ..services import analytics, notify, settings_store, system

router = APIRouter(tags=["settings"])

SECRET_KEYS = {"smtp_password": "smtp_password_enc"}


# ---------------- business settings ----------------
@router.get("/api/settings/app")
def get_app_settings(user: User = Depends(require(*MANAGE)), db: Session = Depends(get_db)):
    s = settings_store.all_settings(db)
    for enc in SECRET_KEYS.values():
        s[enc.replace("_enc", "_set")] = bool(s.pop(enc, ""))
    return s


@router.put("/api/settings/app")
def put_app_settings(body: dict, request: Request, user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    values = {}
    for k, v in body.items():
        if k in SECRET_KEYS:
            if v:  # empty = keep existing
                values[SECRET_KEYS[k]] = config.encrypt(str(v))
        elif k in settings_store.DEFAULTS and not k.endswith("_enc"):
            default = settings_store.DEFAULTS[k]
            if isinstance(default, bool):
                v = bool(v)
            elif isinstance(default, int):
                try:
                    v = int(v)
                except (TypeError, ValueError):
                    raise HTTPException(400, f"{k} must be a number")
                if v < 0:
                    raise HTTPException(400, f"{k} must be positive")
            elif isinstance(default, list):
                if not isinstance(v, list):
                    raise HTTPException(400, f"{k} must be a list")
                v = [str(x).strip()[:60] for x in v if str(x).strip()][:50]
            else:
                v = str(v)[:2000]
            values[k] = v
    if "password_min_length" in values and not 6 <= values["password_min_length"] <= 64:
        raise HTTPException(400, "Password minimum length must be between 6 and 64.")
    if "session_timeout_minutes" in values and not 5 <= values["session_timeout_minutes"] <= 7 * 24 * 60:
        raise HTTPException(400, "Session timeout must be between 5 minutes and 7 days.")
    settings_store.update(db, values)
    audit(db, request, user, "settings_updated", ",".join(sorted(values))[:200])
    return get_app_settings(user, db)


class TestNotify(BaseModel):
    channel: str = Field(pattern="^email$")
    to: str = Field(min_length=3, max_length=160)


@router.post("/api/settings/notifications/test")
def test_notification(body: TestNotify, user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    try:
        res = notify.test_channel(settings_store.all_settings(db), body.channel, body.to)
        return {"ok": True, "message": f"Test sent ({res})."}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "message": f"Failed: {e}"}


@router.get("/api/settings/notifications/log")
def notification_log(user: User = Depends(require(*MANAGE)), db: Session = Depends(get_db)):
    rows = db.scalars(select(NotificationLog).order_by(NotificationLog.id.desc()).limit(200)).all()
    return [{"at": r.at.isoformat() + "Z", "channel": r.channel, "recipient": r.recipient, "status": r.status,
             "detail": r.detail, "trip_id": r.trip_id} for r in rows]


@router.post("/api/settings/logo/{kind}")
async def upload_logo(kind: str, request: Request, file: UploadFile = File(...), user: User = Depends(require(*OWNER)),
                      db: Session = Depends(get_db)):
    from .public import LOGOS
    if kind != "client":
        raise HTTPException(403, "Only the client logo can be changed.")
    data = await file.read(2 * 1024 * 1024 + 1)
    if len(data) > 2 * 1024 * 1024:
        raise HTTPException(400, "Image must be smaller than 2 MB.")
    try:
        img = Image.open(io.BytesIO(data))
        img.verify()
        img = Image.open(io.BytesIO(data)).convert("RGBA")
    except Exception:  # noqa: BLE001
        raise HTTPException(400, "Upload a PNG, JPG or WEBP image.")
    img.thumbnail((1024, 1024))
    d = config.data_dir() / "branding"
    d.mkdir(exist_ok=True)
    for ext in ("png", "jpg", "webp"):
        (d / f"{LOGOS[kind]}.{ext}").unlink(missing_ok=True)
    img.save(d / f"{LOGOS[kind]}.png")
    audit(db, request, user, "logo_uploaded", kind)
    return {"ok": True}


@router.delete("/api/settings/logo/{kind}")
def reset_logo(kind: str, request: Request, user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    from .public import LOGOS
    if kind != "client":
        raise HTTPException(403, "Only the client logo can be changed.")
    for ext in ("png", "jpg", "webp"):
        (config.data_dir() / "branding" / f"{LOGOS[kind]}.{ext}").unlink(missing_ok=True)
    audit(db, request, user, "logo_reset", kind)
    return {"ok": True}


# ---------------- server: port, domain, HTTPS / SSL ----------------
class ServerIn(BaseModel):
    port: int = Field(ge=1, le=65535)
    https: bool = False
    domain: str = Field(default="", max_length=253)
    ssl_mode: str = Field(default="builtin", pattern="^(builtin|custom)$")
    http_redirect_port: int = Field(default=0, ge=0, le=65535)
    extra_names: list[str] = Field(default_factory=list)
    proxy_mode: bool = False
    trusted_proxies: str = Field(default="127.0.0.1", max_length=300)
    host: str = Field(default="0.0.0.0", max_length=45)


def _port_free(port: int, host: str = "0.0.0.0") -> bool:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def public_url(cfg: dict, host: str | None = None) -> str:
    if cfg.get("proxy_mode") and cfg.get("domain"):
        return f"https://{cfg['domain']}/"
    scheme = "https" if cfg.get("https") else "http"
    h = cfg.get("domain") or host or "localhost"
    default = 443 if scheme == "https" else 80
    return f"{scheme}://{h}{'' if int(cfg['port']) == default else ':' + str(cfg['port'])}/"


@router.get("/api/settings/server")
def get_server(request: Request, user: User = Depends(require(*OWNER))):
    cfg = config.load()
    names, ips = system.local_names()
    return {"port": cfg["port"], "https": cfg["https"], "domain": cfg.get("domain", ""),
            "ssl_mode": cfg.get("ssl_mode", "builtin"), "http_redirect_port": cfg.get("http_redirect_port", 0),
            "host_names": names, "ips": ips, "url": public_url(cfg, request.url.hostname),
            "cert": system.cert_info(), "custom_cert": system.describe_cert(system.custom_cert_paths()[0], cfg.get("domain", "")),
            "active_cert": system.active_cert_info(cfg) if cfg["https"] and not cfg.get("proxy_mode") else None,
            "proxy_mode": bool(cfg.get("proxy_mode")), "trusted_proxies": cfg.get("trusted_proxies", "127.0.0.1"),
            "host": cfg.get("host") or "0.0.0.0", "client_ip": request.client.host if request.client else ""}


@router.put("/api/settings/server")
def put_server(body: ServerIn, request: Request, user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    cfg = config.load()
    domain = body.domain.strip().lower().rstrip(".")
    if domain.startswith(("http://", "https://")) or "/" in domain:
        raise HTTPException(400, "Enter only the domain name, e.g. gate.hlmando.local (without http:// or a path).")
    if domain and not system.valid_domain(domain):
        raise HTTPException(400, "The domain name is not valid.")
    host = (body.host or "0.0.0.0").strip()
    if host not in ("0.0.0.0", "127.0.0.1") and host not in system.local_names()[1]:
        raise HTTPException(400, f"{host} is not an IP address of this server.")
    proxies = ",".join(x.strip() for x in body.trusted_proxies.replace(";", ",").split(",") if x.strip()) or "127.0.0.1"
    if body.proxy_mode:
        for ip in proxies.split(","):
            if not system._is_ip(ip):
                raise HTTPException(400, f"Trusted proxy '{ip}' must be an IP address.")
        if not domain:
            raise HTTPException(400, "Enter the domain name that IIS publishes, e.g. gate.hlmando.local.")
    if (body.port != cfg["port"] or host != (cfg.get("host") or "0.0.0.0")) and not _port_free(body.port, host):
        raise HTTPException(400, f"Port {body.port} is already in use on this server.")
    https = body.https and not body.proxy_mode
    redirect = body.http_redirect_port if https else 0
    if redirect:
        if redirect == body.port:
            raise HTTPException(400, "The HTTP redirect port must be different from the main port.")
        if redirect != cfg.get("http_redirect_port") and not _port_free(redirect):
            raise HTTPException(400, f"Port {redirect} is already in use on this server.")
    if https and body.ssl_mode == "custom":
        crt, key = system.custom_cert_paths()
        if not (crt.exists() and key.exists()):
            raise HTTPException(400, "Upload your SSL certificate first, or choose the built-in certificate.")
    if https and body.ssl_mode == "builtin":
        extra = [n.strip() for n in body.extra_names if n.strip()] + ([domain] if domain else [])
        force = bool(extra) and not all(system.name_matches(system.cert_info().get("names", []), n) for n in extra)
        system.ensure_certs(extra, force=force)
    cfg.update({"port": body.port, "https": https, "domain": domain, "ssl_mode": body.ssl_mode,
                "http_redirect_port": redirect, "proxy_mode": body.proxy_mode, "trusted_proxies": proxies, "host": host})
    config.save(cfg)
    audit(db, request, user, "server_settings",
          f"port={body.port} https={https} domain={domain} ssl={body.ssl_mode} redirect={redirect} "
          f"proxy={body.proxy_mode} host={host}")
    warn = None
    if https and domain:
        info = system.active_cert_info(cfg)
        if info.get("exists") and info.get("domain_ok") is False:
            warn = f"The certificate does not cover {domain}. Browsers will show a warning."
    return {"ok": True, "restart_required": True, "new_url": public_url(cfg, request.url.hostname), "warning": warn}


@router.get("/api/settings/server/iis-web-config")
def iis_web_config(user: User = Depends(require(*OWNER))):
    """web.config for an IIS site that publishes this application (URL Rewrite + ARR)."""
    cfg = config.load()
    host = cfg.get("host") or "0.0.0.0"
    target = "127.0.0.1" if host in ("0.0.0.0", "127.0.0.1") else host
    scheme = "https" if cfg.get("https") and not cfg.get("proxy_mode") else "http"
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- IIS site for Gate & Dock Tracker ({cfg.get('domain') or 'your domain'})
     Needs: IIS URL Rewrite 2.1 + Application Request Routing 3.0 (ARR > Server Proxy Settings > Enable proxy).
     Allow server variables HTTP_X_FORWARDED_PROTO and HTTP_X_FORWARDED_HOST in URL Rewrite (View Server Variables). -->
<configuration>
  <system.webServer>
    <rewrite>
      <rules>
        <rule name="GateDockTracker" stopProcessing="true">
          <match url="(.*)" />
          <serverVariables>
            <set name="HTTP_X_FORWARDED_PROTO" value="https" />
            <set name="HTTP_X_FORWARDED_HOST" value="{{HTTP_HOST}}" />
          </serverVariables>
          <action type="Rewrite" url="{scheme}://{target}:{cfg['port']}/{{R:1}}" appendQueryString="true" />
        </rule>
      </rules>
    </rewrite>
    <security>
      <requestFiltering>
        <!-- allow backup restore / certificate uploads up to 200 MB -->
        <requestLimits maxAllowedContentLength="209715200" />
      </requestFiltering>
    </security>
    <httpProtocol>
      <customHeaders>
        <add name="Strict-Transport-Security" value="max-age=31536000" />
      </customHeaders>
    </httpProtocol>
  </system.webServer>
</configuration>
"""
    from fastapi.responses import Response
    return Response(xml, media_type="application/xml",
                    headers={"Content-Disposition": 'attachment; filename="web.config"'})


@router.post("/api/settings/server/certificate")
async def upload_certificate(request: Request, certificate: UploadFile = File(...), private_key: UploadFile | None = File(None),
                             password: str = Form(""), user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    cert_data = await certificate.read(1024 * 1024 + 1)
    key_data = await private_key.read(1024 * 1024 + 1) if private_key else None
    if len(cert_data) > 1024 * 1024 or (key_data and len(key_data) > 1024 * 1024):
        raise HTTPException(400, "Certificate files must be smaller than 1 MB.")
    try:
        info = system.install_custom_cert(cert_data, key_data or None, password, config.load().get("domain", ""))
    except ValueError as e:
        raise HTTPException(400, str(e))
    audit(db, request, user, "certificate_uploaded", info.get("subject", "")[:200], info.get("valid_until", ""))
    return info


@router.delete("/api/settings/server/certificate")
def delete_certificate(request: Request, user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    cfg = config.load()
    if cfg.get("https") and cfg.get("ssl_mode") == "custom":
        cfg["ssl_mode"] = "builtin"
        config.save(cfg)
    system.remove_custom_cert()
    audit(db, request, user, "certificate_removed")
    return {"ok": True, "restart_required": bool(cfg.get("https"))}


@router.post("/api/settings/server/regenerate-cert")
def regen_cert(body: ServerIn, request: Request, user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    domain = config.load().get("domain", "")
    system.ensure_certs([n for n in body.extra_names if n.strip()] + ([domain] if domain else []), force=True)
    audit(db, request, user, "certificate_regenerated")
    return system.cert_info()


# ---------------- database ----------------
class DbIn(BaseModel):
    type: str = Field(pattern="^(sqlite|mssql)$")
    sqlite_path: str = ""
    server: str = ""
    port: int = 1433
    database: str = ""
    username: str = ""
    password: str = ""
    copy_data: bool = False
    confirm_password: str = ""


def _dbcfg(body: DbIn, current: dict) -> dict:
    if body.type == "sqlite":
        return {"type": "sqlite", "sqlite_path": body.sqlite_path.strip(), "mssql": current.get("mssql", {})}
    if not body.server or not body.database or not body.username:
        raise HTTPException(400, "Server, database and username are required for SQL Server.")
    pwd = body.password or config.decrypt(current.get("mssql", {}).get("password_enc", ""))
    return {"type": "mssql", "sqlite_path": current.get("sqlite_path", ""),
            "mssql": {"server": body.server.strip(), "port": body.port, "database": body.database.strip(),
                      "username": body.username.strip(), "password": pwd}}


@router.get("/api/settings/database")
def get_db_settings(user: User = Depends(require(*OWNER))):
    cfg = config.load()["db"]
    m = dict(cfg.get("mssql", {}))
    m["password_set"] = bool(m.pop("password_enc", ""))
    return {"type": cfg["type"], "active_type": engine().dialect.name.replace("mssql", "mssql"),
            "sqlite_path": cfg.get("sqlite_path") or str(config.data_dir() / "gdt.db"), "mssql": m}


@router.post("/api/settings/database/test")
def test_db(body: DbIn, user: User = Depends(require(*OWNER))):
    ok, msg = system.test_connection(_dbcfg(body, config.load()["db"]))
    return {"ok": ok, "message": msg}


@router.post("/api/settings/database/apply")
def apply_db(body: DbIn, request: Request, user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    if not verify_password(body.confirm_password, user.password_hash):
        raise HTTPException(400, "Enter your owner password to confirm.")
    cfg = config.load()
    new = _dbcfg(body, cfg["db"])
    ok, msg = system.test_connection(new)
    if not ok:
        raise HTTPException(400, msg)
    counts = {}
    dst = make_engine(new, instrument=False)
    try:
        if body.copy_data:
            counts = system.copy_data(engine(), dst)
        else:
            # empty target: copy users, masters and settings so the owner can still sign in
            counts = system.copy_users_and_settings(engine(), dst)
    finally:
        dst.dispose()
    stored = dict(new)
    if new["type"] == "mssql":
        m = dict(new["mssql"])
        m["password_enc"] = config.encrypt(m.pop("password", ""))
        stored["mssql"] = m
    cfg["db"] = stored
    config.save(cfg)
    audit(db, request, user, "database_switched", new["type"], str(counts)[:400])
    system.request_restart()
    return {"ok": True, "copied": counts, "message": "Database settings saved. The server is restarting."}


# ---------------- backups ----------------
@router.get("/api/settings/backups")
def backups(user: User = Depends(require(*OWNER))):
    return {"db_type": engine().dialect.name, "items": system.list_backups()}


@router.post("/api/settings/backups")
def make_backup(request: Request, user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    try:
        p = system.sqlite_backup()
    except RuntimeError as e:
        raise HTTPException(400, str(e))
    audit(db, request, user, "backup_created", p.name)
    return {"name": p.name}


@router.get("/api/settings/backups/{name}")
def download_backup(name: str, user: User = Depends(require(*OWNER))):
    p = system.backup_dir() / Path(name).name
    if not p.exists() or not p.name.startswith("gdt-"):
        raise HTTPException(404, "Backup not found")
    return FileResponse(p, filename=p.name, media_type="application/octet-stream")


@router.post("/api/settings/backups/restore")
async def restore(request: Request, file: UploadFile = File(...), confirm_password: str = "",
                  user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    form = await request.form()
    pw = confirm_password or str(form.get("confirm_password") or "")
    if not verify_password(pw, user.password_hash):
        raise HTTPException(400, "Enter your owner password to confirm.")
    if engine().dialect.name != "sqlite":
        raise HTTPException(400, "Restore is available for SQLite only.")
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as tmp:
        while chunk := await file.read(1024 * 1024):
            tmp.write(chunk)
        tmp_path = Path(tmp.name)
    audit(db, request, user, "backup_restored", file.filename or "")
    db.close()
    try:
        system.restore_sqlite(tmp_path)
    except ValueError as e:
        raise HTTPException(400, str(e))
    finally:
        tmp_path.unlink(missing_ok=True)
    system.request_restart()
    return {"ok": True, "message": "Backup restored. The server is restarting."}


# ---------------- system / analytics ----------------
@router.get("/api/system/server")
def server_analytics(user: User = Depends(require(*OWNER))):
    return analytics.server_stats()


@router.get("/api/system/database")
def db_analytics(user: User = Depends(require(*OWNER))):
    return analytics.db_stats()


@router.post("/api/system/database/optimise")
def optimise(request: Request, user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    db.close()
    msg = analytics.optimise()
    return {"ok": True, "message": msg}


@router.post("/api/system/restart")
def restart(request: Request, user: User = Depends(require(*OWNER)), db: Session = Depends(get_db)):
    audit(db, request, user, "server_restart")
    system.request_restart()
    return {"ok": True, "message": "The server is restarting. This page will reconnect automatically."}


@router.get("/api/system/audit")
def audit_log(user: User = Depends(require(*MANAGE)), db: Session = Depends(get_db), q: str = "", limit: int = 300):
    stmt = select(AuditLog).order_by(AuditLog.id.desc())
    if q:
        stmt = stmt.where((AuditLog.action.ilike(f"%{q}%")) | (AuditLog.username.ilike(f"%{q}%")) |
                          (AuditLog.target.ilike(f"%{q}%")))
    rows = db.scalars(stmt.limit(min(limit, 1000))).all()
    return [{"at": r.at.isoformat() + "Z", "user": r.username, "action": r.action, "target": r.target,
             "detail": r.detail, "ip": r.ip} for r in rows]


@router.get("/api/system/about")
def about(user: User = Depends(require(*MANAGE))):
    return {"app": config.APP_NAME, "version": config.APP_VERSION, "data_dir": str(config.data_dir()),
            "db": engine().dialect.name}
