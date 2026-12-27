"""DEV ONLY: seed realistic demo data (for screenshots / manual) into a running dev server."""
import json
import os
import random
import sqlite3
import urllib.request
from datetime import datetime, timedelta, timezone

B = "http://127.0.0.1:8090"
DB = os.path.join(os.environ["GDT_DATA_DIR"], "gdt.db")
random.seed(7)


def call(method, path, tok=None, body=None):
    req = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {tok}"} if tok else {})})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read() or b"null")


def tok(u, p):
    return call("POST", "/api/auth/login", body={"username": u, "password": p})["token"]


op, sec, dock = tok("operator1", "Oper2026x"), tok("security1", "Secure2026"), tok("dock1", "Dock2026x")
docks = {d["code"]: d["id"] for d in call("GET", "/api/masters/docks", op)}
TR = ["Sri Balaji Logistics", "VRL Transport", "Om Sai Carriers", "Ganesh Roadlines"]
TYPES = ["Truck - 12 wheeler", "Truck - 10 wheeler", "Container", "Trailer", "Mini truck / LCV"]
DRIVERS = ["Ramesh Kumar", "Senthil Murugan", "Rajesh Yadav", "Mohammed Irfan", "Venkatesh R", "Anil Sharma", "Prakash N",
           "Selvam K", "Harish Patel", "Gopal Das", "Manoj Singh", "Bala Subramani", "Kumaravel", "Dinesh B", "Imran Khan",
           "Saravanan", "Ravi Teja", "Joseph M", "Naveen", "Ashok Kumar"]
STATES = ["TN", "KA", "AP", "MH", "TN", "TN", "KL"]


def vno():
    L = 'ABCDEFGHJKLMNPRSTUVWXYZ'
    return f"{random.choice(STATES)} {random.randint(1, 99):02d} {random.choice(L)}{random.choice(L)} {random.randint(1000, 9999)}"


def reg(i):
    vu = (datetime.now(timezone.utc) + timedelta(hours=20)).isoformat()
    body = {"vehicle_no": vno(), "vehicle_type": random.choice(TYPES), "transporter": random.choice(TR),
            "driver_name": DRIVERS[i % len(DRIVERS)], "driver_mobile": f"+91 9{random.randint(100000000, 999999999)}",
            "purpose": random.choice(["Unloading", "Unloading", "Loading", "Loading & Unloading"]), "valid_until": vu,
            "po_ref": f"PO-{random.randint(40000, 49999)}", "gps_url": f"https://gps.example.com/track/{i}",
            "remarks": random.choice(["Raw material - steel coils", "Finished goods - brake assemblies", "Packing material", "Return of rejected parts", ""])}
    return call("POST", "/api/trips", op, body)


def act(t, a, dk=None):
    call("POST", "/api/scan/action", sec if a == "gate_in" else dock, {"code": t["code"], "action": a, "dock_id": dk, "source": "mobile"})


plan = []  # (trip, final_stage, gate_in_minutes_ago, wait, dock, post)
free = [c for c in docks]
# today
for i in range(14):
    t = reg(i)
    if i < 5:
        stage = "gate_out"
    elif i < 8:
        stage = "dock_start"
    elif i < 10:
        stage = "dock_end"
    elif i < 12:
        stage = "gate_in"
    else:
        stage = None
    plan.append((t, stage))
used = 0
day_offsets = []
for t, stage in plan:
    if not stage:
        continue
    act(t, "gate_in")
    if stage in ("dock_start", "dock_end", "gate_out"):
        code = ["D2", "D5", "D6"][used % 3] if stage == "dock_start" else ["D1", "D3", "D4"][used % 3]
        act(t, "dock_start", docks[code])
        used += 1
        if stage in ("dock_end", "gate_out"):
            act(t, "dock_end")
            if stage == "gate_out":
                act(t, "gate_out")

# rewrite timestamps so durations look real
con = sqlite3.connect(DB)
now = datetime.utcnow()
local_midnight = (datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) - (datetime.now() - datetime.utcnow()))
cur = con.cursor()
order = {"gate_out": 0, "dock_end": 1, "dock_start": 2, "gate_in": 3, None: 4}
for idx, (t, stage) in enumerate(plan):
    tid = t["id"]
    if stage is None:
        created = now - timedelta(minutes=random.randint(20, 90))
        exp = now + timedelta(minutes=random.randint(20, 200))
        cur.execute("UPDATE trips SET created_at=?, expected_arrival=? WHERE id=?", (created, exp, tid))
        continue
    if stage == "gate_out":
        gi = now - timedelta(minutes=random.randint(200, 420))
    elif stage == "dock_end":
        gi = now - timedelta(minutes=random.randint(90, 160))
    elif stage == "dock_start":
        gi = now - timedelta(minutes=random.randint(40, 120 if idx != 7 else 160))
    else:
        gi = now - timedelta(minutes=random.randint(8, 35))
    created = gi - timedelta(minutes=random.randint(30, 120))
    w = random.randint(8, 30)
    d = random.randint(30, 70)
    pdk = random.randint(6, 15)
    ds = gi + timedelta(minutes=w)
    de = ds + timedelta(minutes=d)
    go = de + timedelta(minutes=pdk)
    if stage == "dock_start":
        ds = min(ds, now - timedelta(minutes=random.randint(10, 60) if idx != 7 else 104))
    times = {"gate_in_at": gi, "dock_start_at": ds if order[stage] <= 2 else None, "dock_end_at": de if order[stage] <= 1 else None,
             "gate_out_at": go if stage == "gate_out" else None}
    cur.execute("UPDATE trips SET created_at=?, gate_in_at=?, dock_start_at=?, dock_end_at=?, gate_out_at=?, expected_arrival=? WHERE id=?",
                (created, times["gate_in_at"], times["dock_start_at"], times["dock_end_at"], times["gate_out_at"], gi - timedelta(minutes=10), tid))
    ev = {"registered": created, "gate_in": times["gate_in_at"], "dock_start": times["dock_start_at"], "dock_end": times["dock_end_at"], "gate_out": times["gate_out_at"]}
    for k, v in ev.items():
        if v:
            cur.execute("UPDATE trip_events SET at=? WHERE trip_id=? AND event=?", (v, tid, k))
con.commit()
con.close()

# previous days: completed trips for the 7-day trend and reports
con = sqlite3.connect(DB)
cur = con.cursor()
for day in range(1, 7):
    for j in range(random.randint(9, 16)):
        gi = (now - timedelta(days=day)).replace(hour=random.randint(3, 12), minute=random.randint(0, 59))
        w, d, pdk = random.randint(8, 40), random.randint(25, 80), random.randint(5, 20)
        ds, de = gi + timedelta(minutes=w), gi + timedelta(minutes=w + d)
        go = de + timedelta(minutes=pdk)
        ref = f"GP{gi:%y%m%d}{j + 1:04d}"
        dk = random.choice(list(docks.values()))
        cur.execute("""INSERT INTO trips (ref_no, code, active_code, status, vehicle_no, vehicle_type, transporter, driver_name,
                driver_mobile, driver_email, purpose, valid_until, po_ref, remarks, gps_url, notify_channels, dock_id, gate_in_at,
                dock_start_at, dock_end_at, gate_out_at, cancel_reason, created_at, updated_at, expected_arrival)
                VALUES (?,?,NULL,'exited',?,?,?,?,?,'',?,?,?,'','', 'email',?,?,?,?,?,'',?,?,?)""",
                    (ref, f"{random.randint(1000, 9999)}", vno(), random.choice(TYPES), random.choice(TR),
                     random.choice(DRIVERS), f"+91 9{random.randint(100000000, 999999999)}", "Unloading", gi + timedelta(hours=20),
                     f"PO-{random.randint(40000, 49999)}", dk, gi, ds, de, go, gi - timedelta(minutes=60), go, gi - timedelta(minutes=10)))
con.commit()
con.close()
print("seeded")
