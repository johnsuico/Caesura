"""Slice 4 (Music library) API smoke test against a live runserver.

Prereqs: seed first (fresh or --reset), then start the server:
    cd backend && python manage.py seed_demo --reset
    python manage.py runserver 127.0.0.1:8000        (leave running)
    python _smoke_music.py                            (from repo root)
Note: the director round-trip creates one selection/part, so re-run
seed_demo --reset afterwards if you want pristine counts.
"""
import json
import sys
import time
import urllib.error
import urllib.request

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


def get_all(token, path):
    rows = []
    while path:
        if path.startswith(BASE):
            path = path[len(BASE):]
        code, data = call("GET", path, token)
        assert code == 200, (path, code)
        rows += data["results"]
        path = data["next"]
    return rows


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

director = login("director")
parent = login("parent")
print("director + parent logins OK")

selections = get_all(director, "/api/music-selections/")
check("director sees 6 selections", len(selections) == 6, str(len(selections)))
crimson = next((s for s in selections if s["title"] == "Crimson Tide"), None)
check("Crimson Tide has nested parts + part_count 6", bool(crimson) and crimson["part_count"] == 6 and len(crimson["parts"]) == 6, str(crimson and crimson.get("part_count")))

parts = get_all(director, "/api/music-parts/")
check("director sees 22 parts", len(parts) == 22, str(len(parts)))

setlists = get_all(director, "/api/setlists/")
check("director sees 3 setlists", len(setlists) == 3, str(len(setlists)))
check("setlists carry event titles + item counts", all(s.get("event_title") and s.get("item_count") for s in setlists))
items = get_all(director, "/api/setlist-items/")
check("director sees 10 setlist items", len(items) == 10, str(len(items)))
halftime = sorted([i for i in items if i["setlist_title"] == "Halftime Program"], key=lambda i: i["order"])
check("Halftime Program order 1..4", [i["order"] for i in halftime] == [1, 2, 3, 4], str([i["order"] for i in halftime]))

code, found = call("GET", "/api/music-selections/?search=Shaw", director)
check("composer search finds Crimson Tide only", code == 200 and found.get("count") == 1, str(found.get("count")))

# parent: read-only everywhere
check("parent can read selections", len(get_all(parent, "/api/music-selections/")) == 6)
check("parent can read setlists", len(get_all(parent, "/api/setlists/")) == 3)
school_id = selections[0]["school"]
code, _ = call("POST", "/api/music-selections/", parent, {"school": school_id, "title": "Nope"})
check("parent cannot create selection (403)", code == 403, str(code))
code, _ = call("POST", "/api/music-parts/", parent, {"selection": crimson["id"], "instrument": "Bassoon", "copies": 2})
check("parent cannot create part (403)", code == 403, str(code))
code, _ = call("POST", "/api/setlists/", parent, {"school": school_id, "event": setlists[0]["event"], "title": "Nope"})
check("parent cannot create setlist (403)", code == 403, str(code))
code, _ = call("POST", "/api/setlist-items/", parent, {"setlist": setlists[0]["id"], "selection": selections[0]["id"], "order": 99})
check("parent cannot add setlist item (403)", code == 403, str(code))

# director round-trip: new selection + part, duplicate rejections
code, waltz = call("POST", "/api/music-selections/", director, {"school": school_id, "title": "Smoke Test Waltz", "composer": "Smoke", "grade_level": "1.0", "duration_seconds": 120, "publisher": "Smoke Pub"})
check("director creates selection (201)", code == 201, f"{code} {waltz}")
if code == 201 and "id" in waltz:
    code, part = call("POST", "/api/music-parts/", director, {"selection": waltz["id"], "instrument": "Clarinet", "copies": 3, "location": "Smoke shelf"})
    check("director adds part (201)", code == 201, f"{code} {part}")
    code, _ = call("POST", "/api/music-parts/", director, {"selection": waltz["id"], "instrument": "Clarinet", "copies": 2})
    check("duplicate part rejected (400)", code == 400, str(code))
    code, _ = call("POST", "/api/music-parts/", director, {"selection": waltz["id"], "instrument": "Oboe", "copies": 0})
    check("zero copies rejected (400)", code == 400, str(code))
else:
    check("director creates selection (201)", False, str(waltz))

# duplicate setlist item: re-add an existing (setlist, selection) pair
code, _ = call("POST", "/api/setlist-items/", director, {"setlist": halftime[0]["setlist"], "selection": halftime[0]["selection"], "order": 99})
check("duplicate setlist item rejected (400)", code == 400, str(code))

code, _ = call("GET", "/api/music-selections/")
check("unauthenticated -> 401", code == 401, str(code))

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
