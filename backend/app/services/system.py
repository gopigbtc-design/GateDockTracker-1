"""Database switching, backups, HTTPS certificates, schema migration and restart signalling."""
from __future__ import annotations

import datetime as dt
import ipaddress
import os
import re
import shutil
import socket
import sqlite3
import threading
import time
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from sqlalchemy import MetaData, insert, inspect, select, text
from sqlalchemy.engine import Engine

from .. import config
from ..db import Base, engine, make_engine

SCHEMA_VERSION = 1
RESTART_EXIT_CODE = 3


# ---------------- schema ----------------
def migrate(eng: Engine | None = None) -> None:
    """Create tables and apply incremental upgrades. Safe to run on every start / update."""
    from .. import models  # noqa: F401  (register models)
    eng = eng or engine()
    Base.metadata.create_all(eng)
    insp = inspect(eng)
    cols = {c["name"] for c in insp.get_columns("trips")}
    with eng.begin() as c:
        # example of a future upgrade step: add column if missing
        if "gps_url" not in cols:
            c.execute(text("ALTER TABLE trips ADD gps_url NVARCHAR(500) DEFAULT ''" if eng.dialect.name == "mssql"
                           else "ALTER TABLE trips ADD gps_url VARCHAR(500) DEFAULT ''"))
        cur = c.execute(text("SELECT MAX(version) FROM schema_version")).scalar()
        if not cur or cur < SCHEMA_VERSION:
            c.execute(text("INSERT INTO schema_version (version, applied_at) VALUES (:v, :t)"),
                      {"v": SCHEMA_VERSION, "t": dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)})


# ---------------- database switching ----------------
def test_connection(dbcfg: dict) -> tuple[bool, str]:
    try:
        eng = make_engine(dbcfg, instrument=False)
        t0 = time.perf_counter()
        with eng.connect() as c:
            ver = c.execute(text("SELECT @@VERSION" if eng.dialect.name == "mssql" else "SELECT sqlite_version()")).scalar()
        ms = (time.perf_counter() - t0) * 1000
        eng.dispose()
        return True, f"Connected in {ms:.0f} ms. {str(ver).splitlines()[0][:120]}"
    except Exception as e:  # noqa: BLE001
        return False, f"Connection failed: {str(e).splitlines()[0][:300]}"


def copy_data(src: Engine, dst: Engine) -> dict:
    """Copy all application tables from src to dst (dst tables are emptied first)."""
    migrate(dst)
    order = [t for t in Base.metadata.sorted_tables]
    counts = {}
    with src.connect() as s, dst.begin() as d:
        for t in reversed(order):
            d.execute(t.delete())
        for t in order:
            rows = [dict(r._mapping) for r in s.execute(select(t))]
            ident = dst.dialect.name == "mssql" and bool(rows) and _has_identity(t)
            if ident:
                d.execute(text(f"SET IDENTITY_INSERT [{t.name}] ON"))
            for i in range(0, len(rows), 500):
                d.execute(insert(t), rows[i:i + 500])
            if ident:
                d.execute(text(f"SET IDENTITY_INSERT [{t.name}] OFF"))
            counts[t.name] = len(rows)
    return counts


def copy_users_and_settings(src: Engine, dst: Engine) -> dict:
    """For a new empty target database: copy users, docks, transporters and settings only."""
    migrate(dst)
    names = ["docks", "users", "transporters", "settings"]
    counts = {}
    with dst.connect() as c:
        has_users = c.execute(text("SELECT COUNT(*) FROM users")).scalar()
    if has_users:
        return {"note": "target already has users; nothing copied"}
    tables = {t.name: t for t in Base.metadata.sorted_tables}
    with src.connect() as s, dst.begin() as d:
        for n in names:
            t = tables[n]
            rows = [dict(r._mapping) for r in s.execute(select(t))]
            ident = dst.dialect.name == "mssql" and bool(rows) and _has_identity(t)
            if ident:
                d.execute(text(f"SET IDENTITY_INSERT [{t.name}] ON"))
            if rows:
                d.execute(insert(t), rows)
            if ident:
                d.execute(text(f"SET IDENTITY_INSERT [{t.name}] OFF"))
            counts[n] = len(rows)
    return counts


def _has_identity(t) -> bool:
    pk = list(t.primary_key.columns)
    return len(pk) == 1 and pk[0].type.python_type is int


# ---------------- backups (SQLite) ----------------
def backup_dir() -> Path:
    p = config.data_dir() / "backups"
    p.mkdir(exist_ok=True)
    return p


def sqlite_backup(dest: Path | None = None) -> Path:
    eng = engine()
    if eng.dialect.name != "sqlite":
        raise RuntimeError("Built-in backup is for SQLite. Use SQL Server backup jobs for MSSQL.")
    src_path = eng.url.database
    dest = dest or backup_dir() / f"gdt-{dt.datetime.now():%Y%m%d-%H%M%S}.db"
    src = sqlite3.connect(src_path)
    dst = sqlite3.connect(dest)
    with dst:
        src.backup(dst)
    dst.close()
    src.close()
    return dest


def prune_backups(keep: int) -> None:
    files = sorted(backup_dir().glob("gdt-*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    for f in files[keep:]:
        try:
            f.unlink()
        except OSError:
            pass


def list_backups() -> list[dict]:
    return [{"name": f.name, "size_mb": round(f.stat().st_size / 1024 ** 2, 2),
             "created": dt.datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="seconds")}
            for f in sorted(backup_dir().glob("gdt-*.db"), key=lambda p: p.stat().st_mtime, reverse=True)]


def restore_sqlite(upload: Path) -> None:
    con = sqlite3.connect(upload)
    try:
        ok = con.execute("PRAGMA integrity_check").fetchone()[0]
        names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        con.close()
    if ok != "ok" or not {"trips", "users", "settings"} <= names:
        raise ValueError("The file is not a valid Gate & Dock Tracker backup.")
    eng = engine()
    target = Path(eng.url.database)
    sqlite_backup(backup_dir() / f"gdt-before-restore-{dt.datetime.now():%Y%m%d-%H%M%S}.db")
    eng.dispose()
    for suffix in ("-wal", "-shm"):
        try:
            os.remove(str(target) + suffix)
        except OSError:
            pass
    shutil.copyfile(upload, target)


# ---------------- HTTPS certificates ----------------
def cert_paths() -> tuple[Path, Path, Path]:
    d = config.data_dir() / "certs"
    d.mkdir(exist_ok=True)
    return d / "ca.crt", d / "server.crt", d / "server.key"


def local_names() -> tuple[list[str], list[str]]:
    host = socket.gethostname()
    names = {host, "localhost"}
    try:
        names.add(socket.getfqdn())
    except OSError:
        pass
    ips = {"127.0.0.1"}
    try:
        import psutil
        for addrs in psutil.net_if_addrs().values():
            for a in addrs:
                if a.family == socket.AF_INET:
                    ips.add(a.address)
    except Exception:  # noqa: BLE001
        pass
    return sorted(names), sorted(ips)


def ensure_certs(extra_names: list[str] | None = None, force: bool = False) -> None:
    ca_crt, srv_crt, srv_key = cert_paths()
    ca_key_p = ca_crt.with_suffix(".key")
    now = dt.datetime.now(dt.timezone.utc)
    if force or not ca_crt.exists() or not ca_key_p.exists():
        ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, f"Gate Dock Tracker Local CA ({socket.gethostname()})")])
        ca = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(ca_key.public_key())
              .serial_number(x509.random_serial_number()).not_valid_before(now - dt.timedelta(days=1))
              .not_valid_after(now + dt.timedelta(days=3650))
              .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
              .add_extension(x509.KeyUsage(True, False, False, False, False, True, True, False, False), critical=True)
              .sign(ca_key, hashes.SHA256()))
        ca_key_p.write_bytes(ca_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                   serialization.NoEncryption()))
        config._restrict(ca_key_p)
        ca_crt.write_bytes(ca.public_bytes(serialization.Encoding.PEM))
        force = True
    if force or not srv_crt.exists() or not srv_key.exists():
        ca_key = serialization.load_pem_private_key(ca_key_p.read_bytes(), None)
        ca = x509.load_pem_x509_certificate(ca_crt.read_bytes())
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        names, ips = local_names()
        names += [n for n in (extra_names or []) if n and not _is_ip(n)]
        ips += [n for n in (extra_names or []) if _is_ip(n)]
        san = [x509.DNSName(n) for n in sorted(set(names))] + [x509.IPAddress(ipaddress.ip_address(i)) for i in sorted(set(ips))]
        cert = (x509.CertificateBuilder()
                .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, socket.gethostname())]))
                .issuer_name(ca.subject).public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - dt.timedelta(days=1)).not_valid_after(now + dt.timedelta(days=825))
                .add_extension(x509.SubjectAlternativeName(san), critical=False)
                .add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
                .sign(ca_key, hashes.SHA256()))
        srv_key.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                              serialization.NoEncryption()))
        config._restrict(srv_key)
        srv_crt.write_bytes(cert.public_bytes(serialization.Encoding.PEM) + ca.public_bytes(serialization.Encoding.PEM))


def _is_ip(s: str) -> bool:
    try:
        ipaddress.ip_address(s)
        return True
    except ValueError:
        return False


HOSTNAME_RE = re.compile(r"^(?=.{1,253}$)(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))*$")


def valid_domain(name: str) -> bool:
    return bool(name) and (bool(HOSTNAME_RE.match(name)) or _is_ip(name))


def _names(c: x509.Certificate) -> list[str]:
    try:
        san = c.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        return ([str(v) for v in san.get_values_for_type(x509.DNSName)] +
                [str(v) for v in san.get_values_for_type(x509.IPAddress)])
    except x509.ExtensionNotFound:
        cn = c.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
        return [cn[0].value] if cn else []


def name_matches(names: list[str], host: str) -> bool:
    host = (host or "").lower()
    for n in names:
        n = n.lower()
        if n == host:
            return True
        if n.startswith("*.") and host.count(".") >= 1 and host.split(".", 1)[1] == n[2:] and "." not in host.split(".", 1)[0]:
            return True
    return False


def describe_cert(path: Path, domain: str = "") -> dict:
    if not path.exists():
        return {"exists": False}
    pem = path.read_bytes()
    certs = x509.load_pem_x509_certificates(pem)
    c = certs[0]
    now = dt.datetime.now(dt.timezone.utc)
    names = _names(c)
    days = (c.not_valid_after_utc - now).days
    return {"exists": True, "subject": c.subject.rfc4514_string(), "issuer": c.issuer.rfc4514_string(),
            "self_signed": c.issuer == c.subject or "Gate Dock Tracker Local CA" in c.issuer.rfc4514_string(),
            "names": names, "valid_from": c.not_valid_before_utc.isoformat(), "valid_until": c.not_valid_after_utc.isoformat(),
            "days_left": days, "expired": days < 0, "chain_length": len(certs),
            "domain_ok": name_matches(names, domain) if domain else None,
            "sha256": c.fingerprint(hashes.SHA256()).hex(":").upper()}


def cert_info() -> dict:
    """Built-in (locally generated) server certificate."""
    return describe_cert(cert_paths()[1])


# ---- uploaded (company / CA-issued) certificate ----
def custom_cert_paths() -> tuple[Path, Path]:
    d = config.data_dir() / "certs"
    d.mkdir(exist_ok=True)
    return d / "custom.crt", d / "custom.key"


def active_cert_paths(cfg: dict) -> tuple[Path, Path]:
    if cfg.get("ssl_mode") == "custom":
        crt, key = custom_cert_paths()
        if crt.exists() and key.exists():
            return crt, key
    ensure_certs([cfg["domain"]] if cfg.get("domain") else None)
    _, crt, key = cert_paths()
    return crt, key


def active_cert_info(cfg: dict) -> dict:
    crt, _ = (custom_cert_paths() if cfg.get("ssl_mode") == "custom" else cert_paths()[1:])
    info = describe_cert(crt, cfg.get("domain", ""))
    info["mode"] = cfg.get("ssl_mode", "builtin")
    return info


def install_custom_cert(cert_data: bytes, key_data: bytes | None, password: str, domain: str = "") -> dict:
    """Validate and store a PFX/P12 or PEM certificate with its private key. Raises ValueError with a clear message."""
    from cryptography.hazmat.primitives.serialization import pkcs12
    pw = password.encode() if password else None
    key = None
    certs: list[x509.Certificate] = []
    if b"-----BEGIN" not in cert_data:
        try:  # PFX / P12
            k, c, extra = pkcs12.load_key_and_certificates(cert_data, pw)
        except ValueError as e:
            raise ValueError("Could not open the PFX file. Check the password.") from e
        if c is None or k is None:
            raise ValueError("The PFX file must contain the certificate and its private key.")
        key, certs = k, [c] + list(extra or [])
    else:
        try:
            certs = x509.load_pem_x509_certificates(cert_data)
        except ValueError as e:
            raise ValueError("The certificate file is not a valid PEM / CRT certificate.") from e
        key_src = key_data or (cert_data if b"PRIVATE KEY" in cert_data else None)
        if not key_src:
            raise ValueError("Upload the private key file (.key) for this certificate.")
        try:
            key = serialization.load_pem_private_key(key_src, pw)
        except TypeError as e:
            raise ValueError("The private key is password protected. Enter the password.") from e
        except ValueError as e:
            raise ValueError("The private key file is not valid or the password is wrong.") from e
    leaf = certs[0]
    # the certificate whose public key matches the private key goes first
    pub = key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    match = [c for c in certs if c.public_key().public_bytes(serialization.Encoding.DER,
                                                             serialization.PublicFormat.SubjectPublicKeyInfo) == pub]
    if not match:
        raise ValueError("The private key does not belong to this certificate.")
    leaf = match[0]
    chain = [leaf] + [c for c in certs if c is not leaf]
    now = dt.datetime.now(dt.timezone.utc)
    if leaf.not_valid_after_utc < now:
        raise ValueError(f"This certificate expired on {leaf.not_valid_after_utc:%d %b %Y}.")
    if leaf.not_valid_before_utc > now:
        raise ValueError(f"This certificate is valid only from {leaf.not_valid_before_utc:%d %b %Y}.")
    crt_p, key_p = custom_cert_paths()
    key_p.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                        serialization.NoEncryption()))
    config._restrict(key_p)
    crt_p.write_bytes(b"".join(c.public_bytes(serialization.Encoding.PEM) for c in chain))
    return describe_cert(crt_p, domain)


def remove_custom_cert() -> None:
    for p in custom_cert_paths():
        p.unlink(missing_ok=True)


# ---------------- restart ----------------
def request_restart(delay: float = 1.5) -> None:
    """Exit with RESTART_EXIT_CODE; the Windows service supervisor starts the server again."""
    def _go():
        time.sleep(delay)
        os._exit(RESTART_EXIT_CODE)
    threading.Thread(target=_go, daemon=True).start()
