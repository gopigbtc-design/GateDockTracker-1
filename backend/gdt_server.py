"""Entry point for GateDockTracker.exe

  GateDockTracker.exe                     run as Windows service (when started by the Service Control Manager)
                                          or as a console server when double-clicked
  GateDockTracker.exe run                 run the web server in the foreground
  GateDockTracker.exe configure ...       write configuration (used by the installer)
  GateDockTracker.exe service install|remove|start|stop|restart
  GateDockTracker.exe check-port 8090     exit code 0 if the port is free
  GateDockTracker.exe test-db ...         test a database connection (exit 0 = ok)
  GateDockTracker.exe reset-owner --username U --password P
  GateDockTracker.exe open                open the web application in the default browser
  GateDockTracker.exe version
"""
from __future__ import annotations

import argparse
import logging
import logging.handlers
import os
import socket
import sys
import webbrowser
import time

# make "app" importable both from source and when frozen
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import config  # noqa: E402


def setup_logging(name: str) -> None:
    logdir = config.data_dir() / "logs"
    logdir.mkdir(exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(logdir / f"{name}.log", maxBytes=5 * 1024 * 1024, backupCount=5,
                                                   encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    if sys.stdout and sys.stdout.isatty():
        root.addHandler(logging.StreamHandler())


def cmd_run(_args=None) -> int:
    import uvicorn

    from app.main import create_app
    from app.services import system

    setup_logging("server")
    cfg = config.load()
    ssl = {}
    if cfg.get("https") and not cfg.get("proxy_mode"):
        crt, key = system.active_cert_paths(cfg)
        ssl = {"ssl_certfile": str(crt), "ssl_keyfile": str(key)}
        if int(cfg.get("http_redirect_port") or 0):
            start_redirect(int(cfg["http_redirect_port"]), int(cfg["port"]), cfg.get("domain", ""))
    logging.getLogger("gdt").info("Starting on port %s (https=%s)", cfg["port"], cfg.get("https"))
    proxy = bool(cfg.get("proxy_mode"))
    if proxy:
        ssl = {}  # IIS terminates SSL; the app listens on plain HTTP behind it
    uvicorn.run(create_app(), host=cfg.get("host") or "0.0.0.0", port=int(cfg["port"]), log_config=None,
                access_log=False, proxy_headers=proxy,
                forwarded_allow_ips=(cfg.get("trusted_proxies") or "127.0.0.1") if proxy else "127.0.0.1",
                server_header=False, **ssl)
    return 0


def start_redirect(listen_port: int, https_port: int, domain: str) -> None:
    """Small listener that answers plain http:// requests with a redirect to https://."""
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Redirect(BaseHTTPRequestHandler):
        def _go(self):
            host = domain or (self.headers.get("Host") or "localhost").rsplit(":", 1)[0].strip("[]")
            port = "" if https_port == 443 else f":{https_port}"
            path = self.path if self.path.startswith("/") else "/"
            self.send_response(301)
            self.send_header("Location", f"https://{host}{port}{path}")
            self.send_header("Content-Length", "0")
            self.end_headers()

        do_GET = do_HEAD = do_POST = do_PUT = do_DELETE = _go

        def log_message(self, *args):  # keep logs quiet
            pass

    try:
        srv = ThreadingHTTPServer(("0.0.0.0", listen_port), Redirect)
    except OSError as e:
        logging.getLogger("gdt").warning("HTTP redirect port %s not available: %s", listen_port, e)
        return
    threading.Thread(target=srv.serve_forever, daemon=True, name="http-redirect").start()
    logging.getLogger("gdt").info("Redirecting http://*:%s to https port %s", listen_port, https_port)


def port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("0.0.0.0", port))
            return True
        except OSError:
            return False


def _dbcfg_from_args(a) -> dict:
    if a.db == "mssql":
        return {"type": "mssql", "sqlite_path": "", "mssql": {"server": a.mssql_server, "port": a.mssql_port,
                                                             "database": a.mssql_db, "username": a.mssql_user,
                                                             "password": a.mssql_password}}
    return {"type": "sqlite", "sqlite_path": a.sqlite_path or "", "mssql": {}}


def _merge_file(a) -> None:
    """Read options from a JSON file written by the installer (keeps passwords off the command line)."""
    if not getattr(a, "from_file", ""):
        return
    import json
    path = a.from_file
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    for k, v in data.items():
        k = k.replace("-", "_")
        if hasattr(a, k) and v not in (None, ""):
            setattr(a, k, int(v) if k in ("port", "mssql_port") else str(v))


def cmd_configure(a) -> int:
    _merge_file(a)
    cfg = config.load()
    if a.port:
        cfg["port"] = int(a.port)
    if a.https is not None:
        cfg["https"] = a.https == "1"
    if a.db:
        dbc = _dbcfg_from_args(a)
        if dbc["type"] == "mssql":
            m = dict(dbc["mssql"])
            m["password_enc"] = config.encrypt(m.pop("password", "") or "")
            dbc["mssql"] = m
        cfg["db"] = dbc
    if a.owner_user and a.owner_password:
        cfg["bootstrap_owner"] = {"username": a.owner_user, "password_enc": config.encrypt(a.owner_password)}
    config.save(cfg)
    if cfg.get("https"):
        from app.services import system
        system.ensure_certs()
    print("Configuration saved to", config.data_dir())
    return 0


def cmd_test_db(a) -> int:
    _merge_file(a)
    from app.services import system
    ok, msg = system.test_connection(_dbcfg_from_args(a))
    out = config.data_dir() / "last_db_test.txt"
    out.write_text(msg, encoding="utf-8")
    print(msg)
    return 0 if ok else 1


def cmd_reset_owner(a) -> int:
    from sqlalchemy import select

    from app.db import init_engine, session_scope
    from app.models import User
    from app.security import hash_password
    from app.services import system
    init_engine()
    system.migrate()
    with session_scope() as db:
        u = db.scalars(select(User).where(User.username == a.username)).first()
        if not u:
            u = User(username=a.username, full_name="Owner", role="owner", password_hash="")
            db.add(u)
        u.role, u.active, u.password_hash = "owner", True, hash_password(a.password)
        u.locked_until, u.failed_attempts, u.must_change_password = None, 0, True
        u.token_version = (u.token_version or 0) + 1
    print("Owner account reset:", a.username)
    return 0


def _listening(port: int, timeout: float = 1.0) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def _message(text: str, error: bool = True) -> None:
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, "Gate & Dock Tracker", 0x10 if error else 0x40)
            return
        except Exception:  # noqa: BLE001
            pass
    print(text)


def cmd_open(_a=None) -> int:
    """Desktop/start-menu shortcut: make sure the server is up, then open the browser."""
    try:
        cfg = config.load()
    except OSError:  # data folder readable by administrators only
        cfg = dict(config.DEFAULT_CONFIG)
    port = int(cfg["port"])
    if not _listening(port) and sys.platform == "win32":
        from winservice import service_command, service_state
        state = service_state()
        if state == "missing" and getattr(sys, "frozen", False):
            service_command("install")
        if service_state() != "running":
            service_command("start")
        for _ in range(30):
            if _listening(port):
                break
            time.sleep(1)
    if not _listening(port):
        logdir = config.data_dir() / "logs"
        _message(f"The Gate & Dock Tracker server is not running on port {port}.\n\n"
                 "Right-click the Gate & Dock Tracker shortcut and choose 'Run as administrator' to start it.\n\n"
                 f"If it still does not open, send the log files from:\n{logdir}")
        return 1
    webbrowser.open(f"{'https' if cfg.get('https') else 'http'}://localhost:{port}/")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        if sys.platform == "win32" and getattr(sys, "frozen", False):
            from winservice import dispatch_or_console
            return dispatch_or_console(cmd_run, setup_logging)
        return cmd_run()
    p = argparse.ArgumentParser(prog="GateDockTracker")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("run")
    sub.add_parser("version")
    sub.add_parser("open")
    wr = sub.add_parser("wait-ready")
    wr.add_argument("--seconds", type=int, default=60)
    cp = sub.add_parser("check-port")
    cp.add_argument("port", type=int)
    for name in ("configure", "test-db"):
        c = sub.add_parser(name)
        c.add_argument("--port", type=int)
        c.add_argument("--https", choices=["0", "1"])
        c.add_argument("--db", choices=["sqlite", "mssql"])
        c.add_argument("--sqlite-path", default="")
        c.add_argument("--mssql-server", default="")
        c.add_argument("--mssql-port", type=int, default=1433)
        c.add_argument("--mssql-db", default="")
        c.add_argument("--mssql-user", default="")
        c.add_argument("--mssql-password", default="")
        c.add_argument("--owner-user", default="")
        c.add_argument("--owner-password", default="")
        c.add_argument("--from-file", default="", help="JSON file with the same keys (deleted after reading)")
    ro = sub.add_parser("reset-owner")
    ro.add_argument("--username", required=True)
    ro.add_argument("--password", required=True)
    sv = sub.add_parser("service")
    sv.add_argument("action", choices=["install", "remove", "start", "stop", "restart"])
    a = p.parse_args(argv)
    if a.cmd == "run":
        return cmd_run()
    if a.cmd == "version":
        print(config.APP_VERSION)
        return 0
    if a.cmd == "open":
        return cmd_open()
    if a.cmd == "wait-ready":
        port = int(config.load()["port"])
        for _ in range(max(1, a.seconds)):
            if _listening(port):
                return 0
            time.sleep(1)
        return 1
    if a.cmd == "check-port":
        return 0 if port_free(a.port) else 1
    if a.cmd == "configure":
        return cmd_configure(a)
    if a.cmd == "test-db":
        return cmd_test_db(a)
    if a.cmd == "reset-owner":
        return cmd_reset_owner(a)
    if a.cmd == "service":
        from winservice import service_command
        return service_command(a.action)
    p.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
