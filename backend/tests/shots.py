"""DEV ONLY: capture screenshots of every screen for review and the user manual."""
import json
import os
import sqlite3
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

B = "http://127.0.0.1:8090"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/home/claude/gdt/docs/shots")
OUT.mkdir(parents=True, exist_ok=True)
DB = os.path.join(os.environ["GDT_DATA_DIR"], "gdt.db")


def q(sql, *a):
    con = sqlite3.connect(DB)
    r = con.execute(sql, a).fetchall()
    con.close()
    return r


def login(page, u, p):
    page.goto(B + "/login")
    page.fill("input[name=username]", u)
    page.fill("input[name=password]", p)
    page.click("[data-testid=login-submit]")
    page.wait_for_load_state("networkidle")


def snap(page, name, full=False, wait=600):
    page.wait_for_timeout(wait)
    if full:
        vp = page.viewport_size
        h = page.evaluate("Math.max(document.documentElement.scrollHeight, document.body.scrollHeight)")
        page.set_viewport_size({"width": vp["width"], "height": min(int(h), 4000)})
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / f"{name}.png"))
        page.set_viewport_size(vp)
    else:
        page.screenshot(path=str(OUT / f"{name}.png"))


def logout(ctx):
    ctx.clear_cookies()


with sync_playwright() as p:
    br = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    d = br.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
    pg = d.new_page()
    pg.goto(B + "/login")
    snap(pg, "d_login")
    pg.fill("input[name=username]", "owner")
    pg.fill("input[name=password]", "Owner@1234")
    snap(pg, "d_login_filled", wait=200)
    pg.click("[data-testid=login-submit]")
    pg.wait_for_load_state("networkidle")
    snap(pg, "d_dashboard", wait=1200)
    snap(pg, "d_dashboard_full", full=True)
    inside = q("SELECT id FROM trips WHERE status='docking' ORDER BY id LIMIT 1")[0][0]
    exited = q("SELECT id FROM trips WHERE status='exited' AND gps_url<>'' ORDER BY id DESC LIMIT 1")[0][0]
    reg = q("SELECT id, code FROM trips WHERE status='registered' ORDER BY id LIMIT 1")[0]
    waiting = q("SELECT id, code FROM trips WHERE status='inside' ORDER BY id LIMIT 1")[0]
    docked = q("SELECT id, code FROM trips WHERE status='docked' ORDER BY id LIMIT 1")[0]
    pg.goto(B + "/trips")
    snap(pg, "d_trips", wait=900)
    pg.goto(B + f"/trips/{inside}")
    snap(pg, "d_trip_detail", wait=1000)
    snap(pg, "d_trip_detail_full", full=True)
    pg.goto(B + f"/trips/{exited}")
    snap(pg, "d_trip_exited", wait=1000)
    pg.goto(B + f"/trips/{reg[0]}")
    snap(pg, "d_trip_registered", wait=1000)
    pg.goto(B + f"/trips/{reg[0]}/pass")
    snap(pg, "d_gatepass", wait=1000)
    pg.goto(B + "/register")
    pg.wait_for_load_state("networkidle")
    pg.fill("input[name=vehicle_no]", "TN 09 AB 2231")
    pg.select_option("select[name=vehicle_type]", "Truck - 12 wheeler")
    pg.fill("input[name=transporter]", "Sri Balaji Logistics")
    pg.fill("input[name=driver_name]", "Ramesh Kumar")
    pg.fill("input[name=driver_mobile]", "+91 98400 12345")
    pg.fill("input[name=driver_email]", "ramesh.k@sbl.in")
    pg.fill("input[name=po_ref]", "PO-45821")
    pg.fill("input[name=gps_url]", "https://gps.sbl-tracking.in/live/TN09AB2231")
    pg.fill("textarea[name=remarks]", "Raw material - 18 pallets, steel coils")
    snap(pg, "d_register", full=True)
    pg.goto(B + "/reports")
    pg.wait_for_load_state("networkidle")
    snap(pg, "d_reports", wait=1200)
    pg.select_option("[data-testid=report-kind]", "transporter")
    snap(pg, "d_reports_transporter", wait=1200)
    pg.select_option("[data-testid=report-kind]", "dock_utilisation")
    snap(pg, "d_reports_dock", wait=1200)
    for path, name in (("/docks", "d_docks"), ("/transporters", "d_transporters"), ("/users", "d_users"), ("/license", "d_license"),
                       ("/profile", "d_profile")):
        pg.goto(B + path)
        snap(pg, name, wait=900)
    pg.goto(B + "/users")
    pg.click("[data-testid=add-user]")
    pg.fill(".modal input[name=full_name]", "Lakshmi N")
    pg.fill(".modal input[name=username]", "security2")
    pg.select_option(".modal select[name=role]", "security")
    snap(pg, "d_user_add", wait=400)
    pg.keyboard.press("Escape")
    pg.goto(B + "/docks")
    pg.click("[data-testid=add-dock]")
    pg.fill(".modal input[name=code]", "D7")
    pg.fill(".modal input[name=name]", "Dock 7 - Outbound")
    snap(pg, "d_dock_add", wait=400)
    pg.keyboard.press("Escape")
    for tab in ("general", "branding", "app", "security", "notifications", "server", "database", "backup", "server-analytics",
                "db-analytics", "audit", "about"):
        pg.goto(B + f"/settings/{tab}")
        snap(pg, f"d_settings_{tab}", wait=1500 if "analytics" in tab else 900)
    pg.goto(B + "/settings/server-analytics")
    snap(pg, "d_settings_server-analytics_full", full=True, wait=2500)
    pg.goto(B + "/settings/server")
    pg.wait_for_load_state("networkidle")
    pg.fill("input[name=domain]", "gate.hlmando.local")
    pg.fill("input[name=port]", "443")
    pg.click(".toggle:has-text('Use HTTPS')")
    snap(pg, "d_settings_ssl_builtin", full=True, wait=500)
    pg.click("label.check:has-text('My SSL certificate')")
    pg.set_input_files("input[name=certificate]", "/tmp/gdtssl/gate.crt")
    pg.set_input_files("input[name=private_key]", "/tmp/gdtssl/gate.key")
    pg.click("[data-testid=upload-cert]")
    pg.wait_for_timeout(1200)
    pg.fill("input[name=http_redirect_port]", "80")
    snap(pg, "d_settings_ssl_custom", full=True, wait=600)
    pg.goto(B + "/settings/db-analytics")
    snap(pg, "d_settings_db-analytics_full", full=True, wait=1500)
    pg.goto(B + f"/trips/{reg[0]}")
    pg.click("button:has-text('Cancel pass')")
    pg.fill(".modal input", "Vehicle not coming today")
    snap(pg, "d_cancel_modal", wait=300)
    pg.keyboard.press("Escape")

    # security on desktop scan console
    d2 = br.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
    s = d2.new_page()
    login(s, "security1", "Secure2026")
    snap(s, "d_scan_security", wait=900)
    s.fill("[data-testid=scan-input]", reg[1])
    snap(s, "d_scan_security_result", wait=900, full=True)
    d2.close()
    d3 = br.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
    k = d3.new_page()
    login(k, "dock1", "Dock2026x")
    k.fill("[data-testid=scan-input]", waiting[1])
    k.wait_for_timeout(700)
    k.click("[data-testid=dock-D1]")
    snap(k, "d_scan_dock_start", wait=500, full=True)
    k.fill("[data-testid=scan-input]", docked[1])
    snap(k, "d_scan_dock_exit", wait=900, full=True)
    d3.close()

    # mobile
    m = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = m.new_page()
    mp.goto(B + "/login")
    snap(mp, "m_login", wait=800)
    snap(mp, "m_login_full", full=True)
    login(mp, "owner", "Owner@1234")
    snap(mp, "m_dashboard", wait=1200)
    snap(mp, "m_dashboard_full", full=True)
    mp.click("[data-testid=menu-toggle]")
    snap(mp, "m_menu", wait=500)
    mp.goto(B + f"/trips/{inside}")
    snap(mp, "m_trip_detail", wait=1000)
    mp.goto(B + "/trips")
    snap(mp, "m_trips", wait=900)
    mp.goto(B + "/register")
    snap(mp, "m_register", wait=900)
    m.close()
    m2 = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = m2.new_page()
    login(mp, "security1", "Secure2026")
    snap(mp, "m_scan_security", wait=900)
    mp.fill("[data-testid=scan-input]", reg[1])
    snap(mp, "m_scan_security_result", wait=900, full=True)
    m2.close()
    br.close()
print("done", len(list(OUT.glob("*.png"))))
