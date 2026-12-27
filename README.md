# Gate & Dock Tracker

Third-party vehicle gate entry and dock time tracking, built for HL Mando Anand India Private Limited by iSENS.
© 2026 GB TECH CORP.

| Part | Technology | Folder |
|---|---|---|
| Server + REST API | Python 3.12, FastAPI, SQLAlchemy, Uvicorn | `backend/` |
| Web application (desktop + mobile, installable PWA) | React 18 + Vite, vite-plugin-pwa | `frontend/` |
| Android POS app (security + dock in one app) | Flutter (Android only) | `mobile/` |
| Windows packaging (service, installer, updates) | PyInstaller + Inno Setup 6 | `packaging/` |
| Automated builds (setup .exe and .apk) | GitHub Actions | `.github/workflows/build.yml` |

Database: **SQLite** (built in) or **Microsoft SQL Server** (pure-Python `pymssql` driver; no ODBC driver to install).
The owner chooses it in the installer and can switch later in **Settings ▸ Database** (with optional data copy).

## How it works

1. The office registers a vehicle (vehicle, driver, trip, **GPS tracking URL**). A unique 4-digit gate code and its QR code are issued.
2. The gate pass (QR + code) is e-mailed to the driver through the internal mail server, and can always be printed or shown on screen. (WhatsApp / SMS will be added when the gateway APIs are available.)
3. Security scans the QR (POS scan engine) or keys in the code → **gate entry**.
4. Dock staff scan the same code → **dock start** (select dock) → **dock end** → **gate exit**.
5. Waiting, dock, post-dock and total turnaround times are calculated; dashboard and reports update live.

Roles: Owner, Administrator, Logistics Operator, Security, Dock Staff, Viewer.

## Build the Windows installer

### Option A – GitHub Actions (recommended, no tools needed locally)
Push this folder to a GitHub repository. The **Build** workflow produces two artifacts:
* `GateDockTracker-Setup` → `GateDockTracker-Setup-1.0.0.exe`
* `GateDock-Android-APK` → `app-release.apk`

The licensing values (application ID `07PAZ-1NGC4`, public key) are already compiled in; no secrets are needed.

### Option B – on a Windows build PC
Install Python 3.12 (x64), Node.js 20 and Inno Setup 6, then:
```bat
packaging\build_windows.bat
```
Output: `dist\GateDockTracker-Setup-1.0.0.exe` – one self-contained installer (Python runtime, web app and all
libraries inside). The customer PC needs no other software and no internet.

## Install / update / uninstall (customer PC or server)
* **Install**: run the setup as administrator → choose folder, **port** (checked for conflicts), **HTTPS**, **database**
  (SQLite or SQL Server, connection is tested) and the **owner account**. The installer creates the Windows service
  `GateDockTracker` (automatic start, auto-restart on failure), opens the port in Windows Firewall and adds Start-menu shortcuts.
* **Update**: run a newer setup. It stops the service, replaces the program files, keeps all data and settings and
  upgrades the database schema at start-up. Listed in *Settings ▸ Apps* with the version number.
* **Uninstall**: *Settings ▸ Apps ▸ Gate & Dock Tracker*. Removes the service and firewall rule and asks whether to keep the data folder.
* Data folder: `C:\ProgramData\GateDockTracker` (config, SQLite database, backups, logs, certificates).
* **Settings ▸ Server** (the service restarts itself after Apply):
  * **Domain name** mapping (e.g. `gate.hlmando.local`; IT adds the DNS A-record) and **port** (443 = no port in the address).
  * **HTTPS / SSL**: built-in certificate (local CA, root certificate downloadable for devices) or **upload your own**
    certificate – `.pfx/.p12` + password or `.crt/.pem` + `.key` (optionally encrypted). Key match, expiry and domain
    coverage (incl. wildcards) are checked; expiry warnings 30 days ahead.
  * Optional **HTTP → HTTPS redirect** port (e.g. 80).
  * **Publishing through IIS** (several apps sharing port 443): reverse-proxy mode trusts `X-Forwarded-*` from the
    configured proxy IPs (real user IP in the audit log), listen address (e.g. 127.0.0.1 only), and a ready
    **IIS web.config** download (URL Rewrite + ARR). Step-by-step IIS setup is in the user manual, section 10.7.
* Recovery: `"C:\Program Files\GateDockTracker\GateDockTracker.exe" reset-owner --username owner --password NewPass123` (as administrator).

## Licensing (standalone model)
Implemented in `backend/app/licensing/` following *License Integration Prompt* (Crockford Base32 codes, Ed25519,
online activation against `https://hive.gbtechcorp.cloud/api/v1`, offline request code ↔ activation key, license-file
import, clock-rollback protection, 30-day renewal banner, read-only mode after expiry, deactivate).
Values from the integration prompt: application ID `07PAZ-1NGC4`, Ed25519 public key compiled in, 7-day online re-check / offline grace, 30-day request-code validity, standalone model, Windows target.
Confirm with the licensing panel during the first activation: (1) the application ID is normalised with the Crockford rule of section 4 (`07PAZ-1NGC4` → `07PAZ1NGC4`) for the fingerprint and request code, and (2) the edition number of `standalone` in offline keys is 4.
The project contains only the public key; `backend/tests/vendor_sim.py` is a **test-only** simulator and is excluded from the build.

## Android POS app
Built by the workflow (or locally: `cd mobile && flutter create --platforms android --org com.isens --project-name gatedock . && python3 tool/patch_android.py && flutter pub get && dart run flutter_launcher_icons && flutter build apk --release`).
* Server URL is entered on the first screen (HTTPS servers with the built-in certificate are trusted by fingerprint after confirmation).
* Security and dock staff sign in to the same app; the screens follow the role.
* Scan engine: keyboard (wedge) mode and broadcast mode (Sunmi, Urovo, iData, Newland, Honeywell, Zebra DataWedge…; custom action/extra in app settings). On-screen keypad to key in the 4-digit code.
* The APK is signed with the Flutter debug key. For Play-style distribution sign it with your key: `apksigner sign --ks my.jks app-release.apk`.

## Development
```bash
cd backend && pip install -r requirements-dev.txt && python -m pytest          # 35 API + licensing tests
cd frontend && npm install && npm run build                                      # outputs to backend/web
cd backend && python gdt_server.py configure --port 8090 --owner-user owner --owner-password Owner@1234
python gdt_server.py run                                                         # http://localhost:8090
python tests/e2e_web.py                                                          # 35-step browser test (needs a dev server, see tests/dev_server.py)
```

## Security summary
bcrypt password hashes, JWT sessions with server-side revocation (token version), configurable session timeout,
password policy, account lock-out and per-IP login throttling, role-based access on every endpoint, audit log,
strict security headers + Content-Security-Policy, input validation (GPS links restricted to http/https and opened with
`noopener`), encrypted storage of database and SMTP passwords, secret files restricted to SYSTEM + Administrators,
optional HTTPS with a locally generated CA, no external calls except the internal mail server and the (optional) online license check.
