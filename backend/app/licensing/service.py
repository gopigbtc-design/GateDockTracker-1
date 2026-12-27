"""Glue between the license client and the web application (gating + background re-check)."""
from __future__ import annotations

import threading
import time

from .. import config
from .license_client import LicenseClient

_client: LicenseClient | None = None
_cache: tuple[float, dict] | None = None
_lock = threading.Lock()

# API prefixes that are business features (premium) and therefore need a valid license
BUSINESS_PREFIXES = ("/api/trips", "/api/scan", "/api/dashboard", "/api/reports", "/api/masters", "/api/users")
READ_ONLY_REASONS = ("expired", "check_required")


def client() -> LicenseClient:
    global _client
    if _client is None:
        _client = LicenseClient()
    return _client


def status(force: bool = False) -> dict:
    global _cache
    with _lock:
        if not force and _cache and time.time() - _cache[0] < 20:
            return _cache[1]
        st = client().status()
        _cache = (time.time(), st)
        return st


def invalidate() -> None:
    global _cache
    with _lock:
        _cache = None


def has_feature(feature: str = "") -> bool:
    return bool(status().get("licensed"))


def gate(path: str, method: str) -> tuple[bool, dict]:
    """Return (allowed, status) for a request."""
    if not path.startswith(BUSINESS_PREFIXES):
        return True, {}
    st = status()
    if st.get("licensed"):
        return True, st
    if st.get("reason") in READ_ONLY_REASONS and method in ("GET", "HEAD"):
        return True, st  # restricted / read-only mode after expiry; data is never deleted
    return False, st


def start_background_validation() -> None:
    def loop():
        while True:
            time.sleep(4 * 3600)
            try:
                client().validate_online(config.APP_VERSION)
                invalidate()
            except Exception:  # noqa: BLE001
                pass
    threading.Thread(target=loop, daemon=True, name="license-validate").start()
