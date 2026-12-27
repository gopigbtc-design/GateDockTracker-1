"""TEST-ONLY licensing vendor simulator. Never shipped: creates keys with a throwaway private key."""
from __future__ import annotations

import base64
import json
import secrets
import time

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.licensing import license_client as L

EDITION_CODE = {"essential": 1, "standard": 2, "professional": 3, "standalone": 4}


class Vendor:
    def __init__(self):
        self.priv = Ed25519PrivateKey.generate()
        self.pub_b64 = base64.b64encode(self.priv.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()

    @staticmethod
    def license_key() -> str:
        first20 = "".join(secrets.choice(L.ALPHABET) for _ in range(20))
        return L.group(first20 + L.license_key_checksum(first20))

    def activation_key(self, license_key: str, request_code: str, edition: str = "standalone",
                       valid_from: int | None = None, valid_until: int | None = 0xFFFF, seats: int = 1,
                       serial: int = 1001) -> str:
        req = L.parse_request_code(request_code)
        vf = L.day_number() - 1 if valid_from is None else valid_from
        payload = bytes([(1 << 4) | EDITION_CODE[edition]]) + vf.to_bytes(2, "big") + int(valid_until).to_bytes(2, "big")
        payload += serial.to_bytes(4, "big") + bytes([seats, 0])
        lk = L.normalise(license_key)
        sig = self.priv.sign(b"OAK1" + payload + req + lk.encode("ascii"))
        return L.group(L.b32encode(payload + sig))

    def token(self, app_id: str, mid_hex: str, edition: str = "standalone", exp: float | None = None,
              chk: float | None = None, nbf: float | None = None) -> str:
        now = time.time()
        data = {"app": app_id, "lkh": "x", "mid": mid_hex, "act": 1, "ed": edition, "nbf": nbf if nbf is not None else now - 86400,
                "exp": exp, "iat": now, "chk": chk if chk is not None else now + 7 * 86400, "seats": 1}
        p = base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")
        sig = self.priv.sign(f"v1.{p}".encode())
        return f"v1.{p}." + base64.urlsafe_b64encode(sig).decode().rstrip("=")
