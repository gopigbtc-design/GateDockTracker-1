"""Browser end-to-end test of the web application (desktop + mobile). Run against a dev server on :8090.

python tests/e2e_web.py
"""
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get("BASE", "http://127.0.0.1:8090")
ROOT = Path(__file__).resolve().parent.parent
errors: list[str] = []
passed: list[str] = []


def step(name):
    print(f"  ✓ {name}", flush=True)
    passed.append(name)


def attach(page, tag):
    page.on("console", lambda m: m.type == "error" and not re.search(r"status of 4\d\d", m.text)
            and errors.append(f"[{tag}] console: {m.text}"))
    page.on("pageerror", lambda e: errors.append(f"[{tag}] pageerror: {e}"))
    page.on("response", lambda r: r.status >= 500 and errors.append(f"[{tag}] HTTP {r.status} {r.url}"))


def login(page, user, pw):
    page.goto(BASE + "/login")
    page.fill("input[name=username]", user)
    page.fill("input[name=password]", pw)
    page.click("[data-testid=login-submit]")
    page.wait_for_load_state("networkidle")


def logout(page):
    page.click("[data-testid=profile-btn]")
    page.click("[data-testid=logout]")
    expect(page.locator("[data-testid=login-submit]")).to_be_visible()


def toast(page, text):
    expect(page.locator(".toast").filter(has_text=re.compile(text, re.I)).first).to_be_visible(timeout=8000)


def keygen(request_code):
    out = subprocess.run([sys.executable, str(ROOT / "tests" / "dev_server.py"), "keygen", request_code],
                         capture_output=True, text=True, env=os.environ, check=True).stdout.split()
    return out[0], out[1]


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        page = ctx.new_page()
        attach(page, "desktop")

        # ---------------- login page ----------------
        page.goto(BASE + "/")
        expect(page).to_have_url(re.compile("/login"))
        expect(page.locator("text=Install the app")).to_be_visible()
        page.click("[data-testid=install-btn]")
        expect(page.locator(".alert-info")).to_be_visible()
        step("login page shows PWA install card and help")
        page.fill("input[name=username]", "owner")
        page.fill("input[name=password]", "wrong")
        page.click("[data-testid=login-submit]")
        expect(page.locator(".alert-error")).to_contain_text("Incorrect")
        step("wrong password shows error")
        page.click("button[aria-label='Show password']")
        expect(page.locator("input[name=password]")).to_have_attribute("type", "text")
        step("show/hide password toggle works")

        login(page, "owner", "Owner@1234")
        expect(page.locator(".banner.red")).to_be_visible()
        step("unlicensed banner visible for owner")

        # ---------------- license activation through UI ----------------
        page.click(".banner.red a")
        expect(page).to_have_url(re.compile("/license"))
        code = page.locator("[data-testid=request-code]").inner_text().strip()
        assert len(code.replace("-", "")) == 40, code
        page.click("text=Refresh activation code")
        page.click(".modal .btn.primary")
        toast(page, "New activation code")
        code2 = page.locator("[data-testid=request-code]").inner_text().strip()
        assert code2 != code
        step("offline request code shown and refresh gives a new code")
        lk, ak = keygen(code2)
        page.fill("input[name=license_key]", lk.lower())
        page.fill("textarea[name=activation_key]", ak)
        page.click("[data-testid=activate-offline]")
        toast(page, "License activated")
        expect(page.locator("text=Licensed — Standalone license")).to_be_visible()
        expect(page.locator(".banner.red")).to_have_count(0)
        step("offline activation via UI succeeds; banner removed")

        # ---------------- masters ----------------
        page.click("a.nav-link:has-text('Docks')")
        for i in range(1, 7):
            page.click("[data-testid=add-dock]")
            page.fill(".modal input[name=code]", f"D{i}")
            page.fill(".modal input[name=name]", f"Dock {i}" + (" - Inbound" if i <= 3 else " - Outbound"))
            page.click("[data-testid=save-dock]")
            toast(page, "Dock added")
        page.click("[data-testid=add-dock]")
        page.fill(".modal input[name=code]", "D1")
        page.fill(".modal input[name=name]", "dup")
        page.click("[data-testid=save-dock]")
        expect(page.locator(".modal .alert-error")).to_contain_text("already exists")
        page.click(".modal button[aria-label=Close]")
        expect(page.locator("table.tbl tbody tr")).to_have_count(6)
        step("docks: add 6, duplicate rejected, modal close works")
        page.click("table.tbl tbody tr:first-child button:has-text('Edit')")
        page.fill(".modal input[name=name]", "Dock 1 - Inbound A")
        page.click("[data-testid=save-dock]")
        toast(page, "Dock updated")
        step("docks: edit works")

        page.click("a.nav-link:has-text('Transporters')")
        for name in ("Sri Balaji Logistics", "VRL Transport", "Om Sai Carriers", "Ganesh Roadlines"):
            page.click("[data-testid=add-transporter]")
            page.fill(".modal input[name=name]", name)
            page.click("[data-testid=save-transporter]")
            toast(page, "Transporter saved")
        step("transporters: add 4")

        page.click("a.nav-link:has-text('Users')")
        for uname, full, role in (("operator1", "Priya Raman", "operator"), ("security1", "Suresh Kumar", "security"),
                                  ("dock1", "Arun Prakash", "dock"), ("admin1", "Karthik S", "admin"), ("viewer1", "Meena V", "viewer")):
            page.click("[data-testid=add-user]")
            page.fill(".modal input[name=full_name]", full)
            page.fill(".modal input[name=username]", uname)
            page.select_option(".modal select[name=role]", role)
            page.fill(".modal input[name=password]", "Welcome123")
            page.click("[data-testid=save-user]")
            toast(page, "User created")
        page.click("[data-testid=add-user]")
        page.fill(".modal input[name=full_name]", "Weak")
        page.fill(".modal input[name=username]", "weak1")
        page.fill(".modal input[name=password]", "abc")
        page.click("[data-testid=save-user]")
        expect(page.locator(".modal .alert-error")).to_be_visible()
        page.click(".modal .btn.ghost:has-text('Cancel')")
        step("users: create 5 roles; weak password rejected")
        row = page.locator("tr", has_text="viewer1")
        row.locator("button:has-text('Reset')").click()
        page.click(".modal .btn.primary:has-text('Reset')")
        expect(page.locator(".codebox")).to_be_visible()
        page.click(".modal .btn.primary:has-text('Done')")
        step("users: reset password shows temporary password")

        # ---------------- register vehicle ----------------
        page.click("a.nav-link:has-text('Register Vehicle')")
        page.click("[data-testid=save-trip]")
        expect(page.locator(".field-error").first).to_be_visible()
        step("register: required-field validation")
        page.fill("input[name=vehicle_no]", "tn 09 ab 2231")
        page.select_option("select[name=vehicle_type]", "Truck - 12 wheeler")
        page.fill("input[name=transporter]", "Sri Balaji Logistics")
        page.fill("input[name=driver_name]", "Ramesh Kumar")
        page.fill("input[name=driver_mobile]", "+91 98400 12345")
        page.fill("input[name=driver_email]", "ramesh.k@sbl.in")
        page.fill("input[name=po_ref]", "PO-45821")
        page.fill("input[name=gps_url]", "notaurl")
        page.click("[data-testid=save-trip]")
        expect(page.locator(".field-error", has_text="http")).to_be_visible()
        page.fill("input[name=gps_url]", "https://gps.example.com/track/TN09AB2231")
        expect(page.locator("a:has-text('Test')")).to_have_attribute("target", "_blank")
        page.fill("textarea[name=remarks]", "Raw material - 18 pallets, steel coils")
        page.click("[data-testid=save-trip]")
        expect(page).to_have_url(re.compile(r"/trips/\d+$"))
        toast(page, "Gate pass")
        gate_code = page.locator(".qr-box .code-big").inner_text().strip()
        assert re.fullmatch(r"\d{4}", gate_code), gate_code
        expect(page.locator(".qr-box img")).to_have_attribute("src", re.compile("^blob:"))
        gps = page.locator("[data-testid=gps-link]")
        expect(gps).to_have_attribute("target", "_blank")
        expect(gps).to_have_attribute("href", "https://gps.example.com/track/TN09AB2231")
        expect(page.locator("text=TN 09 AB 2231").first).to_be_visible()
        step(f"register: vehicle saved, gate code {gate_code}, QR shown, GPS link opens new tab")
        with ctx.expect_page() as newp:
            gps.click()
        newp.value.close()
        step("GPS button opens a new tab")
        trip_url = page.url
        page.click("text=Gate pass")
        expect(page.locator(".pass img.qr")).to_be_visible()
        page.click("text=Back")
        page.click("button:has-text('Extend')")
        page.click(".modal .btn.primary:has-text('Save')")
        toast(page, "Validity extended")
        page.click("button:has-text('Resend')")
        toast(page, "sent again")
        page.click("a:has-text('Edit')")
        page.fill("textarea[name=remarks]", "Raw material - 18 pallets, steel coils (2 trucks)")
        page.click("[data-testid=save-trip]")
        toast(page, "Changes saved")
        step("trip detail: gate pass print view, extend, resend, edit")

        # register + cancel second vehicle
        page.click("a.nav-link:has-text('Register Vehicle')")
        page.fill("input[name=vehicle_no]", "KA01C5520")
        page.fill("input[name=driver_name]", "Mahesh")
        page.fill("input[name=driver_mobile]", "9876543210")
        page.click("[data-testid=save-trip]")
        expect(page).to_have_url(re.compile(r"/trips/\d+$"))
        page.click("button:has-text('Cancel pass')")
        page.fill(".modal input", "Vehicle not coming")
        page.click(".modal .btn.danger")
        toast(page, "cancelled")
        expect(page.locator(".page-head .badge")).to_contain_text("Cancelled")
        step("cancel pass works")

        page.click("a.nav-link:has-text('Vehicles')")
        page.fill("input[aria-label=Search]", "TN 09")
        page.keyboard.press("Enter")
        expect(page.locator("table.tbl tbody tr")).to_have_count(1)
        page.click("button.btn.sm:has-text('Cancelled')")
        expect(page.locator("table.tbl tbody tr")).to_have_count(0)
        page.fill("input[aria-label=Search]", "")
        page.keyboard.press("Enter")
        page.click("button.btn.sm:has-text('All')")
        expect(page.locator("table.tbl tbody tr")).to_have_count(2)
        step("trips list: search and status filters")
        logout(page)

        # ---------------- security: first login must change password, then gate entry ----------------
        login(page, "security1", "Welcome123")
        expect(page).to_have_url(re.compile("/profile"))
        page.fill("input[name=current_password]", "Welcome123")
        page.fill("input[name=new_password]", "Secure2026")
        page.fill("input[name=confirm]", "Secure2026")
        page.click("[data-testid=change-pw]")
        toast(page, "Password changed")
        page.goto(BASE + "/")
        expect(page).to_have_url(re.compile("/scan"))
        expect(page.locator("a.nav-link:has-text('Dashboard')")).to_have_count(0)
        step("security: forced password change, lands on gate scan, no dashboard menu")
        page.fill("[data-testid=scan-input]", "0000")
        expect(page.locator(".alert-error")).to_be_visible()
        step("security: invalid code shows error")
        for d in gate_code:
            page.click(f".keypad button[aria-label='{d}']")
        expect(page.locator("[data-testid=scan-action]")).to_have_text(re.compile("Confirm Gate Entry"))
        page.click("[data-testid=scan-action]")
        toast(page, "Gate Entry")
        expect(page.locator(".result .badge")).to_contain_text("Inside")
        step("security: keypad entry + confirm gate entry")
        expect(page.locator("[data-testid=scan-input]")).to_have_value("")
        page.fill("[data-testid=scan-input]", gate_code)
        expect(page.locator(".result")).to_contain_text("Gate entry is already logged")
        expect(page.locator("[data-testid=scan-action]")).to_have_count(0)
        step("security: cannot do dock actions (hint shown)")
        logout(page)

        # ---------------- dock staff ----------------
        login(page, "dock1", "Welcome123")
        page.fill("input[name=current_password]", "Welcome123")
        page.fill("input[name=new_password]", "Dock2026x")
        page.fill("input[name=confirm]", "Dock2026x")
        page.click("[data-testid=change-pw]")
        toast(page, "Password changed")
        page.goto(BASE + "/scan")
        page.fill("[data-testid=scan-input]", gate_code)
        expect(page.locator("[data-testid=scan-action]")).to_have_text(re.compile("Start Docking"))
        page.click("[data-testid=scan-action]")
        expect(page.locator(".alert-error")).to_contain_text("Select the dock")
        page.click("[data-testid=dock-D3]")
        page.click("[data-testid=scan-action]")
        toast(page, "Start Docking")
        page.click("[data-testid=scan-next]")
        expect(page.locator("[data-testid=scan-action]")).to_have_text(re.compile("End Docking"))
        page.click("[data-testid=scan-action]")
        toast(page, "End Docking")
        page.click("[data-testid=scan-next]")
        page.click("[data-testid=scan-action]")
        toast(page, "Gate Exit")
        expect(page.locator(".result .badge")).to_contain_text("Exited")
        page.click("[data-testid=scan-new]")
        expect(page.locator("[data-testid=scan-input]")).to_have_value("")
        step("dock: select dock, start, end, gate exit, new scan")
        logout(page)

        # ---------------- owner: dashboard, reports, settings ----------------
        login(page, "owner", "Owner@1234")
        expect(page).to_have_url(re.compile("/dashboard"))
        expect(page.locator(".kpi").first).to_be_visible()
        expect(page.locator(".dock")).to_have_count(6)
        page.click("[data-testid=dash-refresh]")
        step("dashboard: KPIs and 6 dock tiles")
        page.click("a.nav-link:has-text('Reports')")
        for kind in ("turnaround", "dock_utilisation", "transporter", "gate_register", "overstay", "registrations"):
            page.select_option("[data-testid=report-kind]", kind)
            page.wait_for_load_state("networkidle")
            expect(page.locator(".card-head h2").last).not_to_have_text("Report")
        page.select_option("[data-testid=report-kind]", "turnaround")
        page.click("button:has-text('Today')")
        page.click("[data-testid=run-report]")
        expect(page.locator("table.tbl tbody tr")).to_have_count(1)
        with page.expect_download() as dl:
            page.click("[data-testid=export-xlsx]")
        assert dl.value.suggested_filename.endswith(".xlsx")
        with page.expect_download() as dl2:
            page.click("button:has-text('CSV')")
        assert dl2.value.suggested_filename.endswith(".csv")
        step("reports: all 6 run; Excel and CSV download")

        page.click("a.nav-link:has-text('Settings')")
        tabs = ["General", "Branding", "App install", "Security", "Notifications", "Server", "Database", "Backup",
                "Server analytics", "DB analytics", "Audit log", "About"]
        for t in tabs:
            page.click(f".tab:has-text('{t}')")
            page.wait_for_load_state("networkidle")
            expect(page.locator(".spinner")).to_have_count(0, timeout=10000)
        step("settings: all 12 tabs open without errors")
        page.click(".tab:has-text('General')")
        page.fill("input[name=plant_name]", "Chennai Plant")
        page.click("[data-testid=settings-save]")
        toast(page, "Settings saved")
        expect(page.locator(".topbar .plant span")).to_contain_text("Chennai Plant")
        step("settings: general save updates top bar")
        page.click(".tab:has-text('Branding')")
        expect(page.locator(".logo-tile")).to_have_count(1)
        expect(page.locator(".logo-tile")).to_contain_text("Client logo")
        logo = str(ROOT / "assets" / "client_logo.png")
        page.set_input_files("[data-testid=upload-logo] input", logo)
        toast(page, "Client logo updated")
        page.click(".logo-tile button:has-text('Default')")
        toast(page, "Default client logo restored")
        step("settings: branding shows only the client logo; upload and restore work")
        page.click(".tab:has-text('App install')")
        page.click(".toggle:has(input)")
        toast(page, "Settings saved")
        page.click(".toggle:has(input)")
        toast(page, "Settings saved")
        step("settings: PWA install toggle off/on")
        page.click(".tab:has-text('Database')")
        page.click("[data-testid=db-test]")
        expect(page.locator(".alert-ok")).to_contain_text("Connected")
        page.click("label.check:has-text('Microsoft SQL Server')")
        page.fill("input[name=server]", "127.0.0.1")
        page.fill("input[name=db_username]", "sa")
        page.fill("input[name=db_password]", "x")
        page.click("[data-testid=db-test]")
        expect(page.locator(".alert-error")).to_contain_text("failed")
        step("settings: database test (SQLite ok, unreachable SQL Server reported)")
        page.click(".tab:has-text('Backup')")
        page.click("[data-testid=backup-now]")
        toast(page, "Backup created")
        step("settings: backup now")
        page.click(".tab:has-text('Server analytics')")
        expect(page.locator("text=Slowest API endpoints")).to_be_visible()
        page.click(".tab:has-text('DB analytics')")
        page.click("[data-testid=db-optimise]")
        toast(page, "optimised")
        step("settings: server + DB analytics render, optimise works")
        page.click(".tab:has-text('Server')")
        expect(page.locator("input[name=port]")).to_have_value("8090")
        step("settings: server tab shows port")
        import tempfile
        td = tempfile.mkdtemp()
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", f"{td}/g.key", "-out", f"{td}/g.crt",
                        "-days", "400", "-subj", "/CN=gate.hlmando.local", "-addext", "subjectAltName=DNS:gate.hlmando.local"],
                       capture_output=True, check=True)
        page.fill("input[name=domain]", "gate.hlmando.local")
        expect(page.locator(".addr-preview b")).to_contain_text("http://gate.hlmando.local:8090/")
        page.click(".toggle:has-text('Use HTTPS')")
        expect(page.locator(".addr-preview b")).to_contain_text("https://gate.hlmando.local:8090/")
        expect(page.locator("text=Built-in certificate").first).to_be_visible()
        page.click("label.check:has-text('My SSL certificate')")
        page.set_input_files("input[name=certificate]", f"{td}/g.crt")
        page.set_input_files("input[name=private_key]", f"{td}/g.crt")
        page.click("[data-testid=upload-cert]")
        expect(page.locator(".alert-error")).to_contain_text("private key")
        page.set_input_files("input[name=private_key]", f"{td}/g.key")
        page.click("[data-testid=upload-cert]")
        toast(page, "Certificate uploaded")
        expect(page.locator(".cert-box").first).to_contain_text("Matches the domain")
        page.fill("input[name=http_redirect_port]", "8090")
        page.click("[data-testid=apply-server]")
        page.click(".modal .btn.primary")
        toast(page, "different from the main port")
        page.click("button:has-text('Remove uploaded certificate')")
        page.click(".modal .btn.danger")
        toast(page, "Removed")
        step("settings: domain + HTTPS preview, SSL certificate upload/validate/remove, redirect-port check")
        page.click("label.check:has-text('Published through IIS')")
        expect(page.locator("text=HTTPS / SSL")).to_have_count(0)
        expect(page.locator(".addr-preview")).to_contain_text("https://gate.hlmando.local/")
        expect(page.locator(".addr-preview")).to_contain_text("http://127.0.0.1:8090/")
        expect(page.locator("select[name=host]")).to_have_value("127.0.0.1")
        with page.expect_download() as wc:
            page.click("[data-testid=iis-config]")
        assert wc.value.suggested_filename == "web.config"
        assert "R:1" in Path(wc.value.path()).read_text()
        page.fill("input[name=domain]", "")
        page.click("[data-testid=apply-proxy]")
        page.click(".modal .btn.primary")
        toast(page, "Enter the domain name")
        page.click("label.check:has-text('serves the address directly')")
        expect(page.locator("text=HTTPS / SSL")).to_have_count(1)
        step("settings: IIS reverse-proxy mode (listen address, web.config download, domain required)")
        page.click("[data-testid=menu-toggle]")
        expect(page.locator(".shell.collapsed")).to_have_count(1)
        page.click("[data-testid=menu-toggle]")
        step("sidebar collapse/expand")
        page.goto(trip_url)
        expect(page.locator(".timeline li")).to_have_count(8)
        step("trip timeline shows all events")
        logout(page)

        # admin restrictions
        login(page, "admin1", "Welcome123")
        page.fill("input[name=current_password]", "Welcome123")
        page.fill("input[name=new_password]", "Admin2026x")
        page.fill("input[name=confirm]", "Admin2026x")
        page.click("[data-testid=change-pw]")
        toast(page, "Password changed")
        page.goto(BASE + "/settings")
        expect(page.locator(".tab")).to_have_count(2)
        page.goto(BASE + "/users")
        page.click("[data-testid=add-user]")
        opts = page.locator(".modal select[name=role] option").all_inner_texts()
        assert "Owner" not in opts and "Administrator" not in opts, opts
        page.click(".modal .btn.ghost:has-text('Cancel')")
        step("admin: limited settings tabs, cannot create owner/admin")
        logout(page)

        # ---------------- mobile viewport ----------------
        m = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        mp = m.new_page()
        attach(mp, "mobile")
        login(mp, "operator1", "Welcome123")
        mp.fill("input[name=current_password]", "Welcome123")
        mp.fill("input[name=new_password]", "Oper2026x")
        mp.fill("input[name=confirm]", "Oper2026x")
        mp.click("[data-testid=change-pw]")
        toast(mp, "Password changed")
        mp.goto(BASE + "/dashboard")
        expect(mp.locator(".sidebar")).not_to_be_in_viewport()
        mp.click("[data-testid=menu-toggle]")
        expect(mp.locator(".sidebar")).to_be_in_viewport()
        mp.click("a.nav-link:has-text('Vehicles')")
        expect(mp.locator(".sidebar")).not_to_be_in_viewport()
        expect(mp.locator("table.tbl tbody tr").first).to_be_visible()
        w = mp.evaluate("document.documentElement.scrollWidth")
        assert w <= 392, f"horizontal overflow on mobile: {w}"
        mp.click("[data-testid=menu-toggle]")
        mp.click("a.nav-link:has-text('Register Vehicle')")
        mp.fill("input[name=vehicle_no]", "AP16T4402")
        mp.fill("input[name=driver_name]", "Venkat")
        mp.fill("input[name=driver_mobile]", "9123456780")
        mp.click("[data-testid=save-trip]")
        expect(mp).to_have_url(re.compile(r"/trips/\d+$"))
        w = mp.evaluate("document.documentElement.scrollWidth")
        assert w <= 392, f"horizontal overflow on trip detail: {w}"
        step("mobile: drawer opens/closes, list as cards, register works, no horizontal overflow")
        m.close()
        browser.close()


if __name__ == "__main__":
    t0 = time.time()
    try:
        run()
    except Exception as e:  # noqa: BLE001
        errors.append(f"FAILED: {type(e).__name__}: {e}")
    ignored = [e for e in errors if "401" in e]  # expected after sign-out
    real = [e for e in errors if e not in ignored]
    print(f"\n{len(passed)} checks passed in {time.time() - t0:.0f}s")
    for e in real:
        print("  ✗", e[:400])
    sys.exit(1 if real else 0)
