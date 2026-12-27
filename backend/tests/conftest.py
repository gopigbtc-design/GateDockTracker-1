import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_tmp = tempfile.mkdtemp(prefix="gdt-test-")
os.environ["GDT_DATA_DIR"] = os.path.join(_tmp, "data")
os.environ["LIC_STORAGE_DIR"] = os.path.join(_tmp, "lic")

from app.licensing import license_config as C  # noqa: E402
from tests.vendor_sim import Vendor  # noqa: E402

VENDOR = Vendor()
C.APP_ID = "app_test_gdt"
C.PUBLIC_KEY_B64 = VENDOR.pub_b64


@pytest.fixture(scope="session")
def vendor():
    return VENDOR


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient

    from app import config
    cfg = config.load()
    cfg["bootstrap_owner"] = {"username": "owner", "password_enc": config.encrypt("Owner@1234")}
    config.save(cfg)
    from app.main import create_app
    app = create_app(testing=True)
    with TestClient(app) as c:
        yield c


from tests.helpers import login  # noqa: E402


@pytest.fixture(scope="session")
def owner(client):
    return login(client, "owner", "Owner@1234")


@pytest.fixture(scope="session")
def licensed(client, owner, vendor):
    """Activate an offline standalone license through the API."""
    from app.licensing import service as lic
    req = client.get("/api/license/request", headers=owner).json()["code"]
    lk = vendor.license_key()
    ak = vendor.activation_key(lk, req)
    r = client.post("/api/license/activate-offline", headers=owner, json={"license_key": lk, "activation_key": ak})
    assert r.status_code == 200, r.text
    lic.invalidate()
    return lk
