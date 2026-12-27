"""DEV/TEST ONLY: run the server with a throwaway test license key pair (never shipped)."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.licensing import license_config as C  # noqa: E402
from tests.vendor_sim import Vendor  # noqa: E402

state = Path(os.environ["GDT_DATA_DIR"]) / "test_vendor.json"
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402
v = Vendor()
if state.exists():
    raw = bytes.fromhex(json.loads(state.read_text())["priv"])
    v.priv = Ed25519PrivateKey.from_private_bytes(raw)
    import base64
    v.pub_b64 = base64.b64encode(v.priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()
else:
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps({"priv": v.priv.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                                               serialization.NoEncryption()).hex()}))
C.APP_ID = "app_test_gdt"
C.PUBLIC_KEY_B64 = v.pub_b64

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "keygen":   # print license key + activation key for a request code
        lk = v.license_key()
        print(lk)
        print(v.activation_key(lk, sys.argv[2], valid_until=int(sys.argv[3]) if len(sys.argv) > 3 else 0xFFFF))
    else:
        import gdt_server
        sys.exit(gdt_server.main(sys.argv[1:] or ["run"]))
