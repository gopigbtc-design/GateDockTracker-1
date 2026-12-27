"""End-to-end API tests of the business flow, roles, rules, reports, settings and analytics."""
from datetime import datetime, timedelta, timezone

import pytest

from tests.helpers import login


def _future(hours=24):
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()


def test_health_and_public(client):
    assert client.get("/api/health").json()["ok"]
    cfg = client.get("/api/public/config").json()
    assert cfg["pwa_install_enabled"] is True and "client" in cfg["logos"]
    assert client.get(cfg["logos"]["isens"]).status_code == 200
    r = client.get("/")
    assert r.status_code in (200, 404)


def test_unlicensed_blocks_business(client, owner):
    from app.licensing import service as lic
    lic.invalidate()
    if lic.status()["licensed"]:
        pytest.skip("already licensed")
    r = client.get("/api/dashboard", headers=owner)
    assert r.status_code == 402
    assert client.get("/api/license/status", headers=owner).status_code == 200


def test_login_failures_and_lockout(client, owner, licensed):
    r = client.post("/api/users", headers=owner, json={"username": "lock.me", "full_name": "Lock Me", "role": "viewer",
                                                       "password": "Viewer123"})
    assert r.status_code == 200, r.text
    for _ in range(5):
        assert client.post("/api/auth/login", json={"username": "lock.me", "password": "bad"}).status_code == 401
    r = client.post("/api/auth/login", json={"username": "lock.me", "password": "Viewer123"})
    assert r.status_code == 423
    uid = [u for u in client.get("/api/users", headers=owner).json() if u["username"] == "lock.me"][0]["id"]
    assert client.post(f"/api/users/{uid}/unlock", headers=owner).status_code == 200
    assert client.post("/api/auth/login", json={"username": "lock.me", "password": "Viewer123"}).status_code == 200


def test_security_headers(client):
    r = client.get("/api/health")
    assert r.headers["x-frame-options"] == "DENY" and r.headers["x-content-type-options"] == "nosniff"


@pytest.fixture(scope="module")
def staff(client, owner, licensed):
    d1 = client.post("/api/masters/docks", headers=owner, json={"code": "d1", "name": "Dock 1"})
    assert d1.status_code == 200, d1.text
    client.post("/api/masters/docks", headers=owner, json={"code": "D2", "name": "Dock 2"})
    assert client.post("/api/masters/docks", headers=owner, json={"code": "D1", "name": "dup"}).status_code == 409
    client.post("/api/masters/transporters", headers=owner, json={"name": "Sri Balaji Logistics"})
    for u, role in (("op1", "operator"), ("sec1", "security"), ("dock1", "dock"), ("view1", "viewer"), ("adm1", "admin")):
        r = client.post("/api/users", headers=owner, json={"username": u, "full_name": u.upper(), "role": role,
                                                            "password": "Passw0rd1"})
        assert r.status_code == 200, r.text
    hdr = {u: login(client, u, "Passw0rd1") for u in ("op1", "sec1", "dock1", "view1", "adm1")}
    hdr["dock_id"] = d1.json()["id"]
    return hdr


def test_password_policy(client, owner, licensed):
    r = client.post("/api/users", headers=owner, json={"username": "weak", "full_name": "W", "role": "viewer",
                                                       "password": "short"})
    assert r.status_code == 400


def test_admin_cannot_create_owner(client, staff):
    r = client.post("/api/users", headers=staff["adm1"], json={"username": "x.owner", "full_name": "X", "role": "owner",
                                                                "password": "Passw0rd1"})
    assert r.status_code == 403


def test_full_trip_flow(client, staff):
    body = {"vehicle_no": "tn09ab2231", "vehicle_type": "Truck - 12 wheeler", "transporter": "Sri Balaji Logistics",
            "driver_name": "Ramesh Kumar", "driver_mobile": "+91 98400 12345", "driver_email": "ramesh@example.com",
            "purpose": "Unloading", "valid_until": _future(), "po_ref": "PO-45821",
            "gps_url": "https://gps.example.com/track/TN09AB2231", "notify_channels": ["email"]}
    # security and viewer cannot register
    assert client.post("/api/trips", headers=staff["sec1"], json=body).status_code == 403
    assert client.post("/api/trips", headers=staff["view1"], json=body).status_code == 403
    bad = dict(body, gps_url="javascript:alert(1)")
    assert client.post("/api/trips", headers=staff["op1"], json=bad).status_code == 422
    r = client.post("/api/trips", headers=staff["op1"], json=body)
    assert r.status_code == 200, r.text
    t = r.json()
    assert t["vehicle_no"] == "TN 09 AB 2231" and len(t["code"]) == 4 and t["status"] == "registered"
    assert t["gps_url"].startswith("https://")
    # duplicate open pass for same vehicle blocked
    assert client.post("/api/trips", headers=staff["op1"], json=body).status_code == 409
    code = t["code"]
    # notifications logged as not configured (no gateway offline)
    detail = client.get(f"/api/trips/{t['id']}", headers=staff["op1"]).json()
    assert [n["channel"] for n in detail["notifications"]] == ["email"]
    assert "not configured" in detail["notifications"][0]["detail"]
    assert client.get(f"/api/trips/{t['id']}/qr.png", headers=staff["op1"]).headers["content-type"] == "image/png"
    # dock staff cannot do gate entry; sequence enforced
    lk = client.post("/api/scan/lookup", headers=staff["dock1"], json={"code": code}).json()
    assert lk["next_action"] is None and "security" in lk["hint"]
    r = client.post("/api/scan/action", headers=staff["dock1"], json={"code": code, "action": "dock_start", "dock_id": staff["dock_id"]})
    assert r.status_code in (403, 409)
    # security gate entry (QR content may contain spaces / prefix)
    lk = client.post("/api/scan/lookup", headers=staff["sec1"], json={"code": f" {code}\n"}).json()
    assert lk["next_action"] == "gate_in"
    r = client.post("/api/scan/action", headers=staff["sec1"], json={"code": code, "action": "gate_in", "source": "mobile"})
    assert r.status_code == 200 and r.json()["trip"]["status"] == "inside"
    assert client.post("/api/scan/action", headers=staff["sec1"], json={"code": code, "action": "gate_in"}).status_code == 409
    # security cannot do dock actions
    assert client.post("/api/scan/action", headers=staff["sec1"],
                       json={"code": code, "action": "dock_start", "dock_id": staff["dock_id"]}).status_code == 403
    # dock start needs dock
    assert client.post("/api/scan/action", headers=staff["dock1"], json={"code": code, "action": "dock_start"}).status_code == 400
    r = client.post("/api/scan/action", headers=staff["dock1"], json={"code": code, "action": "dock_start", "dock_id": staff["dock_id"]})
    assert r.status_code == 200 and r.json()["next_action"] == "dock_end"
    # cannot cancel after entry
    assert client.post(f"/api/trips/{t['id']}/cancel", headers=staff["op1"], json={"reason": "test"}).status_code == 409
    dash = client.get("/api/dashboard", headers=staff["view1"]).json()
    assert dash["kpis"]["at_dock"] == 1 and any(d["state"] != "free" for d in dash["docks"])
    r = client.post("/api/scan/action", headers=staff["dock1"], json={"code": code, "action": "dock_end"})
    assert r.json()["next_action"] == "gate_out"
    r = client.post("/api/scan/action", headers=staff["dock1"], json={"code": code, "action": "gate_out"})
    assert r.json()["trip"]["status"] == "exited"
    # code no longer active
    assert client.post("/api/scan/lookup", headers=staff["sec1"], json={"code": code}).status_code == 404
    events = [e["event"] for e in client.get(f"/api/trips/{t['id']}", headers=staff["op1"]).json()["events"]]
    assert events == ["registered", "gate_in", "dock_start", "dock_end", "gate_out"]
    today = client.get("/api/scan/today", headers=staff["dock1"]).json()
    assert today["counts"]["my_actions_today"] == 3


def test_dock_occupied_rule_and_cancel(client, staff):
    def reg(no):
        r = client.post("/api/trips", headers=staff["op1"], json={"vehicle_no": no, "driver_name": "Driver X",
                                                                   "driver_mobile": "9840000000", "valid_until": _future()})
        assert r.status_code == 200, r.text
        return r.json()
    a, b, c = reg("KA01C5520"), reg("TN22X8710"), reg("AP16T4402")
    for t in (a, b):
        client.post("/api/scan/action", headers=staff["sec1"], json={"code": t["code"], "action": "gate_in"})
    client.post("/api/scan/action", headers=staff["dock1"], json={"code": a["code"], "action": "dock_start", "dock_id": staff["dock_id"]})
    r = client.post("/api/scan/action", headers=staff["dock1"], json={"code": b["code"], "action": "dock_start", "dock_id": staff["dock_id"]})
    assert r.status_code == 409 and "occupied" in r.json()["detail"]
    r = client.post(f"/api/trips/{c['id']}/cancel", headers=staff["op1"], json={"reason": "Vehicle not coming"})
    assert r.json()["status"] == "cancelled"
    assert client.post("/api/scan/lookup", headers=staff["sec1"], json={"code": c["code"]}).status_code == 404


def test_expired_pass_cannot_enter(client, staff):
    from app.db import session_scope
    from app.models import Trip
    r = client.post("/api/trips", headers=staff["op1"], json={"vehicle_no": "MH12ZZ0001", "driver_name": "Old",
                                                               "driver_mobile": "9840000001", "valid_until": _future(1)})
    t = r.json()
    with session_scope() as db:
        db.get(Trip, t["id"]).valid_until = datetime.utcnow() - timedelta(minutes=1)
    r = client.post("/api/scan/lookup", headers=staff["sec1"], json={"code": t["code"]})
    assert r.status_code == 404 and "expired" in r.json()["detail"].lower()


def test_reports_and_exports(client, staff):
    d = datetime.now().date().isoformat()
    kinds = [k["kind"] for k in client.get("/api/reports", headers=staff["view1"]).json()]
    for k in kinds:
        r = client.get(f"/api/reports/{k}", headers=staff["view1"], params={"date_from": d, "date_to": d})
        assert r.status_code == 200, (k, r.text)
        assert r.json()["columns"]
    rep = client.get("/api/reports/turnaround", headers=staff["view1"], params={"date_from": d, "date_to": d}).json()
    assert any(row[1] == "TN 09 AB 2231" for row in rep["rows"])
    x = client.get("/api/reports/turnaround/export", headers=staff["view1"], params={"date_from": d, "date_to": d, "fmt": "xlsx"})
    assert x.status_code == 200 and x.content[:2] == b"PK"
    c = client.get("/api/reports/gate_register/export", headers=staff["view1"], params={"date_from": d, "date_to": d, "fmt": "csv"})
    assert b"Vehicle no" in c.content
    assert client.get("/api/reports/turnaround", headers=staff["sec1"], params={"date_from": d, "date_to": d}).status_code == 403


def test_trip_list_search(client, staff):
    r = client.get("/api/trips", headers=staff["view1"], params={"q": "TN 09"}).json()
    assert r["total"] >= 1
    r = client.get("/api/trips", headers=staff["view1"], params={"status": "on_site"}).json()
    assert all(t["status"] in ("inside", "docking", "docked") for t in r["items"])


def test_settings_owner_only_and_pwa_toggle(client, owner, staff):
    assert client.put("/api/settings/app", headers=staff["adm1"], json={"pwa_install_enabled": False}).status_code == 403
    r = client.put("/api/settings/app", headers=owner, json={"pwa_install_enabled": False, "smtp_password": "secret1"})
    assert r.status_code == 200 and r.json()["pwa_install_enabled"] is False and r.json()["smtp_password_set"] is True
    assert "smtp_password_enc" not in r.json()
    assert client.get("/api/public/config").json()["pwa_install_enabled"] is False
    client.put("/api/settings/app", headers=owner, json={"pwa_install_enabled": True})
    assert client.get("/api/public/config").json()["pwa_install_enabled"] is True


def test_analytics(client, owner, staff):
    s = client.get("/api/system/server", headers=owner).json()
    assert s["cpu"]["threads"] >= 1 and "requests" in s
    d = client.get("/api/system/database", headers=owner).json()
    assert d["type"] == "sqlite" and d["tables"] and "top_queries" in d["queries"]
    assert client.get("/api/system/server", headers=staff["adm1"]).status_code == 403
    r = client.post("/api/system/database/optimise", headers=owner)
    assert r.status_code == 200, r.text


def test_server_and_db_settings(client, owner, monkeypatch):
    from app.services import system
    srv = client.get("/api/settings/server", headers=owner).json()
    assert srv["port"]
    r = client.post("/api/settings/database/test", headers=owner, json={"type": "sqlite", "sqlite_path": ""})
    assert r.json()["ok"]
    r = client.post("/api/settings/database/test", headers=owner,
                    json={"type": "mssql", "server": "127.0.0.1", "port": 1, "database": "x", "username": "sa", "password": "x"})
    assert r.json()["ok"] is False
    # switching to a new sqlite file copies all data; restart is requested (patched)
    import tempfile, os
    called = {}
    monkeypatch.setattr(system, "request_restart", lambda *a, **k: called.setdefault("r", True))
    newfile = os.path.join(tempfile.mkdtemp(), "new.db")
    r = client.post("/api/settings/database/apply", headers=owner,
                    json={"type": "sqlite", "sqlite_path": newfile, "copy_data": True, "confirm_password": "Owner@1234"})
    assert r.status_code == 200, r.text
    assert r.json()["copied"]["trips"] >= 4 and called.get("r")
    # restore config so other tests keep using the original db
    from app import config
    cfg = config.load()
    cfg["db"]["sqlite_path"] = ""
    config.save(cfg)


def test_backup(client, owner):
    r = client.post("/api/settings/backups", headers=owner)
    assert r.status_code == 200
    items = client.get("/api/settings/backups", headers=owner).json()["items"]
    assert items
    assert client.get(f"/api/settings/backups/{items[0]['name']}", headers=owner).status_code == 200
    assert client.get("/api/settings/backups/..%2Fconfig.json", headers=owner).status_code == 404


def test_change_password_invalidates_old_token(client, staff):
    old = staff["view1"]
    r = client.post("/api/auth/change-password", headers=old, json={"current_password": "Passw0rd1", "new_password": "NewPass99"})
    assert r.status_code == 200
    assert client.get("/api/auth/me", headers=old).status_code == 401
    new = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.get("/api/auth/me", headers=new).status_code == 200
    staff["view1"] = new


def test_mobile_login_roles(client, staff):
    assert client.post("/api/auth/login", json={"username": "op1", "password": "Passw0rd1", "client": "mobile"}).status_code == 403
    assert client.post("/api/auth/login", json={"username": "sec1", "password": "Passw0rd1", "client": "mobile"}).status_code == 200


def test_logo_upload(client, owner):
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGBA", (200, 60), (40, 40, 140, 255)).save(buf, "PNG")
    r = client.post("/api/settings/logo/client", headers=owner, files={"file": ("l.png", buf.getvalue(), "image/png")})
    assert r.status_code == 200
    r = client.post("/api/settings/logo/client", headers=owner, files={"file": ("x.png", b"notanimage", "image/png")})
    assert r.status_code == 400
    assert client.delete("/api/settings/logo/client", headers=owner).status_code == 200
    assert client.post("/api/settings/logo/isens", headers=owner, files={"file": ("l.png", buf.getvalue(), "image/png")}).status_code == 403
    assert client.delete("/api/settings/logo/icon", headers=owner).status_code == 403


def test_audit_log(client, owner):
    rows = client.get("/api/system/audit", headers=owner).json()
    assert any(r["action"] == "trip_registered" for r in rows)


def test_https_certs(client, owner):
    from app.services import system
    system.ensure_certs(["gate.local"], force=True)
    info = system.cert_info()
    assert info["exists"] and "gate.local" in info["names"]
    assert client.get("/api/public/ca.crt").status_code == 200


def _make_cert(cn="gate.hlmando.local", days=365, start_offset=-1, sans=None):
    import datetime as dt
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = dt.datetime.now(dt.timezone.utc)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now + dt.timedelta(days=start_offset))
            .not_valid_after(now + dt.timedelta(days=days))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(n) for n in (sans or [cn])]), critical=False)
            .sign(key, hashes.SHA256()))
    return key, cert


def _pem(key, cert, password=None):
    from cryptography.hazmat.primitives import serialization
    enc = serialization.BestAvailableEncryption(password.encode()) if password else serialization.NoEncryption()
    return (cert.public_bytes(serialization.Encoding.PEM),
            key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, enc))


def test_domain_and_ssl_mapping(client, owner):
    from cryptography.hazmat.primitives.serialization import BestAvailableEncryption, pkcs12
    from app import config
    port = config.load()["port"]
    base = {"port": port, "https": True, "ssl_mode": "builtin", "http_redirect_port": 0}
    # domain validation
    assert client.put("/api/settings/server", headers=owner, json={**base, "domain": "https://gate.x.com"}).status_code == 400
    assert client.put("/api/settings/server", headers=owner, json={**base, "domain": "bad_domain!"}).status_code == 400
    assert client.put("/api/settings/server", headers=owner, json={**base, "domain": "gate.x.com", "http_redirect_port": port}).status_code == 400
    # custom mode without an uploaded certificate is refused
    client.delete("/api/settings/server/certificate", headers=owner)
    assert client.put("/api/settings/server", headers=owner, json={**base, "domain": "gate.hlmando.local", "ssl_mode": "custom"}).status_code == 400
    # built-in certificate is regenerated to include the domain
    r = client.put("/api/settings/server", headers=owner, json={**base, "domain": "gate.hlmando.local"})
    assert r.status_code == 200, r.text
    assert r.json()["new_url"].startswith("https://gate.hlmando.local")
    srv = client.get("/api/settings/server", headers=owner).json()
    assert "gate.hlmando.local" in srv["cert"]["names"] and srv["active_cert"]["domain_ok"] is True
    # upload PEM certificate + key (wildcard)
    key, cert = _make_cert("*.hlmando.local", sans=["*.hlmando.local"])
    crt_pem, key_pem = _pem(key, cert)
    r = client.post("/api/settings/server/certificate", headers=owner,
                    files={"certificate": ("c.crt", crt_pem), "private_key": ("c.key", key_pem)})
    assert r.status_code == 200, r.text
    assert r.json()["domain_ok"] is True and r.json()["days_left"] >= 364
    # wrong key is rejected
    other, _ = _make_cert()
    _, wrong_key = _pem(other, cert)
    r = client.post("/api/settings/server/certificate", headers=owner,
                    files={"certificate": ("c.crt", crt_pem), "private_key": ("c.key", wrong_key)})
    assert r.status_code == 400 and "does not belong" in r.json()["detail"]
    # missing key, expired certificate
    assert client.post("/api/settings/server/certificate", headers=owner, files={"certificate": ("c.crt", crt_pem)}).status_code == 400
    k2, c2 = _make_cert(days=-1, start_offset=-30)
    a, b = _pem(k2, c2)
    r = client.post("/api/settings/server/certificate", headers=owner, files={"certificate": ("c.crt", a), "private_key": ("k", b)})
    assert r.status_code == 400 and "expired" in r.json()["detail"]
    # PFX with password; wrong password rejected
    k3, c3 = _make_cert("gate.hlmando.local")
    pfx = pkcs12.serialize_key_and_certificates(b"gdt", k3, c3, None, BestAvailableEncryption(b"Secret123"))
    assert client.post("/api/settings/server/certificate", headers=owner, files={"certificate": ("c.pfx", pfx)},
                       data={"password": "nope"}).status_code == 400
    r = client.post("/api/settings/server/certificate", headers=owner, files={"certificate": ("c.pfx", pfx)},
                    data={"password": "Secret123"})
    assert r.status_code == 200 and r.json()["domain_ok"] is True
    # encrypted PEM key
    k4, c4 = _make_cert("gate.hlmando.local")
    a, b = _pem(k4, c4, password="KeyPass1")
    assert client.post("/api/settings/server/certificate", headers=owner,
                       files={"certificate": ("c.crt", a), "private_key": ("k", b)}).status_code == 400
    assert client.post("/api/settings/server/certificate", headers=owner, files={"certificate": ("c.crt", a), "private_key": ("k", b)},
                       data={"password": "KeyPass1"}).status_code == 200
    # switch to the uploaded certificate; certificate for another domain gives a warning
    r = client.put("/api/settings/server", headers=owner, json={**base, "domain": "gate.hlmando.local", "ssl_mode": "custom"})
    assert r.status_code == 200 and r.json()["warning"] is None
    r = client.put("/api/settings/server", headers=owner, json={**base, "domain": "other.example.com", "ssl_mode": "custom"})
    assert r.json()["warning"] and "does not cover" in r.json()["warning"]
    srv = client.get("/api/settings/server", headers=owner).json()
    assert srv["active_cert"]["mode"] == "custom"
    # remove uploaded certificate -> back to built-in; restore plain http for other tests
    assert client.delete("/api/settings/server/certificate", headers=owner).json()["ok"]
    assert config.load()["ssl_mode"] == "builtin"
    cfg = config.load()
    cfg.update({"https": False, "domain": "", "http_redirect_port": 0})
    config.save(cfg)


def test_iis_reverse_proxy_mode(client, owner):
    from app import config
    port = config.load()["port"]
    base = {"port": port, "https": True, "ssl_mode": "builtin", "http_redirect_port": 0, "domain": "gate.hlmando.local"}
    # proxy mode needs a domain and IP-address proxies; listen address must belong to this server
    assert client.put("/api/settings/server", headers=owner, json={**base, "domain": "", "proxy_mode": True}).status_code == 400
    assert client.put("/api/settings/server", headers=owner, json={**base, "proxy_mode": True, "trusted_proxies": "iis-box"}).status_code == 400
    assert client.put("/api/settings/server", headers=owner, json={**base, "proxy_mode": True, "host": "203.0.113.77"}).status_code == 400
    r = client.put("/api/settings/server", headers=owner,
                   json={**base, "proxy_mode": True, "host": "127.0.0.1", "trusted_proxies": "127.0.0.1; 10.0.0.5"})
    assert r.status_code == 200, r.text
    assert r.json()["new_url"] == "https://gate.hlmando.local/"
    cfg = config.load()
    assert cfg["proxy_mode"] and cfg["https"] is False and cfg["host"] == "127.0.0.1" and cfg["trusted_proxies"] == "127.0.0.1,10.0.0.5"
    srv = client.get("/api/settings/server", headers=owner).json()
    assert srv["proxy_mode"] and srv["url"] == "https://gate.hlmando.local/" and srv["active_cert"] is None
    wc = client.get("/api/settings/server/iis-web-config", headers=owner)
    assert wc.status_code == 200 and f'url="http://127.0.0.1:{port}/{{R:1}}"' in wc.text and "HTTP_X_FORWARDED_PROTO" in wc.text
    import xml.dom.minidom
    xml.dom.minidom.parseString(wc.content)  # valid XML
    cfg.update({"proxy_mode": False, "https": False, "host": "0.0.0.0", "domain": "", "trusted_proxies": "127.0.0.1"})
    config.save(cfg)
