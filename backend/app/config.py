"""Application configuration stored as JSON in the data directory.

Windows: %PROGRAMDATA%\\GateDockTracker\\config.json
Linux/dev: $GDT_DATA_DIR or ~/.local/share/GateDockTracker
"""
from __future__ import annotations

import json
import os
import secrets
import sys
import threading
from pathlib import Path
from typing import Any

APP_NAME = "Gate & Dock Tracker"
APP_SLUG = "GateDockTracker"
APP_VERSION = "1.0.0"
DEFAULT_PORT = 8090

_lock = threading.RLock()


def data_dir() -> Path:
    env = os.environ.get("GDT_DATA_DIR")
    if env:
        p = Path(env)
    elif sys.platform == "win32":
        p = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / APP_SLUG
    else:
        p = Path.home() / ".local" / "share" / APP_SLUG
    p.mkdir(parents=True, exist_ok=True)
    return p


def resource_dir() -> Path:
    """Folder holding bundled read-only resources (web build, default logos)."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


DEFAULT_CONFIG: dict[str, Any] = {
    "port": DEFAULT_PORT,
    "host": "0.0.0.0",
    "https": False,
    "domain": "",             # e.g. gate.hlmando.local - used in links and the certificate
    "ssl_mode": "builtin",    # builtin (locally generated) | custom (uploaded company / CA certificate)
    "http_redirect_port": 0,  # e.g. 80: plain http:// requests are redirected to https://
    "proxy_mode": False,      # True when IIS (or another reverse proxy) publishes the app on 443
    "trusted_proxies": "127.0.0.1",  # proxy IPs whose X-Forwarded-* headers are trusted
    "db": {
        "type": "sqlite",  # sqlite | mssql
        "sqlite_path": "",  # empty = <data_dir>/gdt.db
        "mssql": {"server": "", "port": 1433, "database": "GateDock", "username": "", "password_enc": ""},
    },
}


def _path() -> Path:
    return data_dir() / "config.json"


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def load() -> dict[str, Any]:
    with _lock:
        p = _path()
        cfg = json.loads(json.dumps(DEFAULT_CONFIG))
        if p.exists():
            try:
                stored = json.loads(p.read_text(encoding="utf-8"))
                _deep_merge(cfg, stored)
            except (ValueError, OSError):
                pass
        return cfg


def save(cfg: dict[str, Any]) -> None:
    with _lock:
        _atomic_write(_path(), json.dumps(cfg, indent=2))


def _deep_merge(base: dict, extra: dict) -> None:
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _deep_merge(base[k], v)
        else:
            base[k] = v


def secret_file(name: str, nbytes: int = 48) -> bytes:
    """Return a persistent random secret stored in the data directory."""
    p = data_dir() / name
    with _lock:
        if not p.exists():
            _atomic_write(p, secrets.token_urlsafe(nbytes))
            _restrict(p)
        return p.read_text(encoding="utf-8").strip().encode()


def _restrict(p: Path) -> None:
    try:
        if sys.platform == "win32":
            import subprocess
            subprocess.run(["icacls", str(p), "/inheritance:r", "/grant:r", "*S-1-5-18:F", "*S-1-5-32-544:F"],
                           capture_output=True, check=False, creationflags=0x08000000)
        else:
            os.chmod(p, 0o600)
    except Exception:
        pass


# ---- symmetric encryption for stored secrets (DB / SMTP passwords) ----
def _fernet():
    from cryptography.fernet import Fernet
    import base64
    import hashlib
    key = base64.urlsafe_b64encode(hashlib.sha256(secret_file("enc.key")).digest())
    return Fernet(key)


def encrypt(text: str) -> str:
    if not text:
        return ""
    return _fernet().encrypt(text.encode()).decode()


def decrypt(token: str) -> str:
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except Exception:
        return ""
