"""Builds the Gate & Dock Tracker user manual (HTML -> PDF with headless Chrome)."""
from __future__ import annotations

import base64
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
SHOTS = HERE.parent / "shots"
ASSETS = HERE.parent.parent / "backend" / "assets"
VERSION = "1.0.0"


def data_uri(p: pathlib.Path) -> str:
    return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()


CLIENT = data_uri(ASSETS / "client_logo.png")
ISENS = data_uri(ASSETS / "isens_logo.png")
ISENS_W = data_uri(ASSETS / "isens_logo_white.png")
ICON = data_uri(HERE.parent.parent / "frontend" / "public" / "icons" / "icon-512.png")


def shot(name: str, caption: str, cls: str = "", crop: str = "") -> str:
    style = f' style="{crop}"' if crop else ""
    return (f'<figure class="shot {cls}"><div class="frame"><img src="../shots/{name}.png"{style}></div>'
            f'<figcaption>{caption}</figcaption></figure>')


def callouts(items: list[tuple[str, str]]) -> str:
    return '<ol class="callouts">' + "".join(f"<li><b>{a}</b> {b}</li>" for a, b in items) + "</ol>"


def tip(text: str, kind: str = "tip") -> str:
    label = {"tip": "TIP", "note": "NOTE", "warn": "IMPORTANT"}[kind]
    return f'<div class="box {kind}"><span>{label}</span><div>{text}</div></div>'


def steps(items: list[tuple[str, str]]) -> str:
    return '<div class="steps">' + "".join(
        f'<div class="st"><div class="n">{i}</div><div><b>{t}</b><p>{d}</p></div></div>' for i, (t, d) in enumerate(items, 1)) + "</div>"


def table(head: list[str], rows: list[list[str]], cls: str = "") -> str:
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="tbl {cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


# ------------------------------------------------------------------ mobile app renderings
def phone(title_html: str, body: str, appbar: bool = True, sub: str = "") -> str:
    bar = ""
    if appbar:
        bar = (f'<div class="m-bar"><div><b>{title_html}</b><span>{sub}</span></div>'
               '<div class="m-ic">⟳</div><div class="m-ic">⚙</div></div>')
    return f'<div class="phone"><div class="cam"></div><div class="scr">{bar}<div class="m-body">{body}</div></div></div>'


KEYPAD = '<div class="m-keys">' + "".join(f"<i>{k}</i>" for k in "123456789") + '<i>↺</i><i>0</i><i>⌫</i></div>'


def scan_card(code: str = "") -> str:
    val = f'<span class="m-code">{" ".join(code)}</span>' if code else '<span class="m-code ph">• • • •</span>'
    return (f'<div class="m-grad"><b class="m-gt">⌗ Scan QR or enter code</b><small>Press the scan key and point at the '
            f"driver's QR code.</small><div class=\"m-in\">{val}<em>Verify</em></div>{KEYPAD}</div>")


def m_setup() -> str:
    body = (f'<div class="m-grad tall"><img src="{ISENS_W}" class="m-wlogo"><b class="m-h1">Connect to server</b>'
            '<small>Enter the address of the Gate &amp; Dock Tracker server on your plant network.</small></div>'
            '<label class="m-lab">Server URL</label><div class="m-field">🖧 &nbsp;http://192.168.1.20:8090</div>'
            '<small class="m-mut">Ask the administrator for the address.</small>'
            '<div class="m-ok">✔ Connected to HL Mando Anand India Private Limited · Chennai Plant (v1.0.0)</div>'
            '<div class="m-btn">✓ &nbsp;Save &amp; continue</div><div class="m-btn out">Change address</div>')
    return phone("", body, appbar=False)


def m_login() -> str:
    body = (f'<div class="m-logos"><img src="{CLIENT}"><img src="{ISENS}"></div>'
            '<div class="m-grad"><b class="m-h1">Gate &amp; Dock</b><small>HL Mando Anand India Private Limited · Chennai Plant</small>'
            '<div class="m-pills"><span>Gate entry</span><span>Dock start</span><span>Dock end</span><span>Gate exit</span></div></div>'
            '<b class="m-h2">Sign in</b><div class="m-field">👤 &nbsp;security1</div><div class="m-field">🔒 &nbsp;••••••••••</div>'
            '<div class="m-btn">➜ &nbsp;Sign in</div><div class="m-row"><small class="m-mut">🖧 http://192.168.1.20:8090</small>'
            '<small class="m-link">Change server</small></div>')
    return phone("", body, appbar=False)


def m_sec_home(code: str = "", error: str = "") -> str:
    err = f'<div class="m-err">✖ {error}</div>' if error else ""
    body = (scan_card(code) + err +
            '<div class="m-chips"><span>entries today: 13</span><span>expected: 3</span></div>'
            "<b class=\"m-h3\">Today's gate entries</b>"
            '<div class="m-list"><div><b>TN 09 AB 2231</b><small>Ramesh Kumar · in 9:42 AM</small><em class="c-am">Inside · Waiting</em></div>'
            '<div><b>KA 01 C 5520</b><small>Mahesh · in 9:55 AM</small><em class="c-te">At Dock</em></div></div>')
    return phone("Gate Entry", body, sub="Suresh Kumar · Security")


def m_result(msg: str, hint: str, status: str, scls: str, action: str = "", ok: bool = True, extra: str = "",
             rows: list[tuple[str, str]] | None = None, title: str = "TN 09 AB 2231", next_btn: str = "") -> str:
    rows = rows or [("Vehicle", "<b class='big'>TN 09 AB 2231</b>"), ("Driver", "Ramesh Kumar"), ("Mobile", "+91 98400 12345"),
                    ("Transporter", "Sri Balaji Logistics"), ("Purpose", "Unloading · PO-45821")]
    kv = "".join(f"<div><span>{a}</span><span>{b}</span></div>" for a, b in rows)
    btn = f'<div class="m-btn">{action}</div>' if action else ""
    nb = f'<div class="m-btn">{next_btn}</div>' if next_btn else ""
    body = (f'<div class="m-card m-res"><i class="{"ok" if ok else "bad"}">{"✔" if ok else "✖"}</i><div><b>{msg}</b>'
            f'<small>{hint}</small></div></div><div class="m-card m-kv"><em class="{scls}">{status}</em>{kv}</div>'
            f'{extra}{btn}{nb}<div class="m-btn out">⌗ &nbsp;New scan</div>')
    return phone(f"← &nbsp;{title}", body)


def m_dock_home(code: str = "") -> str:
    body = ('<div class="m-card m-dock">▦ <div><small>My dock station</small><b>D3 · Dock 3 - Inbound</b></div><span>⌄</span></div>'
            + scan_card(code) +
            '<div class="m-chips"><span>waiting: 2</span><span>docking: 3</span><span>ready to exit: 2</span></div>'
            '<b class="m-h3">Vehicles on site</b><div class="m-list">'
            '<div><b>TN 09 AB 2231</b><small>No dock · on site 18 min</small><em class="c-am">Inside · Waiting</em></div>'
            '<div><b>AP 78 CD 9387</b><small>D5 · on site 1 h 52 m</small><em class="c-te">At Dock</em></div>'
            '<div><b>TN 12 JS 2064</b><small>D1 · on site 1 h 49 m</small><em class="c-vi">Dock Done</em></div></div>')
    return phone("Dock Station", body, sub="Arun Prakash · Dock staff")


def m_settings() -> str:
    body = ('<div class="m-card m-kv"><div><span>👤</span><span><b>Arun Prakash</b><br><small>@dock1 · dock</small></span></div>'
            '<div><span>Server</span><span>http://192.168.1.20:8090 ›</span></div></div><b class="m-h3">Scanner</b>'
            '<div class="m-card m-kv"><small class="m-mut">Works with the POS scan engine in keyboard and broadcast mode '
            '(Sunmi, Urovo, iData, Newland, Honeywell, Zebra…).</small>'
            '<div><span>On-screen keyboard</span><span class="m-sw">○</span></div>'
            '<div class="m-field sm">Broadcast action (optional)</div><div class="m-field sm">Data extra key (optional)</div>'
            '<div class="m-btn out">Save scanner settings</div><small class="m-mut">Test: press the scan key and scan any QR code.</small>'
            '<small>Broadcast received: 4827</small></div><div class="m-btn out red">⎋ &nbsp;Sign out</div>')
    return phone("← &nbsp;Settings", body)


def phones(*items: tuple[str, str]) -> str:
    return '<div class="phones">' + "".join(f'<figure>{p}<figcaption>{c}</figcaption></figure>' for p, c in items) + "</div>"


# ------------------------------------------------------------------ installer renderings
def wizard(title: str, sub: str, body: str, buttons: str = "< Back &nbsp;&nbsp; Next > &nbsp;&nbsp; Cancel") -> str:
    return (f'<div class="wiz"><div class="wz-t">Setup - Gate &amp; Dock Tracker<span>✕</span></div>'
            f'<div class="wz-h"><div><b>{title}</b><small>{sub}</small></div><img src="{ICON}"></div>'
            f'<div class="wz-b">{body}</div><div class="wz-f">{"".join(f"<i>{b}</i>" for b in buttons.split("&nbsp;&nbsp;"))}</div></div>')


# ------------------------------------------------------------------ diagrams
FLOW = """
<div class="flow">
  <div class="fl"><div class="fi">📝</div><b>1. Register</b><span>Office / Operator<br>Web app</span></div><i>→</i>
  <div class="fl"><div class="fi">📲</div><b>2. Gate pass</b><span>QR + 4-digit code<br>E-mail · print · screen</span></div><i>→</i>
  <div class="fl hl"><div class="fi">🛡</div><b>3. Gate entry</b><span>Security<br>Mobile app / POS</span></div><i>→</i>
  <div class="fl hl"><div class="fi">▶</div><b>4. Dock start / end</b><span>Dock staff<br>Mobile app / POS</span></div><i>→</i>
  <div class="fl hl"><div class="fi">⎋</div><b>5. Gate exit</b><span>Dock staff<br>Trip closed</span></div>
</div>"""

LIFE = """
<div class="life">
  <div><em class="c-bl">Registered</em><small>pass issued</small></div><i></i>
  <div><em class="c-am">Inside · Waiting</em><small>after gate entry</small></div><i></i>
  <div><em class="c-te">At Dock</em><small>after dock start</small></div><i></i>
  <div><em class="c-vi">Dock Done</em><small>after dock end</small></div><i></i>
  <div><em class="c-gr">Exited</em><small>after gate exit</small></div>
</div>
<div class="life2"><span><em class="c-gy">Cancelled</em> office cancelled the pass before entry</span>
<span><em class="c-rd">Expired</em> pass not used before its validity ended</span></div>"""

ARCH = f"""
<div class="arch">
  <div class="ar-col">
    <div class="ar-b"><b>Office PCs &amp; laptops</b><span>Browser or installed app (PWA)<br>Owner · Admin · Operator · Viewer</span></div>
    <div class="ar-b"><b>Control-room / phones</b><span>Browser / PWA<br>Dashboard · Reports</span></div>
  </div>
  <div class="ar-arrow">⇄<small>plant LAN / Wi-Fi<br>http(s)://server:port</small></div>
  <div class="ar-srv"><img src="{ICON}"><b>Gate &amp; Dock Tracker server</b><span>Windows PC or server · Windows service<br>Web app + API · SQLite or SQL Server<br>No internet required</span></div>
  <div class="ar-arrow">⇄<small>Wi-Fi</small></div>
  <div class="ar-col">
    <div class="ar-b"><b>Security POS device</b><span>Android app · scan engine<br>Gate entry</span></div>
    <div class="ar-b"><b>Dock POS devices</b><span>Android app · scan engine<br>Dock start · end · gate exit</span></div>
  </div>
</div>
<p class="center small mut">The internal mail server delivers the gate pass e-mail to drivers. WhatsApp / SMS delivery will be added in a later version.</p>"""


# ------------------------------------------------------------------ content
def build() -> str:
    S = []
    add = S.append

    add(f"""
<section class="cover">
  <div class="cv-top"><img src="{CLIENT}" class="cv-client"><img src="{ISENS}" class="cv-isens"></div>
  <div class="cv-mid">
    <div class="eyebrow">USER MANUAL · WEB &amp; MOBILE APPLICATION</div>
    <h1>Gate &amp; Dock Tracker</h1>
    <p class="cv-sub">Third-party vehicle gate entry and dock time tracking</p>
    <div class="cv-roles"><span>Owner</span><span>Administrator</span><span>Logistics Operator</span><span>Security</span><span>Dock Staff</span><span>Viewer</span></div>
  </div>
  <div class="cv-band">
    <div class="cv-band-in">
      <div><small>Prepared for</small><b>HL Mando Anand India Private Limited</b></div>
      <div><small>Software version</small><b>{VERSION}</b></div>
      <div><small>Document</small><b>User Manual, edition 1 · December 2026</b></div>
    </div>
    <img src="{ISENS_W}" class="cv-wlogo">
    <p class="cv-copy">© 2026 GB TECH CORP. All rights reserved.</p>
  </div>
</section>""")

    add("""
<section class="toc-page">
<div class="eyebrow">CONTENTS</div><h1>Contents</h1>
<ol class="toc">
<li><a href="#c1">Introduction</a><span>How the system works, roles, terms</span></li>
<li><a href="#c2">Getting started</a><span>Open the application, sign in, install the app, screen layout</span></li>
<li><a href="#c3">Quick guide by role</a><span>What each role does, step by step</span></li>
<li><a href="#c4">Registering vehicles (Logistics Operator)</a><span>Register, gate pass, GPS tracking, edit, cancel</span></li>
<li><a href="#c5">Gate entry (Security)</a><span>Mobile app on the POS device and web scan console</span></li>
<li><a href="#c6">Docking and gate exit (Dock Staff)</a><span>Dock start, dock end, gate exit</span></li>
<li><a href="#c7">Worked example</a><span>One vehicle from registration to exit</span></li>
<li><a href="#c8">Dashboard and reports</a><span>Live view, KPIs, reports and Excel export</span></li>
<li><a href="#c9">Administration</a><span>Docks, transporters, users and roles</span></li>
<li><a href="#c10">Owner settings</a><span>Branding, app install, security, notifications, server, database, backup</span></li>
<li><a href="#c11">Performance monitoring</a><span>Server analytics and database analytics</span></li>
<li><a href="#c12">License</a><span>Activation, renewal, deactivation</span></li>
<li><a href="#c13">Installation, updates and uninstall</a><span>For the IT team</span></li>
<li><a href="#c14">Troubleshooting and FAQ</a><span>Common messages and what to do</span></li>
</ol>
</section>""")

    # ---------------- 1 introduction
    add(f"""
<section class="chap" id="c1"><div class="chap-no">01</div><h1>Introduction</h1>
<p class="lead">Gate &amp; Dock Tracker records every third-party transport vehicle that comes to the plant: when it was registered,
when it entered the gate, when it started and finished at the dock, and when it left. From these four time stamps the system
calculates waiting time, dock time and total turnaround, and shows them live on the dashboard and in reports.</p>
<h2>The process in five steps</h2>{FLOW}
<p>Every trip has <b>one 4-digit gate code</b>. The QR code sent to the driver simply contains this code, so the security and
dock staff can either <b>scan the QR</b> with the POS scan engine or <b>key in the 4 digits</b> printed under the QR. The same code is used at every step.</p>
<h2>Vehicle status</h2>{LIFE}
<h2>Time calculations</h2>
{table(["Measure", "Calculated as", "Meaning"], [
        ["Waiting time", "Dock start − Gate entry", "How long the vehicle waited inside for a dock"],
        ["Dock time", "Dock end − Dock start", "Actual loading / unloading time"],
        ["Post-dock time", "Gate exit − Dock end", "Time to finish documents and leave"],
        ["Total turnaround", "Gate exit − Gate entry", "Total time on the premises"]])}
<h2>System rules</h2>
<ul class="dots">
<li>Gate entry is allowed only with a registered pass that is still valid.</li>
<li>The order is enforced: dock start only after gate entry, dock end after dock start, gate exit after dock end.</li>
<li>A dock can hold only one vehicle at a time. A busy dock cannot be selected.</li>
<li>A gate code is unique among all open passes. After gate exit (or cancel / expiry) the code is closed and cannot be reused for entry.</li>
<li>Security records gate entry only. Dock staff record dock start, dock end and gate exit.</li>
</ul>
<h2>System overview</h2>{ARCH}
<h2>User roles</h2>
{table(["Role", "Uses", "Can do"], [
        ["<b>Owner</b>", "Web", "Everything: settings, server, database, backup, license, performance monitoring, all users"],
        ["<b>Administrator</b>", "Web", "Registrations, docks, transporters, users (except owner / administrator), reports, audit log, scanning"],
        ["<b>Logistics Operator</b>", "Web", "Register vehicles, manage gate passes (resend, extend, edit, cancel), dashboard, reports"],
        ["<b>Security</b>", "Android app (or web scan console)", "Scan QR / key in code and confirm gate entry"],
        ["<b>Dock Staff</b>", "Android app (or web scan console)", "Dock start (select dock), dock end, gate exit"],
        ["<b>Viewer</b>", "Web", "Read-only dashboard, vehicle list and reports"]])}
</section>""")

    # ---------------- 2 getting started
    add(f"""
<section class="chap" id="c2"><div class="chap-no">02</div><h1>Getting started</h1>
<h2>2.1 Open the web application</h2>
<p>Open Google Chrome or Microsoft Edge and type the address given by your administrator, for example
<code>http://192.168.1.20:8090</code> (or <code>https://…</code> when HTTPS is enabled). On the server itself you can use the
desktop shortcut <b>Gate &amp; Dock Tracker</b>.</p>
<h2>2.2 Sign in</h2>
{shot("d_login", "Sign-in screen. The HL Mando and iSENS logos are shown at the top; the Install the app card is shown when the owner has enabled it.")}
{steps([("Enter your username", "Your administrator creates your account and tells you the username."),
        ("Enter your password", "Click the eye icon to show what you typed."),
        ("Click Sign in", "You go to the screen for your role: Dashboard for office users, Gate / Dock scan for security and dock staff."),
        ("Set your own password (first sign-in)", "New accounts and reset passwords must be changed at the first sign-in. Use at least 8 characters with letters and numbers.")])}
{tip("After 5 wrong passwords the account is locked for 15 minutes (owner can change this). An administrator can unlock it at once from <b>Users &amp; Roles</b>.", "note")}
<h2>2.3 Install the app on a PC or phone (PWA)</h2>
<p>The web application can be installed like a normal app, with its own icon and window.</p>
{steps([("Click Install on the sign-in screen", "In Chrome / Edge the browser asks to confirm. On Android choose <b>Install</b> / <b>Add to Home screen</b>. On iPhone use <b>Share ▸ Add to Home Screen</b>."),
        ("Open it from the desktop or home screen", "It opens in its own window and always loads the latest version from the server.")])}
{tip("Browsers allow installing only from a secure address. If the Install button only shows help text, ask the owner to enable <b>HTTPS</b> in Settings ▸ Server (with the company SSL certificate for your domain, or with the built-in certificate and its root certificate installed on the device once). On the server PC itself <code>http://localhost</code> also works. The owner can hide the Install card in <b>Settings ▸ App install</b>.")}
<h2>2.4 Screen layout</h2>
<div class="annot"><img src="../shots/d_dashboard.png">
<i style="left:2.2%;top:3.5%">1</i><i style="left:10%;top:3.5%">2</i><i style="left:27%;top:3.5%">3</i><i style="left:86.3%;top:3.5%">4</i>
<i style="left:93.3%;top:3.5%">5</i><i style="left:9%;top:24%">6</i><i style="left:55%;top:20%">7</i><i style="left:43%;top:45%">8</i><i style="left:84%;top:45%">9</i></div>
{callouts([("Menu button", "shows / hides the side menu (on phones it opens the menu drawer)."),
           ("Client logo (HL Mando)", "top-left, next to the menu button."),
           ("Company and plant name", "set by the owner in Settings ▸ General."),
           ("iSENS logo", "top-right, before the profile icon."),
           ("Profile menu", "your name and role, change password, license (owner) and Sign out."),
           ("Side menu", "only the pages your role may use are listed."),
           ("Key figures (KPIs)", "click a tile to open the matching vehicle list."),
           ("Dock occupancy", "green = free, blue = occupied, red = over the dock time limit."),
           ("Charts", "gate entries by hour today and the last 7 days.")])}
<h2>2.5 Using a phone or tablet</h2>
<div class="row3">{shot("m_dashboard", "Dashboard on a phone", "mob")}{shot("m_menu", "Menu drawer", "mob")}{shot("m_trips", "Lists become cards", "mob")}</div>
<p>All pages adapt to small screens: tables turn into cards, the menu becomes a drawer (tap ☰), and buttons become full width.</p>
</section>""")

    # ---------------- 3 quick guides
    add(f"""
<section class="chap" id="c3"><div class="chap-no">03</div><h1>Quick guide by role</h1>
<div class="roles">
<div class="role"><h3>Logistics Operator</h3><ol>
<li>Open <b>Register Vehicle</b>, fill vehicle, driver, trip and GPS tracking URL.</li>
<li>Click <b>Save &amp; Send Gate Pass</b>. Note the 4-digit code.</li>
<li>If the driver did not receive it: <b>Resend</b> or print the <b>Gate pass</b>.</li>
<li>Follow vehicles on the <b>Dashboard</b>; open a vehicle to see its timeline and <b>Track vehicle (GPS)</b>.</li>
<li>Cancel passes for vehicles that will not come; extend validity when they are late.</li></ol></div>
<div class="role"><h3>Security</h3><ol>
<li>Open the <b>Gate &amp; Dock</b> app on the POS device and sign in.</li>
<li>Ask the driver for the gate pass (e-mail or printout). Press the <b>scan key</b>, or key in the 4 digits.</li>
<li>Check the vehicle number and driver against the screen.</li>
<li>Tap <b>Confirm Gate Entry</b>. Then tap <b>New scan</b>.</li>
<li>If the screen shows a red message, do not allow entry; call the office.</li></ol></div>
<div class="role"><h3>Dock Staff</h3><ol>
<li>Sign in to the app and choose <b>My dock station</b>.</li>
<li>Vehicle at the dock: scan → check the dock → <b>Start Docking</b>.</li>
<li>Loading / unloading finished: scan → <b>End Docking</b>.</li>
<li>Vehicle ready to leave: scan → <b>Mark Gate Exit</b>.</li>
<li>The app shows only the next allowed action.</li></ol></div>
<div class="role"><h3>Administrator</h3><ol>
<li>Create docks (D1, D2…) and transporters.</li>
<li>Create staff accounts with the right role; give each person their own account.</li>
<li>Reset passwords and unlock accounts when needed.</li>
<li>Check the <b>Audit log</b> for who did what.</li></ol></div>
<div class="role"><h3>Owner</h3><ol>
<li>Activate the license (License page).</li>
<li>Set company name, plant, logos, limits and security rules.</li>
<li>Configure server port / HTTPS, database and backups.</li>
<li>Watch <b>Server analytics</b> and <b>DB analytics</b> for bottlenecks.</li></ol></div>
<div class="role"><h3>Viewer</h3><ol>
<li>Sign in to the web app.</li>
<li>Use the <b>Dashboard</b> to see live status.</li>
<li>Open <b>Reports</b>, choose dates, run and export to Excel.</li></ol></div>
</div>
</section>""")

    # ---------------- 4 operator
    add(f"""
<section class="chap" id="c4"><div class="chap-no">04</div><h1>Registering vehicles</h1>
<p class="lead">Role: Logistics Operator, Administrator, Owner.</p>
<h2>4.1 Register a third-party vehicle</h2>
{shot("d_register", "Register Third-Party Vehicle - example entry with the GPS tracking URL")}
{table(["Field", "What to enter", "Example"], [
        ["Vehicle number *", "Registration number. Spaces and case do not matter; the system formats it.", "tn09ab2231 → TN 09 AB 2231"],
        ["Vehicle type", "Pick from the list (owner can edit the list).", "Truck - 12 wheeler"],
        ["Transporter", "Pick from the list or type a new name.", "Sri Balaji Logistics"],
        ["Driver name *", "Full name of the driver.", "Ramesh Kumar"],
        ["Driver mobile *", "Driver's mobile number, so the office and security can call the driver.", "+91 98400 12345"],
        ["Email", "Optional. The gate pass with QR is e-mailed.", "ramesh.k@sbl.in"],
        ["Purpose", "Unloading, Loading, …", "Unloading"],
        ["Expected arrival", "When the vehicle should arrive (shown to security).", "08 Dec 2026, 09:30"],
        ["Pass valid till *", "After this time the pass expires if the vehicle has not entered.", "08 Dec 2026, 23:59"],
        ["PO / Invoice reference", "Optional reference for reports.", "PO-45821"],
        ["<b>GPS tracking URL</b>", "Live tracking link from the transporter. Must start with http:// or https://. Use <b>Test</b> to check it.", "https://gps.sbl-tracking.in/live/TN09AB2231"],
        ["Remarks", "Material, number of pallets, special instructions.", "18 pallets, steel coils"],
        ["Gate pass delivery", "Tick to e-mail the gate pass (QR + code + details) to the driver. Needs the driver's e-mail and the mail server set up by the owner.", "Ticked"]])}
<h2>4.2 What happens when you click Save &amp; Send Gate Pass</h2>
{steps([("A unique 4-digit gate code is created", "No other open pass has the same code."),
        ("A QR code holding the same 4 digits is created", "Shown on the vehicle page and on the printable gate pass."),
        ("The gate pass is e-mailed", "When an e-mail address is given and e-mail is set up, the driver receives the QR code, the 4-digit code and the trip details. The delivery result is listed on the vehicle page."),
        ("The vehicle status becomes Registered", "Security can now let it in with the QR or the code.")])}
{tip("If the driver has no e-mail or the e-mail does not arrive, click <b>Gate pass</b> on the vehicle page and print it (or show it on screen / read the 4-digit code to the driver by phone). Security can always key in the 4 digits.")}
<h2>4.3 The vehicle page</h2>
{shot("d_trip_detail", "Vehicle page: progress steps, times, QR gate pass, GPS tracking button and actions")}
{callouts([("Track vehicle (GPS)", "opens the GPS tracking URL in a new browser tab."),
           ("Gate pass", "printable pass with QR and code (Print button on the page)."),
           ("Resend", "sends the gate pass again (only before gate entry)."),
           ("Extend", "changes the validity (only before gate entry)."),
           ("Edit", "before entry all fields; after entry only remarks, PO and GPS URL."),
           ("Cancel pass", "only before gate entry; enter a reason. The code stops working at once."),
           ("Progress and times", "registered → gate entry → dock start → dock end → gate exit, with waiting, dock, post-dock and total time."),
           ("Activity timeline", "every action with time, user and source (web / mobile).")])}
<div class="row2">{shot("d_gatepass", "Printable gate pass")}{shot("d_cancel_modal", "Cancelling a pass")}</div>
<h2>4.4 Find vehicles</h2>
{shot("d_trips", "Vehicles &amp; Gate Passes - search and status filters")}
<p>Search by vehicle number, driver, mobile, reference, gate code or PO. Use the filter buttons: <b>Open</b> (not yet exited),
<b>Registered</b>, <b>On site</b>, <b>At dock</b>, <b>Exited</b>, <b>Cancelled</b>, <b>Expired</b>. The <b>Track</b> button in the GPS column opens the tracking link directly.</p>
</section>""")

    # ---------------- 5 security
    add(f"""
<section class="chap" id="c5"><div class="chap-no">05</div><h1>Gate entry (Security)</h1>
<p class="lead">Role: Security. Device: Android POS device with built-in scan engine and the <b>Gate &amp; Dock</b> app.
The same app is used by dock staff; after sign-in each person sees the screens of their own role.</p>
<h2>5.1 First-time setup of the app</h2>
{phones((m_setup(), "1 · Enter the server URL and tap Test connection"), (m_login(), "2 · Sign in with your own account"))}
{steps([("Open Gate & Dock on the POS device", "The first screen asks for the server URL, for example <code>http://192.168.1.20:8090</code>."),
        ("Tap Test connection", "The app shows the company and plant name when the server is reached. For an HTTPS server the app asks you once to trust the server certificate; compare the fingerprint with Settings ▸ Server."),
        ("Tap Save & continue, then sign in", "Use your own username and password. At the first sign-in you set a new password."),
        ("Change server later", "Tap <b>Change server</b> on the sign-in screen or Settings ▸ Server.")])}
<h2>5.2 Log a gate entry</h2>
{phones((m_sec_home(), "Home: scan card, keypad and today's entries"), (m_result("Pass valid. Vehicle can enter.", "Gate code 4827 · Ref GP2612080001", "Registered", "c-bl", "➜ &nbsp;Confirm Gate Entry"), "Pass found: check details, tap Confirm Gate Entry"),
        (m_result("Done · Vehicle is inside. Waiting for a dock.", "Gate entry logged at 9:42 AM", "Inside · Waiting", "c-am",
                  rows=[("Vehicle", "<b class='big'>TN 09 AB 2231</b>"), ("Driver", "Ramesh Kumar"), ("Gate entry", "9:42 AM · waiting 0 min")]), "Entry saved"))}
{steps([("Ask the driver for the gate pass", "QR in the e-mail or on the printed gate pass, or the 4-digit code."),
        ("Scan or key in", "Press the device <b>scan key</b> and point at the QR. Or type the 4 digits on the keypad. The pass is looked up automatically."),
        ("Check the details", "Compare the vehicle number and the driver with the screen."),
        ("Tap Confirm Gate Entry", "The time is saved and the office sees the vehicle as <b>Inside</b> immediately."),
        ("Tap New scan", "Ready for the next vehicle. Today's list shows all entries.")])}
<h2>5.3 When a pass is not valid</h2>
{phones((m_sec_home("", "Pass not valid. This pass has expired."), "Red message: do not allow entry"),
        (m_result("Vehicle is inside. Waiting for a dock.", "Gate entry is already logged. Docking actions are done by dock staff.", "Inside · Waiting", "c-am"), "Already entered: no action for security"))}
{table(["Message", "Meaning", "What to do"], [
        ["Invalid or expired gate code", "No open pass with this code", "Check the digits. Call the office to register the vehicle."],
        ["This pass has expired", "The validity ended before entry", "Office extends the validity or issues a new pass."],
        ["This pass was cancelled", "Office cancelled it", "Do not allow entry; contact the office."],
        ["Trip closed. Vehicle has already exited", "The code was already used for a full trip", "A new pass is needed for a new trip."],
        ["Gate entry is already logged", "Vehicle is already inside", "No action needed at the gate."]])}
<h2>5.4 Using a PC at the gate (web scan console)</h2>
{shot("d_scan_security_result", "Web scan console for security - works with a USB / Bluetooth barcode scanner or the on-screen keypad")}
<p>Security can also sign in to the web application on a PC or tablet. The <b>Gate Entry Scan</b> page works the same way: a USB or Bluetooth barcode scanner types the code into the box automatically.</p>
</section>""")

    # ---------------- 6 dock
    dock_extra = ('<b class="m-h3">Select dock</b><div class="m-chips dk"><span>D1</span><span class="busy">D2 (busy)</span>'
                  '<span class="on">D3</span><span>D4</span><span class="busy">D5 (busy)</span><span>D6</span></div>')
    add(f"""
<section class="chap" id="c6"><div class="chap-no">06</div><h1>Docking and gate exit (Dock Staff)</h1>
<p class="lead">Role: Dock Staff. The same QR code / 4-digit code is scanned three times: at dock start, at dock end and at gate exit.
The app always shows only the next allowed action.</p>
<h2>6.1 Choose your dock station</h2>
{phones((m_dock_home(), "Tap My dock station to choose your dock"), (m_settings(), "Settings: server, scanner mode, sign out"))}
<p>The selected dock is remembered on the device and pre-selected at dock start. An administrator can also set a default dock for each dock user.</p>
<h2>6.2 Dock start, dock end and gate exit</h2>
{phones((m_result("Vehicle is inside. Waiting for a dock.", "Gate code 4827 · Ref GP2612080001", "Inside · Waiting", "c-am", "▶ &nbsp;Start Docking", extra=dock_extra,
                  rows=[("Vehicle", "<b class='big'>TN 09 AB 2231</b>"), ("Driver", "Ramesh Kumar"), ("Gate entry", "9:42 AM · waiting 18 min")]), "1 · Dock start: confirm the dock, tap Start Docking"),
        (m_result("Done · Docking in progress.", "Gate code 4827 · Ref GP2612080001", "At Dock", "c-te", next_btn="■ &nbsp;Next: End Docking",
                  rows=[("Vehicle", "<b class='big'>TN 09 AB 2231</b>"), ("Docking", "D3 · from 10:00 AM · 0 min")]), "2 · Dock end: scan again, tap End Docking"),
        (m_result("Done · Trip closed. Vehicle has already exited.", "Gate exit logged at 10:58 AM", "Exited", "c-gr",
                  rows=[("Vehicle", "<b class='big'>TN 09 AB 2231</b>"), ("Docking", "D3 · from 10:00 AM · 46 min"), ("Gate exit", "10:58 AM · total 1 h 16 m")]), "3 · Gate exit: tap Mark Gate Exit - trip closed"))}
{steps([("Vehicle arrives at your dock", "Scan the QR or key in the code. Check that your dock is selected (busy docks cannot be chosen). Tap <b>Start Docking</b>."),
        ("Loading / unloading finished", "Scan again (or tap <b>Next: End Docking</b> if the screen is still open). Tap <b>End Docking</b>. Dock time is saved."),
        ("Vehicle leaves", "Scan again and tap <b>Mark Gate Exit</b>. The trip is closed and the code stops working."),
        ("Tap New scan", "Back to the scan screen for the next vehicle.")])}
{tip("If you scan a vehicle that has not passed security yet, the app shows <i>Gate entry must be logged by security first</i>. Send the driver to the gate.", "warn")}
<h2>6.3 Web scan console for docks</h2>
<div class="row2">{shot("d_scan_dock_start", "Dock start on the web: choose a free dock")}{shot("d_scan_dock_exit", "Ready for gate exit")}</div>
<h2>6.4 Scanner modes on POS devices</h2>
<p>The app supports both output modes of Android POS scan engines:</p>
<ul class="dots"><li><b>Keyboard (wedge) mode</b> - the scan engine types the code into the code box. Nothing to configure.</li>
<li><b>Broadcast (intent) mode</b> - supported for Sunmi, Urovo, iData, Newland, Honeywell, Zebra DataWedge and similar devices.
For other devices enter the broadcast action and extra key in <b>Settings ▸ Scanner</b>. Use the test area to check that scans arrive.</li></ul>
</section>""")

    # ---------------- 7 worked example
    add(f"""
<section class="chap" id="c7"><div class="chap-no">07</div><h1>Worked example</h1>
<p class="lead">Vehicle <b>TN 09 AB 2231</b> from Sri Balaji Logistics brings 18 pallets of steel coils for unloading.</p>
{table(["Time", "Who", "Where", "Action", "Result"], [
        ["08:55", "Priya (Operator)", "Web · Register Vehicle", "Enters vehicle, driver, PO-45821 and the GPS URL; Save &amp; Send", "Gate code <b>4827</b>; gate pass e-mailed to the driver"],
        ["09:20", "Priya", "Web · vehicle page", "Clicks <b>Track vehicle (GPS)</b>", "Tracking page opens in a new tab: vehicle 5 km away"],
        ["09:42", "Suresh (Security)", "POS app · Gate Entry", "Scans the QR, checks details, Confirm Gate Entry", "Status <b>Inside · Waiting</b>"],
        ["10:00", "Arun (Dock Staff)", "POS app · Dock D3", "Scans, D3 selected, Start Docking", "Status <b>At Dock</b>, dock D3 occupied"],
        ["10:46", "Arun", "POS app", "Scans, End Docking", "Status <b>Dock Done</b>, D3 free again"],
        ["10:58", "Arun", "POS app", "Scans, Mark Gate Exit", "Status <b>Exited</b>, code 4827 closed"]])}
<h2>Calculated times</h2>
<div class="durs"><div><b>18 min</b><span>Waiting<br>10:00 − 09:42</span></div><div><b>46 min</b><span>Dock time<br>10:46 − 10:00</span></div>
<div><b>12 min</b><span>Post-dock<br>10:58 − 10:46</span></div><div><b>1 h 16 m</b><span>Total turnaround<br>10:58 − 09:42</span></div></div>
<p>These values appear on the vehicle page, in the dashboard averages and in the <b>Vehicle Turnaround</b>, <b>Dock Utilisation</b> and <b>Transporter Performance</b> reports.</p>
{shot("d_trip_exited", "The completed trip as shown on the vehicle page")}
</section>""")

    # ---------------- 8 dashboard + reports
    add(f"""
<section class="chap" id="c8"><div class="chap-no">08</div><h1>Dashboard and reports</h1>
<h2>8.1 Live dashboard</h2>
<p>The dashboard refreshes every 15 seconds. "Today" follows the local time of your computer.</p>
{table(["Tile / panel", "Shows"], [
        ["Registered today", "Passes issued today and how many are still open"],
        ["Gate entries", "Vehicles that entered today and how many have exited"],
        ["Inside · waiting", "Vehicles inside without a dock yet; total on site"],
        ["At dock now", "Vehicles docking now; how many finished and wait to exit"],
        ["Avg. waiting / dock time / turnaround", "Averages for today's vehicles"],
        ["Overstay", "Vehicles inside longer than the limit (Settings ▸ General, default 2 hours) - shown in red in the list"],
        ["Dock occupancy", "Each dock with the vehicle and minutes at dock; red when over the dock time limit (default 90 min)"],
        ["Vehicles on site", "Click a row to open the vehicle"],
        ["Expected arrivals", "Open passes ordered by expected arrival"]])}
<h2>8.2 Reports</h2>
{shot("d_reports", "Reports - choose report, dates and filters, then Run report")}
{table(["Report", "Use it to"], [
        ["Vehicle Turnaround Report", "See every trip with gate in, dock start, dock end, gate out and all durations"],
        ["Dock Utilisation Report", "Compare docks: trips, total and average dock time, utilisation %"],
        ["Transporter Performance Report", "Compare transporters: trips, average waiting, dock and turnaround time"],
        ["Gate Entry &amp; Exit Register", "Digital gate register for audits"],
        ["Vehicles Inside / Overstay Report", "Vehicles currently inside and those over the limit"],
        ["Registrations &amp; Pass Status Report", "All passes issued in the period with their status"]])}
{steps([("Choose the report and the period", "Use Today, 7 days or 30 days, or pick dates (up to one year)."),
        ("Optional filters", "Transporter, dock, vehicle number."),
        ("Run report", "Results appear on screen (as cards on phones)."),
        ("Export", "<b>Excel</b> (.xlsx with title and formatted header), <b>CSV</b>, or <b>Print</b>.")])}
<div class="row2">{shot("d_reports_transporter", "Transporter performance", "short")}{shot("d_reports_dock", "Dock utilisation", "short")}</div>
</section>""")

    # ---------------- 9 admin
    add(f"""
<section class="chap" id="c9"><div class="chap-no">09</div><h1>Administration</h1>
<p class="lead">Role: Administrator and Owner.</p>
<h2>9.1 Docks</h2>
<div class="row2">{shot("d_docks", "Docks list with live status", "short")}{shot("d_dock_add", "Add dock", "short")}</div>
<p>Click <b>Add dock</b>, enter a short code (D1, D2…) and a name. Set a dock <b>Inactive</b> when it is under maintenance; it then cannot be selected by dock staff. Codes must be unique.</p>
<h2>9.2 Transporters</h2>
{shot("d_transporters", "Transporters", "short")}
<p>Transporters appear as suggestions in the registration form and are used in the Transporter Performance report. New names typed during registration are accepted too.</p>
<h2>9.3 Users and roles</h2>
{shot("d_users", "Users &amp; Roles", "mid")}
<div class="row2">{shot("d_user_add", "Add user: name, username, role, initial password")}<div>
{steps([("Click Add user", "Enter full name and username (3-60 letters, numbers, dot, dash, underscore)."),
        ("Choose the role", "See the role descriptions above the list. Dock users can get a default dock."),
        ("Give an initial password", "The user must change it at the first sign-in."),
        ("Save", "The account works on the web and, for security / dock roles, in the Android app.")])}</div></div>
{table(["Action", "How"], [
        ["Disable an account", "Edit ▸ switch off <i>Account active</i>. The user is signed out everywhere."],
        ["Reset a password", "<b>Reset</b> shows a temporary password; the user changes it at next sign-in."],
        ["Unlock", "<b>Unlock</b> appears when an account is locked after wrong passwords."],
        ["Change role", "Edit ▸ Role. The user is signed out and gets the new menus at next sign-in."]])}
{tip("Administrators cannot create or change Owner and Administrator accounts; only the Owner can. At least one active Owner is always required.", "note")}
<h2>9.4 Audit log</h2>
{shot("d_settings_audit", "Settings ▸ Audit log", "mid")}
<p>Every sign-in, failed sign-in, registration, scan action, cancellation, setting change, export and license action is recorded with user, time and IP address.</p>
</section>""")

    # ---------------- 10 owner settings
    add(f"""
<section class="chap" id="c10"><div class="chap-no">10</div><h1>Owner settings</h1>
<p class="lead">Menu: <b>Settings</b>. Only the Owner can change these; administrators see the Audit log and About.</p>
<h2>10.1 General</h2>{shot("d_settings_general", "General settings", "mid")}
<p>Company and plant name (top bar and gate pass), default pass validity, overstay limit, dock over-time limit, and the lists of vehicle types and purposes.</p>
<h2>10.2 Branding</h2>{shot("d_settings_branding", "Branding: upload or restore the client logo", "short")}
<p>Only the client logo can be changed. It appears at the top-left of every page, on the sign-in screen and on the printed gate pass. The iSENS application logo and app icon are fixed.</p>
<h2>10.3 App install (PWA)</h2>{shot("d_settings_app", "Show or hide the Install the app card on the sign-in screen (default: enabled)", "short")}
<h2>10.4 Security</h2>{shot("d_settings_security", "Session timeout, password length, account lock-out", "short")}
<h2>10.5 Notifications</h2>
{shot("d_settings_notifications", "E-mail (SMTP) settings for the internal mail server", "mid")}
<p>The gate pass is e-mailed through the plant's internal mail server, so no internet is needed.</p>
{table(["Setting", "What to enter", "Example"], [
        ["Enabled", "Switch on to send gate pass e-mails", "On"],
        ["SMTP host / port", "Your internal mail server", "mail.company.local / 25"],
        ["Use STARTTLS", "Tick if the mail server requires encryption", "Off"],
        ["Username / password", "Only if the mail server requires sign-in (password is stored encrypted)", "gatepass"],
        ["From address", "Sender shown to drivers", "gatepass@company.local"],
        ["Message template", "Text of the e-mail", "Dear {{driver_name}}, your gate pass…"]])}
<p>Placeholders: {{driver_name}}, {{vehicle_no}}, {{code}}, {{valid_until}}, {{company}}, {{plant}}, {{purpose}}, {{transporter}}, {{ref_no}}. The QR image is attached automatically.
Use <b>Send a test e-mail</b>, and check the delivery log. WhatsApp and SMS delivery will be added in a later version when the gateway APIs are available.</p>
<h2>10.6 Server: domain, port and HTTPS / SSL</h2>
{shot("d_settings_ssl_custom", "Server settings: domain name, port, HTTPS with an uploaded SSL certificate and HTTP-to-HTTPS redirect")}
<h3>Map a domain name</h3>
{steps([("Ask IT to create the DNS name", "For example <b>gate.hlmando.local</b>, pointing (DNS A-record) to the server's fixed IP address."),
        ("Enter the domain name", "Settings ▸ Server ▸ <b>Domain name</b>. Enter only the name, without http:// or a path."),
        ("Choose the port", "Use <b>443</b> with HTTPS (or 80 without HTTPS) so users can type the address without a port number."),
        ("Check the preview", "<b>Application address after saving</b> shows exactly what users will type, for example https://gate.hlmando.local/.")])}
<h3>Choose the SSL certificate</h3>
{table(["Option", "When to use", "On the devices"], [
        ["<b>Built-in certificate (automatic)</b>", "No company certificate available. Created on the server for its name, IP addresses and your domain.", "Install the <b>Root certificate</b> once on each PC / phone (download button on this tab)."],
        ["<b>My SSL certificate</b>", "Your IT team or a certificate authority issued a certificate for the domain (recommended).", "Nothing to install when the issuing CA is trusted by the devices (public CA or company CA pushed by IT)."]])}
{steps([("Switch on Use HTTPS and choose My SSL certificate", ""),
        ("Select the certificate file", "<b>.pfx / .p12</b> with its password, or <b>.crt / .cer / .pem</b> together with its <b>.key</b> file (and the key password if it has one). Include the intermediate chain if your CA provided it."),
        ("Click Upload & check", "The system checks that the key belongs to the certificate, that it is not expired, and whether it covers your domain (wildcards such as *.hlmando.local are supported). The details are shown with the days left."),
        ("Optional: Redirect HTTP to HTTPS", "Enter port <b>80</b> so that plain http:// addresses are forwarded to the secure address."),
        ("Click Apply & restart", "The service restarts with the new address and certificate; this page reconnects automatically.")])}
{tip("Renewal: before the certificate expires, upload the renewed file the same way and click Apply &amp; restart. A warning appears on this tab and in Server analytics 30 days before expiry. <b>Remove uploaded certificate</b> returns to the built-in certificate.")}
{tip("Firewall: the installer opens the port chosen during installation. If you change the port or add the redirect port (80), open these ports in Windows Firewall. Update the server URL in the mobile app if the address changes.", "warn")}
<h2 style="break-before: page">10.7 Running behind IIS (shared port 443)</h2>
<p>When several web applications must answer on port <b>443</b> on the same server, IIS owns port 443 and the SSL certificates and forwards each
host name to its application. Gate &amp; Dock Tracker then runs on an internal port (for example 8090) and IIS publishes it as
<b>https://gate.hlmando.local/</b>.</p>
<div class="flow">
  <div class="fl"><div class="fi">💻</div><b>Users &amp; POS devices</b><span>https://gate.hlmando.local<br>https://erp.hlmando.local</span></div><i>→</i>
  <div class="fl hl"><div class="fi">🌐</div><b>IIS · port 443</b><span>SSL certificates<br>one site per host name (SNI)</span></div><i>→</i>
  <div class="fl"><div class="fi">🚚</div><b>Gate &amp; Dock Tracker</b><span>http://127.0.0.1:8090<br>internal only</span></div>
  <div class="fl"><div class="fi">📦</div><b>Other applications</b><span>their own sites<br>and bindings</span></div>
</div>
{shot("d_settings_iis", "Settings ▸ Server ▸ Publishing ▸ Published through IIS")}
<h3>A. In Gate &amp; Dock Tracker (owner)</h3>
{steps([("Enter the domain name", "Settings ▸ Server ▸ <b>Domain name</b>, e.g. gate.hlmando.local."),
        ("Choose Published through IIS", "Under <b>Publishing</b>. Keep an <b>internal port</b> such as 8090 (any free port)."),
        ("Listen on: This computer only", "Recommended when IIS runs on the same server; the application can then be reached only through IIS. If IIS is on another server, choose <i>All addresses</i> and enter that server's IP as trusted proxy."),
        ("Trusted proxy IP addresses", "127.0.0.1 when IIS is on the same server. The real user IP from IIS (X-Forwarded-For) is then recorded in the audit log."),
        ("Apply & restart", "The application restarts on the internal port without HTTPS (IIS handles SSL)."),
        ("Download IIS web.config", "Ready-made rewrite rule pointing to the internal address. Give it to the IIS administrator.")])}
<h3>B. In IIS (IT team, once)</h3>
{steps([("Install the IIS modules", "<b>URL Rewrite 2.1</b> and <b>Application Request Routing (ARR) 3.0</b> from Microsoft (offline installers can be copied to the server)."),
        ("Enable the proxy", "IIS Manager ▸ server node ▸ <b>Application Request Routing Cache</b> ▸ <b>Server Proxy Settings</b> ▸ tick <b>Enable proxy</b>. Keep <i>Preserve client IP in the following header: X-Forwarded-For</i> ticked. Untick <i>Reverse rewrite host in response headers</i>. Apply."),
        ("Allow two server variables", "Server node ▸ <b>URL Rewrite</b> ▸ <b>View Server Variables</b> ▸ Add <code>HTTP_X_FORWARDED_PROTO</code> and <code>HTTP_X_FORWARDED_HOST</code>."),
        ("Import the SSL certificate", "Server node ▸ <b>Server Certificates</b> ▸ Import the .pfx for gate.hlmando.local (or a wildcard *.hlmando.local)."),
        ("Create the site", "Sites ▸ <b>Add Website</b>: name <i>GateDockTracker</i>, physical path an empty folder such as C:\\inetpub\\GateDockTracker, binding <b>https</b>, port <b>443</b>, host name <b>gate.hlmando.local</b>, tick <b>Require Server Name Indication</b>, select the certificate."),
        ("Copy web.config", "Put the downloaded web.config into the site folder. IIS picks it up immediately."),
        ("DNS", "Create the DNS A-record gate.hlmando.local → the server's IP address."),
        ("Test", "Open https://gate.hlmando.local/. In Settings ▸ Server the hint <i>Your connection now comes from…</i> should show your PC's IP address (not 127.0.0.1) - this confirms IIS forwards the user IP.")])}
{tip("Each application on port 443 has its own IIS site with its own host name binding and SNI, so all of them share port 443. In the Android app use the server URL <b>https://gate.hlmando.local</b>.")}
{table(["IIS error", "Cause and fix"], [
        ["502.3 Bad Gateway", "Gate &amp; Dock service is stopped or the internal port in web.config does not match. Start the service / download web.config again."],
        ["500.50 URL Rewrite Module Error", "The server variables HTTP_X_FORWARDED_PROTO / HTTP_X_FORWARDED_HOST are not allowed (step B3)."],
        ["404 for every page", "ARR proxy is not enabled (step B2) or web.config is not in the site folder."],
        ["413 when restoring a backup", "Request size limit: the provided web.config allows 200 MB; keep the requestLimits section."]])}
<h2>10.8 Database</h2>{shot("d_settings_database", "Choose SQLite (built in) or Microsoft SQL Server", "mid")}
{steps([("Choose the database type", "SQLite needs nothing extra. For SQL Server enter server, port, database (must exist), SQL login and password."),
        ("Test connection", "Shows the result and the server version."),
        ("Save & switch", "Confirm with your owner password. Tick <b>Copy all existing data</b> to move all records. The server restarts on the new database.")])}
<h2>10.9 Backup and restore</h2>{shot("d_settings_backup", "Automatic daily backup, Back up now, download and restore (SQLite)", "mid")}
<p>With SQLite a backup is made every day after 1 AM and the newest copies are kept (default 14). <b>Restore</b> replaces all data with the chosen file after saving a safety copy. For SQL Server, use your IT team's SQL Server backup jobs.</p>
</section>""")

    # ---------------- 11 analytics
    add(f"""
<section class="chap" id="c11"><div class="chap-no">11</div><h1>Performance monitoring</h1>
<p class="lead">Settings ▸ <b>Server analytics</b> and <b>DB analytics</b> show whether the server or the database is a bottleneck. Warnings appear at the top in amber.</p>
<h2>11.1 Server analytics (live, every 5 seconds)</h2>{shot("d_settings_server-analytics", "Server analytics")}
{table(["Item", "Healthy", "If not"], [
        ["CPU", "Below 70 % most of the time", "Above 85 %: other programs on the server, or the server is too small"],
        ["Memory", "Below 80 %", "Above 90 %: close other programs or add memory"],
        ["Disks", "Below 80 % full", "Above 90 %: free space; backups and logs live in the data folder"],
        ["API requests / min, avg and p95 response time", "p95 below 500 ms", "p95 above 1 s: check DB analytics and network"],
        ["Slowest API endpoints", "Average below 200 ms", "Note the endpoint and contact support"],
        ["App process", "Memory stable over days", "Steadily growing: restart the service and report it"]])}
<h2>11.2 DB analytics (every 10 seconds)</h2>{shot("d_settings_db-analytics", "Database analytics")}
{table(["Item", "Meaning"], [
        ["Ping", "Round-trip time to the database. Above 50 ms for SQL Server means network or server load."],
        ["Size, WAL, free pages", "SQLite file size; more than 20 % free pages → click <b>Optimise database</b>."],
        ["Queries / sec, query time, p95", "Database load and speed. p95 above 200 ms is flagged."],
        ["Most expensive queries / Slow queries", "Which queries use the most time (slow = 200 ms or more)."],
        ["Tables", "Row counts and number of indexes."],
        ["SQL Server details", "Version, files, sessions, top waits, expensive queries, fragmented and missing indexes (needs VIEW SERVER STATE permission)."]])}
{tip("<b>Optimise database</b> runs SQLite optimise + vacuum or updates SQL Server statistics. Run it outside busy hours.")}
</section>""")

    # ---------------- 12 license
    add(f"""
<section class="chap" id="c12"><div class="chap-no">12</div><h1>License</h1>
<p class="lead">Gate &amp; Dock Tracker uses a <b>standalone license</b>: when the license is valid every feature is available. Only the Owner can activate or change it.</p>
{shot("d_license", "License page - status and activation", "mid")}
<h2>12.1 Offline activation (no internet at the plant)</h2>
{steps([("Enter the license key", "25 characters XXXXX-XXXXX-XXXXX-XXXXX-XXXXX from your vendor."),
        ("Send the activation request code", "Use <b>Copy</b>, <b>Share / email</b> or <b>Save to file</b> and send the code together with the license key to your vendor."),
        ("Enter the activation key", "The vendor sends a 120-character activation key (or a license file). Paste it, or click <b>Import license file</b>."),
        ("Click Activate", "The status changes to <b>Licensed - Standalone license</b>.")])}
{tip("Each activation request code can be used only once. Click <b>Refresh activation code</b> when the vendor reports “code already used”, when the code is older than <b>30 days</b>, or when renewing after expiry.", "warn")}
<h2>12.2 Online activation</h2>
<p>If the server can reach the internet, choose the <b>Online</b> tab, enter the license key and click <b>Activate online</b>. The server re-checks the license every few hours. If the licensing server cannot be reached, the application keeps working for up to <b>7 days</b> after the last successful check, then asks to reconnect. Use <b>Check for renewal</b> after your vendor renews the license.</p>
<h2>12.3 Renewal and expiry</h2>
<ul class="dots"><li>A yellow banner appears 30 days before the end date and on the last day.</li>
<li>After expiry the application stays usable in <b>read-only mode</b>: data can be viewed and reported, but no new registrations or scans. No data is deleted.</li>
<li>Offline renewal: Refresh activation code → send it → enter the new activation key.</li></ul>
<h2>12.4 Move the license to another server</h2>
<p>Click <b>Deactivate this device</b> on the old server, then activate on the new one. If the system clock is set back by more than a day, the application stops with <i>The system clock appears to have been set back</i> until the clock is corrected.</p>
</section>""")

    # ---------------- 13 install
    w1 = wizard("Network port", "Which port should the web application use?",
                '<p>Users open the application at http://&lt;this-server&gt;:&lt;port&gt;/ . Choose a free port (default 8090).</p>'
                '<label>Port (1-65535):</label><div class="wz-in">8090</div>')
    w2 = wizard("Database", "Where should the data be stored?",
                '<p>SQLite is built in and needs no setup. Choose SQL Server if your IT team provides one.</p>'
                '<div class="wz-r on">◉ SQLite - built in (recommended for a single server)</div><div class="wz-r">○ Microsoft SQL Server</div>')
    w3 = wizard("Owner account", "Create the owner (super administrator) account",
                '<label>Username:</label><div class="wz-in">owner</div><label>Password:</label><div class="wz-in">••••••••••</div>'
                '<label>Confirm password:</label><div class="wz-in">••••••••••</div>')
    w4 = wizard("Ready to Install", "Setup is now ready to begin installing Gate &amp; Dock Tracker.",
                '<div class="wz-memo">Destination location:<br>&nbsp;&nbsp;C:\\Program Files\\GateDockTracker<br><br>Port: 8090<br>HTTPS: enabled<br>'
                'Database: SQLite (built in)<br>Owner account: owner</div>', "< Back &nbsp;&nbsp; Install &nbsp;&nbsp; Cancel")
    add(f"""
<section class="chap" id="c13"><div class="chap-no">13</div><h1>Installation, updates and uninstall</h1>
<p class="lead">For the IT team. The setup file <b>GateDockTracker-Setup-{VERSION}.exe</b> contains everything (runtime, web application, libraries).
No other software and no internet connection are needed.</p>
<h2>13.1 Requirements</h2>
{table(["Item", "Minimum"], [["Operating system", "Windows 10 / 11 (64-bit) or Windows Server 2016 or later"], ["Processor / memory", "2 cores, 4 GB RAM (8 GB recommended for SQL Server on the same machine)"],
                              ["Disk", "1 GB for the program plus data and backups"], ["Network", "Fixed IP address on the plant LAN, optional DNS name (e.g. gate.hlmando.local) and SSL certificate; Wi-Fi for POS devices"],
                              ["Optional", "Microsoft SQL Server 2016 or later with a SQL login"]])}
<h2>13.2 Install</h2>
<div class="wizs">{w1}{w2}{w3}{w4}</div>
<p class="center small mut">Installer pages (illustrative)</p>
{steps([("Run the setup as administrator", "Accept the folder (default C:\\Program Files\\GateDockTracker)."),
        ("Port", "Enter a free port. The installer checks that no other program uses it."),
        ("HTTPS", "Recommended: needed to install the app on other PCs and phones."),
        ("Database", "SQLite, or SQL Server with server / database / login. The connection is tested; if it fails the installer uses SQLite and you can switch later."),
        ("Owner account", "Username and password (8+ characters with letters and numbers)."),
        ("Install", "Program files are copied, the Windows service <b>GateDockTracker</b> is created (automatic start, restarts after failures), the port is opened in Windows Firewall, and Start-menu / desktop shortcuts are added."),
        ("Finish", "The browser opens the application. Sign in as owner and activate the license.")])}
<h2>13.3 Update</h2>
<p>Run the newer setup file on the server. It stops the service, replaces the program files, keeps all data and settings and starts the service again; the database is upgraded automatically. The installed version is shown in <i>Settings ▸ Apps</i> and in the application under Settings ▸ About.</p>
<h2>13.4 Uninstall</h2>
<p><i>Windows Settings ▸ Apps ▸ Gate &amp; Dock Tracker ▸ Uninstall</i>. The service and firewall rule are removed. You are asked whether to delete the data folder; choose <b>No</b> to keep the data for a reinstall.</p>
<h2>13.5 Files and service</h2>
{table(["Item", "Location / command"], [
        ["Program", "C:\\Program Files\\GateDockTracker"],
        ["Data (config, SQLite database, backups, logs, certificates)", "C:\\ProgramData\\GateDockTracker"],
        ["Windows service", "GateDockTracker (Services console: start / stop / restart)"],
        ["Logs", "C:\\ProgramData\\GateDockTracker\\logs\\server.log and service.log"],
        ["Reset the owner password", "Run as administrator: GateDockTracker.exe reset-owner --username owner --password NewPass123"],
        ["Run in a console (troubleshooting)", "Stop the service, then run GateDockTracker.exe run"]])}
<h2>13.6 Android app</h2>
<p>Install <b>app-release.apk</b> on each POS device (allow installation from this source when Android asks). Connect the device to the plant Wi-Fi, open <b>Gate &amp; Dock</b>, enter the server URL and sign in.</p>
</section>""")

    # ---------------- 14 troubleshooting
    add(f"""
<section class="chap" id="c14"><div class="chap-no">14</div><h1>Troubleshooting and FAQ</h1>
{table(["Problem / message", "What to do"], [
        ["Cannot reach the server", "Check the network / Wi-Fi and the address (http or https, port). On the server check the service GateDockTracker is running and the firewall port is open."],
        ["Incorrect username or password", "Check Caps Lock. After 5 attempts the account is locked; ask an administrator to unlock it."],
        ["Session expired. Please sign in again.", "Sessions end after the session timeout (default 12 hours) or when the password / role was changed."],
        ["Red banner: Application not activated / license expired", "Owner: open the License page. After expiry the application is read-only until renewed."],
        ["Install button only shows help", "The address is not HTTPS / not trusted. Enable HTTPS with your company certificate, or with the built-in certificate and install its root certificate on the device."],
        ["Several applications must use port 443", "Use IIS as the front door: Settings ▸ Server ▸ Publishing ▸ Published through IIS, and follow section 10.7."],
        ["Browser shows a certificate warning", "The certificate does not cover the address you typed, has expired, or (built-in) the root certificate is not installed. Check Settings ▸ Server; the domain must match the certificate."],
        ["Driver did not get the e-mail", "Click Resend, or print / show the gate pass, or read the 4-digit code to the driver. Check the delivery log on the vehicle page and Settings ▸ Notifications."],
        ["Dock is occupied", "End the docking of the vehicle at that dock first, or choose another dock."],
        ["Action not allowed now", "The steps must follow the order. The message tells the current status."],
        ["Scanning does nothing on the POS device", "Settings ▸ Scanner: test keyboard mode in the test field; for broadcast mode enter your device's action and extra key."],
        ["The app asks to trust a certificate", "Normal for the server's own HTTPS certificate. Compare the fingerprint with Settings ▸ Server and trust only your company server."],
        ["The system clock appears to have been set back", "Correct the date and time of the server."],
        ["Dashboard or reports are slow", "Open Server analytics and DB analytics and follow the warnings; run Optimise database."]])}
<h2>Frequently asked questions</h2>
<div class="faq">
<p><b>Can the same code be used for the next trip?</b><br>No. A code works for one trip. After gate exit, cancellation or expiry a new pass with a new code is needed.</p>
<p><b>What if the driver has no e-mail or smartphone?</b><br>Print the gate pass from the vehicle page, or tell the driver the 4-digit code. Security keys it in on the keypad.</p>
<p><b>Can security also start docking?</b><br>No. Security only logs gate entry. Administrators and the owner can perform any step if needed.</p>
<p><b>Is data lost when the license expires?</b><br>No. The application becomes read-only until the license is renewed.</p>
<p><b>Can we move from SQLite to SQL Server later?</b><br>Yes, in Settings ▸ Database with Copy all existing data.</p>
<p><b>Does the system need internet?</b><br>No. E-mail uses your internal mail server; only online license activation (optional) uses the internet.</p>
</div>
</section>""")

    add(f"""
<section class="back">
  <img src="{ISENS_W}" class="bk-logo">
  <h2>Need help?</h2>
  <div class="bk-grid"><div><small>WEBSITE</small>www.isensiot.com</div><div><small>EMAIL</small>info@isensiot.com</div>
  <div><small>PHONE</small>+91 99400 27444</div><div><small>ADDRESS</small>3rd Floor, Incuspaze “Olympia Crest” Building, Plot No. 73,
  Electrical and Electronic Industries Estate, Perungudi, Chennai, Tamil Nadu - 600096</div></div>
  <p class="bk-copy">Gate &amp; Dock Tracker {VERSION} · User Manual<br>© 2026 GB TECH CORP. All rights reserved. No part of this document may be reproduced
  without written permission of GB TECH CORP. HL Mando and other names and logos are trademarks of their respective owners.</p>
</section>""")
    css = (HERE / "manual.css").read_text(encoding="utf-8")
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Gate &amp; Dock Tracker - User Manual</title>'
            f"<style>{css}</style></head><body>{''.join(S)}</body></html>")


if __name__ == "__main__":
    (HERE / "manual.html").write_text(build(), encoding="utf-8")
    print("manual.html written")
