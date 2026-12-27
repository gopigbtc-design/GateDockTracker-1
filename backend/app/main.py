"""FastAPI application factory."""
from __future__ import annotations

import logging
import secrets
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from sqlalchemy import func, select

from . import config
from .db import init_engine, session_scope
from .licensing import service as lic
from .models import User
from .routers import auth, dashboard, license, masters, public, reports, scan, settings, trips, users
from .security import hash_password
from .services import metrics, settings_store, system
from .services import trips as trip_svc

log = logging.getLogger("gdt")


def bootstrap_owner() -> None:
    """Create the first owner account: from installer settings, else a random password written to a file."""
    with session_scope() as db:
        if db.scalar(select(func.count(User.id))):
            return
        cfg = config.load()
        boot = cfg.pop("bootstrap_owner", None)
        if boot and boot.get("username") and boot.get("password_enc"):
            username, pw, must = boot["username"], config.decrypt(boot["password_enc"]), False
        else:
            username, pw, must = "owner", "Own" + secrets.token_urlsafe(8) + "1", True
            p = config.data_dir() / "initial_owner_password.txt"
            p.write_text(f"Username: {username}\nPassword: {pw}\nChange it after the first sign-in, then delete this file.\n")
            config._restrict(p)
        db.add(User(username=username, full_name="Owner", role="owner", password_hash=hash_password(pw),
                    must_change_password=must))
        config.save(cfg)


def _housekeeping() -> None:
    last_backup_day = None
    while True:
        try:
            with session_scope() as db:
                trip_svc.expire_old(db)
                s = settings_store.all_settings(db)
            today = time.strftime("%Y-%m-%d")
            if s.get("backup_enabled") and last_backup_day != today and time.localtime().tm_hour >= 1:
                try:
                    system.sqlite_backup()
                    system.prune_backups(int(s.get("backup_keep") or 14))
                except RuntimeError:
                    pass
                last_backup_day = today
        except Exception as e:  # noqa: BLE001
            log.warning("housekeeping: %s", e)
        time.sleep(60)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_engine()
    system.migrate()
    bootstrap_owner()
    if not getattr(app.state, "testing", False):
        threading.Thread(target=_housekeeping, daemon=True, name="housekeeping").start()
        lic.start_background_validation()
    yield


def create_app(testing: bool = False) -> FastAPI:
    app = FastAPI(title=config.APP_NAME, version=config.APP_VERSION, lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url="/api/openapi.json" if testing else None)
    app.state.testing = testing

    @app.middleware("http")
    async def guard(request: Request, call_next):
        start = time.perf_counter()
        path = request.url.path
        if path.startswith("/api/"):
            allowed, st = lic.gate(path, request.method)
            if not allowed:
                resp = JSONResponse({"detail": st.get("message") or "License required", "license": st.get("reason")},
                                    status_code=402)
                return _secure(resp, path)
        response = await call_next(request)
        route = request.scope.get("route")
        if path.startswith("/api/"):
            metrics.record_request(request.method, getattr(route, "path", path), response.status_code,
                                   (time.perf_counter() - start) * 1000)
        return _secure(response, path)

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        msgs = []
        for e in exc.errors():
            field = ".".join(str(x) for x in e.get("loc", [])[1:]) or "input"
            msg = str(e.get("msg", "")).replace("Value error, ", "")
            msgs.append(f"{field.replace('_', ' ')}: {msg}")
        return JSONResponse({"detail": "; ".join(msgs)}, status_code=422)

    for r in (public, auth, users, masters, trips, scan, dashboard, reports, settings, license):
        app.include_router(r.router)

    web = config.resource_dir() / "web"
    if web.exists():
        index = web / "index.html"

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(404, "Not found")
            target = (web / full_path).resolve()
            if full_path and target.is_file() and web.resolve() in target.parents:
                headers = {}
                if full_path in ("sw.js", "manifest.webmanifest", "registerSW.js") or full_path.endswith(".html"):
                    headers["Cache-Control"] = "no-cache"
                elif full_path.startswith("assets/"):
                    headers["Cache-Control"] = "public, max-age=31536000, immutable"
                return FileResponse(target, headers=headers)
            return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return app


CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
       "connect-src 'self'; font-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


def _secure(resp: Response, path: str) -> Response:
    h = resp.headers
    h["X-Content-Type-Options"] = "nosniff"
    h["X-Frame-Options"] = "DENY"
    h["Referrer-Policy"] = "no-referrer"
    h["Permissions-Policy"] = "camera=(self), geolocation=(), microphone=()"
    if not path.startswith("/api/"):
        h["Content-Security-Policy"] = CSP
    else:
        h.setdefault("Cache-Control", "no-store")
    return resp
