"""Slice 6 (Dashboard) API smoke test against a live runserver/gunicorn.

Prereqs: seed first (fresh or --reset), then start the server:
    cd backend && python manage.py seed_demo --reset
    python manage.py runserver 127.0.0.1:8000        (leave running)
    python _smoke_dashboard.py                       (from repo root)
Docker: rebuild the backend image, then
    docker compose exec backend python manage.py seed_demo --reset
    python _smoke_dashboard.py
Note: assertions use seed-stable invariants (role scoping, current-year
fee totals, overdue/repair counts) rather than exact "today" events --
the seed offsets events by days, so today is usually empty. The script
only reads, so it leaves the database untouched.
"""
import json
import sys
import time
import urllib.error
import urllib.request
from decimal import Decimal

BASE = "http://127.0.0.1:8000"
passed = failed = 0

# Retry transport errors (connection resets from a restarting container or
# Docker port-forward blips) with backoff, and treat 502/503/504 the same
# way -- they mean "server not up yet", not a real response.
_RETRY_DELAYS = (1, 2, 3, 5, 8, 10, 10, 10)  # ~49s window for a restart


def call(method, path, token=None, body=None):
    last = None
    for delay in (*_RETRY_DELAYS, None):
        try:
            req = urllib.request.Request(BASE + path, method=method)
            data = None
            if body is not None:
                data = json.dumps(body).encode()
                req.add_header("Content-Type", "application/json")
            if token:
                req.add_header("Authorization", f"Bearer {token}")
            with urllib.request.urlopen(req, data=data, timeout=10) as resp:
                return resp.status, json.loads(resp.read() or b"null")
        except urllib.error.HTTPError as e:
            if e.code in (502, 503, 504) and delay is not None:
                last = f"HTTP {e.code}"
                time.sleep(delay)
                continue
            raw = e.read() or b"null"
            try:
                return e.code, json.loads(raw)
            except json.JSONDecodeError:
                return e.code, {"_raw": raw.decode(errors="replace")[:200]}
        except (ConnectionError, OSError) as exc:
            last = exc
            if delay is not None:
                time.sleep(delay)
    raise RuntimeError(f"transport failed for {method} {path}: {last}")


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  PASS {name}")
    else:
        failed += 1
        print(f"  FAIL {name} {detail}")


def login(username):
    code, data = call("POST", "/api/auth/token/", body={"username": username, "password": "caesura-core-demo"})
    assert code == 200, (username, code, data)
    return data["access"]


def dashboard(token):
    code, data = call("GET", "/api/dashboard/", token)
    assert code == 200, (code, data)
    return data


def dec(value):
    return Decimal(str(value))


print("health")
# Pre-flight: wait for the server (e.g. container still starting) before
# counting the health check itself.
for _ in range(60):
    try:
        with urllib.request.urlopen(BASE + "/api/health/", timeout=5) as resp:
            if resp.status == 200:
                break
    except (ConnectionError, OSError, urllib.error.HTTPError):
        time.sleep(1)
else:
    print("  FAIL server never became healthy at", BASE)
    sys.exit(1)
code, _ = call("GET", "/api/health/")
check("health 200", code == 200)

code, _ = call("GET", "/api/dashboard/")
check("unauthenticated dashboard -> 401", code == 401, str(code))

director = login("director")
parent = login("parent")
student = login("student")
print("director + parent + student logins OK")

# --- Director: sees the whole school ---
d = dashboard(director)
check("director dashboard has all sections", set(d) >= {
    "school", "school_year", "generated_at", "today", "upcoming_games",
    "overdue_checkouts", "pending_repairs", "fees_outstanding",
    "recent_announcements",
}, str(sorted(d)))
check("director school is Riverbend", bool(d.get("school")) and d["school"]["name"] == "Riverbend High School", str(d.get("school")))
check("director has a current school year", bool(d.get("school_year")) and "-" in d["school_year"]["label"], str(d.get("school_year")))
check("today events all start on today.date", all(e["starts_at"][:10] == d["today"]["date"] for e in d["today"]["events"]), str(d["today"]))
check("today events have call_time field", all("call_time" in e for e in d["today"]["events"]), str(d["today"]))
check("upcoming_games are games/competitions after today", all(
    e["event_type"] in ("game", "competition") and e["starts_at"][:10] > d["today"]["date"]
    for e in d["upcoming_games"]
), str(d["upcoming_games"]))
check("upcoming_games are sorted by start", [e["starts_at"] for e in d["upcoming_games"]] == sorted(e["starts_at"] for e in d["upcoming_games"]), str(d["upcoming_games"]))
check("director sees all 4 overdue checkouts", d["overdue_checkouts"]["count"] == 4 and len(d["overdue_checkouts"]["items"]) == 4 and all(c["is_overdue"] for c in d["overdue_checkouts"]["items"]), str(d["overdue_checkouts"]))
check("director sees 2 pending repairs", d["pending_repairs"]["count"] == 2 and all(t["status"] in ("open", "in_progress") for t in d["pending_repairs"]["items"]), str(d["pending_repairs"]))
check("director pending repairs are the open ones", {t["issue"] for t in d["pending_repairs"]["items"]} == {"Sticky low C key", "Valve 2 sticking"}, str(d["pending_repairs"]))
fees = d["fees_outstanding"]
check("director fees: 63 fees for 18 students", bool(fees) and fees["totals"]["fees"] == 63 and fees["totals"]["students"] == 18, str(fees and fees["totals"]))
check("director fees balance = assessed - paid", bool(fees) and dec(fees["totals"]["balance"]) == dec(fees["totals"]["assessed"]) - dec(fees["totals"]["paid"]), str(fees and fees["totals"]))
check("director fees by_status sums to 63", bool(fees) and sum(fees["by_status"].values()) == 63, str(fees and fees["by_status"]))
check("director outstanding sorted by balance desc", bool(fees) and [dec(f["balance"]) for f in fees["outstanding"]] == sorted((dec(f["balance"]) for f in fees["outstanding"]), reverse=True), str(fees and fees["outstanding"]))
ann = d["recent_announcements"]
check("director announcements capped at 5", len(ann) == 5, str(len(ann)))
check("director pinned posts first", bool(ann) and all(a["is_pinned"] for a in ann[:2]) and {a["title"] for a in ann[:2]} == {"Game Day: Friday vs. East High", "Welcome to Marching Season"}, str([a["title"] for a in ann]))
check("staff sees expired archive post", "Last Season Recap (archive)" in [a["title"] for a in ann], str([a["title"] for a in ann]))

# --- Parent: only linked children (Sam + Maya), shared schedule/repairs ---
p = dashboard(parent)
check("parent overdue scoped to Maya only", p["overdue_checkouts"]["count"] == 1 and p["overdue_checkouts"]["items"][0]["student_full_name"] == "Maya Rivera", str(p["overdue_checkouts"]))
pf = p["fees_outstanding"]
check("parent fees: Sam + Maya totals", bool(pf) and dec(pf["totals"]["assessed"]) == Decimal("1115.00") and dec(pf["totals"]["paid"]) == Decimal("605.00") and dec(pf["totals"]["balance"]) == Decimal("510.00") and pf["totals"]["fees"] == 7 and pf["totals"]["students"] == 2, str(pf and pf["totals"]))
check("parent fees by_status", bool(pf) and pf["by_status"] == {"paid": 3, "partial": 2, "unpaid": 2}, str(pf and pf["by_status"]))
check("parent announcements are the 4 matching live posts", {a["title"] for a in p["recent_announcements"]} == {
    "Welcome to Marching Season", "Game Day: Friday vs. East High",
    "Senior Section: Regional Competition Reminder", "State Qualifier Travel Form Due",
}, str([a["title"] for a in p["recent_announcements"]]))
check("parent sees shared upcoming games", [e["title"] for e in p["upcoming_games"]] == [e["title"] for e in d["upcoming_games"]], str(p["upcoming_games"]))
check("parent sees equipment-wide repairs", p["pending_repairs"]["count"] == 2, str(p["pending_repairs"]))

# --- Student (Sam): only himself ---
s = dashboard(student)
check("student overdue scoped to self (none)", s["overdue_checkouts"]["count"] == 0 and s["overdue_checkouts"]["items"] == [], str(s["overdue_checkouts"]))
sf = s["fees_outstanding"]
check("student fees: Sam only", bool(sf) and dec(sf["totals"]["assessed"]) == Decimal("575.00") and dec(sf["totals"]["paid"]) == Decimal("365.00") and dec(sf["totals"]["balance"]) == Decimal("210.00") and sf["totals"]["fees"] == 4 and sf["totals"]["students"] == 1, str(sf and sf["totals"]))
check("student announcements are the 3 matching live posts", {a["title"] for a in s["recent_announcements"]} == {
    "Welcome to Marching Season", "Game Day: Friday vs. East High", "State Qualifier Travel Form Due",
}, str([a["title"] for a in s["recent_announcements"]]))

code, _ = call("POST", "/api/dashboard/", director, {})
check("dashboard is read-only (POST -> 405)", code == 405, str(code))

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
