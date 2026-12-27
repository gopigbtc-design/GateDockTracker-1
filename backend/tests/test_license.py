"""License behaviour tests - mirror the testing checklist (section 12) of the integration spec."""
import json
import time
from unittest import mock

import pytest

from app.licensing import license_client as L


@pytest.fixture()
def lc(tmp_path, monkeypatch):
    monkeypatch.setenv("LIC_STORAGE_DIR", str(tmp_path))
    return L.LicenseClient()


def test_base32_roundtrip():
    data = bytes(range(25))
    s = L.b32encode(data)
    assert len(s) == 40
    assert L.b32decode(s, 25) == data
    assert L.normalise("abc-o-i-l") == "ABC011"


def test_wrong_checksum_rejected_without_network(vendor, lc):
    good = vendor.license_key()
    bad = good[:-1] + ("0" if good[-1] != "0" else "1")
    with mock.patch("urllib.request.urlopen") as net:
        with pytest.raises(L.LicenseError):
            lc.activate_online(bad)
        net.assert_not_called()


def test_request_code_format_and_refresh(lc):
    r1 = lc.pending_request()
    assert len(L.normalise(r1["code"])) == 40 and r1["code"].count("-") == 7
    assert lc.pending_request()["code"] == r1["code"]          # stable until refresh
    r2 = lc.refresh_request()
    assert r2["code"] != r1["code"]                            # refresh always different
    b = L.parse_request_code(r2["code"])
    assert b[0] >> 4 == 1 and b[7:15] == L.fingerprint()[:8]


def test_offline_activation_success_and_status(vendor, lc):
    req = lc.pending_request()["code"]
    lk = vendor.license_key()
    st = lc.activate_offline(lk, vendor.activation_key(lk, req))
    assert st["licensed"] and st["mode"] == "offline" and st["edition"] == "standalone"
    assert st["valid_until"] is None and lc.has_feature("anything")
    assert "…" in st["license_key"]                            # masked


def test_offline_key_for_other_code_license_or_device_fails(vendor, lc):
    req = lc.pending_request()["code"]
    lk = vendor.license_key()
    other_lk = vendor.license_key()
    with pytest.raises(L.LicenseError, match="does not match"):
        lc.activate_offline(other_lk, vendor.activation_key(lk, req))
    other_req = L.request_code_text(L.make_request_bytes())
    with pytest.raises(L.LicenseError, match="does not match"):
        lc.activate_offline(lk, vendor.activation_key(lk, other_req))
    foreign = L.request_code_text(L.make_request_bytes(fp=b"\x01" * 32))
    lc._save({**lc._load(), "pending_request": L.parse_request_code(foreign).hex()})
    with pytest.raises(L.LicenseError, match="does not match"):
        lc.activate_offline(lk, vendor.activation_key(lk, foreign))


def test_wrong_edition_refused(vendor, lc):
    req = lc.pending_request()["code"]
    lk = vendor.license_key()
    with pytest.raises(L.LicenseError, match="not for this application"):
        lc.activate_offline(lk, vendor.activation_key(lk, req, edition="professional"))


def test_dates_expired_and_not_started(vendor, lc):
    req = lc.pending_request()["code"]
    lk = vendor.license_key()
    today = L.day_number()
    with pytest.raises(L.LicenseError, match="expired"):
        lc.activate_offline(lk, vendor.activation_key(lk, req, valid_from=today - 30, valid_until=today - 1))
    st = lc.activate_offline(lk, vendor.activation_key(lk, req, valid_from=today + 3, valid_until=today + 30))
    assert not st["licensed"] and st["reason"] == "not_started"


def test_expiry_warning_and_expired_state(vendor, lc):
    req = lc.pending_request()["code"]
    lk = vendor.license_key()
    today = L.day_number()
    st = lc.activate_offline(lk, vendor.activation_key(lk, req, valid_until=today + 10))
    assert st["licensed"] and st["expiry_warning"] and st["days_left"] == 10
    # simulate the date moving past expiry
    import datetime as _dt
    real = L.datetime

    class Later(real):
        @classmethod
        def now(cls, tz=None):
            return real.now(tz) + _dt.timedelta(days=12)
    later = time.time() + 12 * 86400
    with mock.patch.object(L, "datetime", Later), mock.patch.object(L.time, "time", return_value=later):
        st2 = lc.status()
    assert st2["reason"] == "expired" and not st2["licensed"]


def test_tampered_stored_data_rejected(vendor, lc):
    req = lc.pending_request()["code"]
    lk = vendor.license_key()
    lc.activate_offline(lk, vendor.activation_key(lk, req))
    st = lc._load()
    ak = list(st["activation_key"])
    ak[5] = "Z" if ak[5] != "Z" else "Y"
    st["activation_key"] = "".join(ak)
    lc._save(st)
    assert lc.status()["reason"] == "invalid"


def test_clock_rollback_detected(vendor, lc):
    req = lc.pending_request()["code"]
    lk = vendor.license_key()
    lc.activate_offline(lk, vendor.activation_key(lk, req))
    st = lc._load()
    st["last_seen"] = time.time() + 3 * 86400
    lc._save(st)
    s = lc.status()
    assert s["reason"] == "clock_rollback" and "set back" in s["message"]


def test_license_file_import(vendor, lc):
    req = lc.pending_request()["code"]
    lk = vendor.license_key()
    ak = vendor.activation_key(lk, req)
    wrapped = "\n".join(ak[i:i + 48] for i in range(0, len(ak), 48))
    text = f"-----BEGIN OFFLINE LICENSE-----\nLicense-Key: {lk}\nActivation-Key: {wrapped}\n-----END OFFLINE LICENSE-----\n"
    assert lc.import_license_file(text)["licensed"]


class FakeResp:
    def __init__(self, data, status=200):
        self.data = json.dumps(data).encode()
        self.status = status

    def read(self):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_online_activation_validate_and_tamper(vendor, lc):
    mid = L.fingerprint().hex()
    tok = vendor.token(L.C.APP_ID, mid)
    with mock.patch("urllib.request.urlopen", return_value=FakeResp({"ok": True, "token": tok})) as net:
        st = lc.activate_online(vendor.license_key())
    body = json.loads(net.call_args[0][0].data)
    assert net.call_args[0][0].full_url == "https://hive.gbtechcorp.cloud/api/v1/licenses/activate"
    assert body["machine_id"] == mid and body["app_id"] == L.C.APP_ID
    assert st["licensed"] and st["mode"] == "online"
    # tampered token refused
    bad = tok[:-3] + ("AAA" if not tok.endswith("AAA") else "BBB")
    with mock.patch("urllib.request.urlopen", return_value=FakeResp({"ok": True, "token": bad})):
        with pytest.raises(L.LicenseError):
            lc.activate_online(vendor.license_key())
    # network down -> keep working until chk
    import urllib.error
    with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
        assert lc.validate_online()["licensed"]
    # past chk -> must connect
    st2 = lc._load()
    st2["token"] = vendor.token(L.C.APP_ID, mid, chk=time.time() - 10)
    lc._save(st2)
    assert lc.status()["reason"] == "check_required"
    # revoked -> activation cleared and message shown
    with mock.patch("urllib.request.urlopen", return_value=FakeResp({"ok": False, "error": "license_revoked",
                                                                     "message": "License revoked by vendor"})):
        st3 = lc.validate_online()
    assert not st3["licensed"] and st3["reason"] == "not_activated" and "revoked" in st3["message"]


def test_online_token_for_other_device_rejected(vendor, lc):
    tok = vendor.token(L.C.APP_ID, "00" * 32)
    with mock.patch("urllib.request.urlopen", return_value=FakeResp({"ok": True, "token": tok})):
        with pytest.raises(L.LicenseError, match="another application or device"):
            lc.activate_online(vendor.license_key())


def test_seat_limit_message(vendor, lc):
    with mock.patch("urllib.request.urlopen", return_value=FakeResp({"ok": False, "error": "seat_limit",
                                                                     "message": "All seats are in use"})):
        with pytest.raises(L.LicenseError, match="All seats are in use"):
            lc.activate_online(vendor.license_key())


def test_no_private_key_material_in_app():
    import pathlib
    root = pathlib.Path(L.__file__).resolve().parents[1]
    for p in root.rglob("*.py"):
        t = p.read_text(encoding="utf-8")
        assert "Ed25519PrivateKey" not in t and "PRIVATE KEY-----" not in t, p


def test_shipped_license_constants():
    """The values compiled into the application match the integration prompt."""
    import base64
    import importlib

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    import app.licensing.license_config as cfg_mod
    shipped = importlib.util.spec_from_file_location("shipped_cfg", cfg_mod.__file__)
    c = importlib.util.module_from_spec(shipped)
    shipped.loader.exec_module(c)
    assert c.BASE_URL == "https://hive.gbtechcorp.cloud"
    assert c.APP_ID == "07PAZ-1NGC4"
    assert c.CHECK_DAYS == 7 and c.REQUEST_AGE_DAYS == 30 and c.LICENSE_MODEL == "standalone"
    Ed25519PublicKey.from_public_bytes(base64.b64decode(c.PUBLIC_KEY_B64))  # valid 32-byte Ed25519 key
    assert L.normalise_app_id(c.APP_ID) == "07PAZ1NGC4"
    lc = L.LicenseClient(app_id=c.APP_ID, base_url=c.BASE_URL)
    assert lc.api == "https://hive.gbtechcorp.cloud/api/v1" and lc.request_age_days == 30 and lc.check_days == 7
