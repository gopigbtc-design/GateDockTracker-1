"""License client: a Python port of the licensing specification.

Implements code formats (section 4), online activation/validation (5), offline activation (6),
license-file import (7), local storage + tamper/rollback protection (8), renewal/expiry (9) and
standalone feature gating (11). Contains only the PUBLIC key - it cannot create license or activation keys.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from . import license_config as C

ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_IDX = {c: i for i, c in enumerate(ALPHABET)}
EPOCH = date(2020, 1, 1)
EDITIONS = {1: "essential", 2: "standard", 3: "professional", 4: "standalone"}
TIERED = ("essential", "standard", "professional")
PLATFORM_CODE = {"win32": 1, "linux": 2, "darwin": 3}
WRONG_EDITION_MSG = "This license is not for this application."
OFFLINE_MISMATCH_MSG = "This activation key does not match this license key and activation code."
ROLLBACK_MSG = "The system clock appears to have been set back"
SERVER_ERRORS_CLEAR = ("license_revoked", "license_suspended", "license_expired", "not_activated")


class LicenseError(Exception):
    def __init__(self, message: str, code: str = "error"):
        super().__init__(message)
        self.code = code


# ---------------------------------------------------------------- base32 (Crockford)
def normalise(s: str) -> str:
    s = (s or "").upper()
    s = re.sub(r"[^A-Z0-9]", "", s)
    return s.replace("O", "0").replace("I", "1").replace("L", "1")


def b32encode(data: bytes) -> str:
    bits = "".join(f"{b:08b}" for b in data)
    if len(bits) % 5:
        bits += "0" * (5 - len(bits) % 5)
    return "".join(ALPHABET[int(bits[i:i + 5], 2)] for i in range(0, len(bits), 5))


def b32decode(s: str, nbytes: int) -> bytes:
    try:
        bits = "".join(f"{_IDX[c]:05b}" for c in s)
    except KeyError as e:
        raise LicenseError("The code contains an invalid character.", "invalid_format") from e
    if len(bits) < nbytes * 8:
        raise LicenseError("The code is too short.", "invalid_format")
    return bytes(int(bits[i:i + 8], 2) for i in range(0, nbytes * 8, 8))


def group(s: str, n: int = 5) -> str:
    return "-".join(s[i:i + n] for i in range(0, len(s), n))


def mask(key: str) -> str:
    k = normalise(key)
    if len(k) < 10:
        return "XXXXX-…-XXXXX"
    return f"{k[:5]}-…-{k[-5:]}"


def normalise_app_id(app_id: str) -> str:
    """Application ids use the Crockford code alphabet (e.g. 07PAZ-1NGC4), so they are normalised with the
    same rule as every other code in the specification: upper-case, letters/digits only, O->0, I->1, L->1."""
    return normalise(app_id)


def day_number(d: date | None = None) -> int:
    d = d or datetime.now(timezone.utc).date()
    return (d - EPOCH).days


def day_to_date(n: int) -> date:
    return date.fromordinal(EPOCH.toordinal() + n)


# ---------------------------------------------------------------- license key
def license_key_checksum(first20: str) -> str:
    return b32encode(hashlib.sha256(("LK1:" + first20).encode()).digest()[:4])[:5]


def validate_license_key(key: str) -> str:
    k = normalise(key)
    if len(k) != 25 or any(c not in _IDX for c in k):
        raise LicenseError("Enter the 25-character license key (XXXXX-XXXXX-XXXXX-XXXXX-XXXXX).", "invalid_format")
    if license_key_checksum(k[:20]) != k[20:]:
        raise LicenseError("The license key is not valid. Check for typing mistakes.", "invalid_format")
    return k


# ---------------------------------------------------------------- machine fingerprint
def _identifiers() -> list[str]:
    ids: list[str] = []
    try:
        if sys.platform == "win32":
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                                winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                ids.append(str(winreg.QueryValueEx(k, "MachineGuid")[0]))
        elif sys.platform == "darwin":
            out = subprocess.run(["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"], capture_output=True, text=True).stdout
            m = re.search(r'"IOPlatformUUID" = "([^"]+)"', out)
            if m:
                ids.append(m.group(1))
        else:
            for p in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
                if os.path.exists(p):
                    ids.append(Path(p).read_text().strip())
                    break
    except Exception:  # noqa: BLE001
        pass
    ids.append(platform.machine().lower())
    return ids


def fingerprint(app_id: str | None = None) -> bytes:
    app = normalise_app_id(app_id or C.APP_ID)
    return hashlib.sha256(("MID1:" + app + ":" + "|".join(_identifiers())).encode()).digest()


def platform_code() -> int:
    return PLATFORM_CODE.get(sys.platform, 6)


# ---------------------------------------------------------------- activation request code
def make_request_bytes(app_id: str | None = None, fp: bytes | None = None, today: int | None = None) -> bytes:
    app = normalise_app_id(app_id or C.APP_ID)
    fp = fp or fingerprint(app_id)
    day = day_number() if today is None else today
    b = bytes([(1 << 4) | platform_code()]) + day.to_bytes(2, "big")
    b += hashlib.sha256(("APP:" + app).encode()).digest()[:4]
    b += fp[:8]
    b += secrets.token_bytes(7)
    b += hashlib.sha256(b"REQ1:" + b).digest()[:3]
    assert len(b) == 25
    return b


def parse_request_code(code: str) -> bytes:
    s = normalise(code)
    if len(s) != 40:
        raise LicenseError("The activation request code must be 40 characters.", "invalid_format")
    b = b32decode(s, 25)
    if hashlib.sha256(b"REQ1:" + b[:22]).digest()[:3] != b[22:25]:
        raise LicenseError("The activation request code is damaged.", "invalid_format")
    return b


def request_code_text(b: bytes) -> str:
    return group(b32encode(b))


# ---------------------------------------------------------------- offline activation key
def _public_key() -> Ed25519PublicKey:
    raw = base64.b64decode(C.PUBLIC_KEY_B64)
    if len(raw) != 32:
        raise LicenseError("License public key is not configured in this build.", "config")
    return Ed25519PublicKey.from_public_bytes(raw)


def parse_payload(p: bytes) -> dict:
    vf = int.from_bytes(p[1:3], "big")
    vu = int.from_bytes(p[3:5], "big")
    return {"version": p[0] >> 4, "edition": EDITIONS.get(p[0] & 0x0F, "unknown"),
            "valid_from": day_to_date(vf).isoformat(), "valid_until": None if vu == 0xFFFF else day_to_date(vu).isoformat(),
            "serial": int.from_bytes(p[5:9], "big"), "seats": p[9]}


def verify_offline(license_key: str, activation_key: str, request_bytes: bytes, app_id: str | None = None,
                   fp: bytes | None = None) -> dict:
    lk = validate_license_key(license_key)
    ak = normalise(activation_key)
    if len(ak) != 120:
        raise LicenseError("The activation key must be 120 characters.", "invalid_format")
    raw = b32decode(ak, 75)
    payload, sig = raw[:11], raw[11:75]
    try:
        _public_key().verify(sig, b"OAK1" + payload + request_bytes + lk.encode("ascii"))
    except InvalidSignature as e:
        raise LicenseError(OFFLINE_MISMATCH_MSG, "mismatch") from e
    fp = fp or fingerprint(app_id)
    app = normalise_app_id(app_id or C.APP_ID)
    if request_bytes[7:15] != fp[:8] or request_bytes[3:7] != hashlib.sha256(("APP:" + app).encode()).digest()[:4]:
        raise LicenseError(OFFLINE_MISMATCH_MSG, "mismatch")
    return parse_payload(payload)


# ---------------------------------------------------------------- online token
def _b64url_dec(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def verify_token(token: str, app_id: str | None = None, fp: bytes | None = None) -> dict:
    parts = (token or "").split(".")
    if len(parts) != 3 or parts[0] != "v1":
        raise LicenseError("Invalid license token.", "invalid_token")
    try:
        _public_key().verify(_b64url_dec(parts[2]), f"v1.{parts[1]}".encode())
        data = json.loads(_b64url_dec(parts[1]))
    except (InvalidSignature, ValueError) as e:
        raise LicenseError("The license token signature is not valid.", "invalid_token") from e
    fp = fp or fingerprint(app_id)
    if normalise_app_id(str(data.get("app", ""))) != normalise_app_id(app_id or C.APP_ID) or data.get("mid") != fp.hex():
        raise LicenseError("The license token is for another application or device.", "invalid_token")
    return data


# ---------------------------------------------------------------- license file
def parse_license_file(text: str) -> tuple[str, str]:
    m = re.search(r"-----BEGIN OFFLINE LICENSE-----(.*?)-----END OFFLINE LICENSE-----", text, re.S)
    if not m:
        raise LicenseError("This is not an offline license file.", "invalid_format")
    body = m.group(1)
    lk = re.search(r"License-Key:\s*([A-Za-z0-9\-\s]+?)(?:\n\s*\n|Activation-Key:|$)", body, re.S)
    ak = re.search(r"Activation-Key:\s*([A-Za-z0-9\-\s]+)", body, re.S)
    if not lk or not ak:
        raise LicenseError("The license file is missing License-Key or Activation-Key.", "invalid_format")
    return normalise(lk.group(1)), normalise(ak.group(1))


# ---------------------------------------------------------------- storage
def storage_dir() -> Path:
    override = os.environ.get("LIC_STORAGE_DIR")
    if override:
        p = Path(override)
    elif sys.platform == "win32":
        p = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / C.APP_DIR_NAME
    elif sys.platform == "darwin":
        p = Path.home() / "Library" / "Application Support" / C.APP_DIR_NAME
    else:
        p = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / C.APP_DIR_NAME
    p.mkdir(parents=True, exist_ok=True)
    return p


class LicenseClient:
    """Stateful client. One instance per process; thread safe."""

    def __init__(self, app_id: str | None = None, model: str | None = None, check_days: int | None = None,
                 request_age_days: int | None = None, base_url: str | None = None):
        self.app_id = app_id or C.APP_ID
        self.model = model or C.LICENSE_MODEL
        self.check_days = check_days or C.CHECK_DAYS
        self.request_age_days = request_age_days or C.REQUEST_AGE_DAYS
        self.api = (base_url or C.BASE_URL).rstrip("/") + "/api/v1"
        self._lock = threading.RLock()
        self.path = storage_dir() / "license.dat"

    # ---- storage
    def _load(self) -> dict:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save(self, st: dict) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(st), encoding="utf-8")
        os.replace(tmp, self.path)

    # ---- edition rule
    def _edition_ok(self, ed: str) -> bool:
        return ed == "standalone" if self.model == "standalone" else ed in TIERED

    # ---- status (re-verifies signatures every time; never trusts stored dates alone)
    def status(self) -> dict:
        with self._lock:
            st = self._load()
            now = time.time()
            last_seen = float(st.get("last_seen") or 0)
            base = {"licensed": False, "mode": st.get("mode"), "license_key": mask(st["license_key"]) if st.get("license_key") else "",
                    "edition": None, "valid_from": None, "valid_until": None, "days_left": None, "seats": None,
                    "device_name": socket.gethostname(), "last_check": st.get("last_check"),
                    "server_message": st.get("server_message", ""), "model": self.model}
            if last_seen and now < last_seen - 86400:
                return {**base, "reason": "clock_rollback", "message": ROLLBACK_MSG}
            if not last_seen or now - last_seen > 3600:
                st["last_seen"] = max(now, last_seen)
                if st:
                    self._save(st)
            mode = st.get("mode")
            if mode not in ("online", "offline"):
                return {**base, "reason": "not_activated", "message": st.get("server_message") or "The application is not activated."}
            try:
                if mode == "offline":
                    info = verify_offline(st["license_key"], st["activation_key"], bytes.fromhex(st["request_raw"]),
                                          self.app_id)
                    ed, vf, vu, seats = info["edition"], info["valid_from"], info["valid_until"], info["seats"]
                    chk = None
                else:
                    tok = verify_token(st["token"], self.app_id)
                    ed = tok.get("ed")
                    vf = _iso(tok.get("nbf"))
                    vu = _iso(tok.get("exp"))
                    seats = tok.get("seats")
                    chk = tok.get("chk")
            except LicenseError as e:
                return {**base, "reason": "invalid", "message": str(e)}
            except (KeyError, ValueError):
                return {**base, "reason": "invalid", "message": "Stored license data is damaged. Activate again."}
            out = {**base, "edition": ed, "valid_from": vf, "valid_until": vu, "seats": seats}
            if not self._edition_ok(ed):
                return {**out, "reason": "wrong_edition", "message": WRONG_EDITION_MSG}
            today = datetime.now(timezone.utc).date()
            if vf and today < date.fromisoformat(vf[:10]):
                return {**out, "reason": "not_started", "message": f"The license starts on {vf[:10]}."}
            if vu:
                left = (date.fromisoformat(vu[:10]) - today).days
                out["days_left"] = left
                if left < 0:
                    return {**out, "reason": "expired", "message": f"The license expired on {vu[:10]}."}
            if mode == "online" and chk and now > float(chk):
                return {**out, "reason": "check_required",
                        "message": "Connect to the internet to re-check the license."}
            return {**out, "licensed": True, "reason": "ok", "message": "Licensed",
                    "expiry_warning": out["days_left"] is not None and out["days_left"] <= 30}

    def has_feature(self, feature: str = "") -> bool:  # standalone: every feature when licensed
        return bool(self.status().get("licensed"))

    # ---- online
    def _post(self, path: str, body: dict, timeout: int = 20) -> dict:
        req = urllib.request.Request(self.api + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            if e.code == 429:
                raise LicenseError("Too many requests. Please wait a minute and try again.", "rate_limited") from e
            try:
                return json.loads(e.read() or b"{}")
            except ValueError:
                raise LicenseError(f"License server error (HTTP {e.code}).", "server") from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise LicenseError("Cannot reach the license server. Check the internet connection or use offline activation.",
                               "network") from e

    def _body(self, license_key: str, app_version: str) -> dict:
        return {"app_id": self.app_id, "license_key": group(license_key), "machine_id": fingerprint(self.app_id).hex(),
                "platform": {1: "windows", 2: "linux", 3: "macos"}.get(platform_code(), "other"),
                "device_name": socket.gethostname(), "app_version": app_version}

    def activate_online(self, license_key: str, app_version: str = "") -> dict:
        lk = validate_license_key(license_key)  # checksum first: no network call for a bad key
        res = self._post("/licenses/activate", self._body(lk, app_version))
        if not res.get("ok") or not res.get("token"):
            raise LicenseError(res.get("message") or "Activation failed.", res.get("error") or "error")
        data = verify_token(res["token"], self.app_id)
        if not self._edition_ok(data.get("ed")):
            raise LicenseError(WRONG_EDITION_MSG, "wrong_edition")
        with self._lock:
            st = self._load()
            st.update({"mode": "online", "license_key": lk, "token": res["token"], "last_check": _now_iso(),
                       "server_message": "", "last_seen": time.time()})
            st.pop("activation_key", None)
            self._save(st)
        return self.status()

    def validate_online(self, app_version: str = "") -> dict:
        with self._lock:
            st = self._load()
        if st.get("mode") != "online":
            return self.status()
        try:
            res = self._post("/licenses/validate", self._body(st["license_key"], app_version))
        except LicenseError as e:
            if e.code in ("network", "rate_limited", "server"):
                return self.status()  # keep working until chk
            raise
        with self._lock:
            st = self._load()
            if res.get("ok") and res.get("token"):
                try:
                    verify_token(res["token"], self.app_id)
                    st.update({"token": res["token"], "last_check": _now_iso(), "server_message": ""})
                except LicenseError:
                    pass
            elif res.get("error") in SERVER_ERRORS_CLEAR:
                st = {"server_message": res.get("message") or res["error"], "last_seen": st.get("last_seen"),
                      "pending_request": st.get("pending_request"), "pending_created": st.get("pending_created")}
            self._save(st)
        return self.status()

    def deactivate(self, app_version: str = "") -> dict:
        with self._lock:
            st = self._load()
        if st.get("mode") == "online":
            res = self._post("/licenses/deactivate", self._body(st["license_key"], app_version))
            if not res.get("ok") and res.get("error") not in ("not_activated",):
                raise LicenseError(res.get("message") or "Deactivation failed.", res.get("error") or "error")
        with self._lock:
            st = self._load()
            self._save({"last_seen": st.get("last_seen"), "server_message": "This device was deactivated."})
        return self.status()

    # ---- offline
    def pending_request(self) -> dict:
        with self._lock:
            st = self._load()
            if not st.get("pending_request"):
                return self.refresh_request()
            created = float(st.get("pending_created") or time.time())
            age = int((time.time() - created) // 86400)
            return {"code": request_code_text(bytes.fromhex(st["pending_request"])), "age_days": age,
                    "stale": age >= self.request_age_days, "request_age_days": self.request_age_days}

    def refresh_request(self) -> dict:
        with self._lock:
            st = self._load()
            b = make_request_bytes(self.app_id)
            st.update({"pending_request": b.hex(), "pending_created": time.time()})
            self._save(st)
            return {"code": request_code_text(b), "age_days": 0, "stale": False, "request_age_days": self.request_age_days}

    def activate_offline(self, license_key: str, activation_key: str) -> dict:
        with self._lock:
            st = self._load()
            if not st.get("pending_request"):
                raise LicenseError("Generate an activation request code first.", "no_request")
            req = bytes.fromhex(st["pending_request"])
            info = verify_offline(license_key, activation_key, req, self.app_id)
            if not self._edition_ok(info["edition"]):
                raise LicenseError(WRONG_EDITION_MSG, "wrong_edition")
            today = datetime.now(timezone.utc).date()
            if info["valid_until"] and date.fromisoformat(info["valid_until"]) < today:
                raise LicenseError(f"This activation key expired on {info['valid_until']}.", "expired")
            st.update({"mode": "offline", "license_key": normalise(license_key), "activation_key": normalise(activation_key),
                       "request_raw": req.hex(), "server_message": "", "last_seen": max(time.time(), float(st.get("last_seen") or 0))})
            st.pop("token", None)
            st.pop("pending_request", None)
            st.pop("pending_created", None)
            self._save(st)
        return self.status()

    def import_license_file(self, text: str) -> dict:
        lk, ak = parse_license_file(text)
        return self.activate_offline(lk, ak)


def _iso(ts) -> str | None:
    if ts in (None, ""):
        return None
    return datetime.fromtimestamp(float(ts), timezone.utc).isoformat()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
