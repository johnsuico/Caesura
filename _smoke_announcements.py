"""Slice 5 (Announcements) API smoke test against a live runserver/gunicorn.

Prereqs: seed first (fresh or --reset), then start the server:
    cd backend && python manage.py seed_demo --reset
    python manage.py runserver 127.0.0.1:8000        (leave running)
    python _smoke_announcements.py                    (from repo root)
Docker: rebuild the backend image, then
    docker compose exec backend python manage.py seed_demo --reset
    python _smoke_announcements.py
Note: the director round-trip creates one announcement, so re-run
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


def titles(rows):
    return [r["title"] for r in rows]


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
student = login("student")
print("director + parent + student logins OK")

staff = get_all(director, "/api/announcements/")
check("director sees all 6 announcements", len(staff) == 6, str(len(staff)))
check("pinned posts come first", bool(staff) and all(row["is_pinned"] for row in staff[:2]) and titles(staff)[:2] == ["Game Day: Friday vs. East High", "Welcome to Marching Season"], str(titles(staff)[:2]))
check("staff sees expired archive post", "Last Season Recap (archive)" in titles(staff))
check("audience_label rendered", all(r.get("audience_label") for r in staff))

parent_rows = get_all(parent, "/api/announcements/")
# Parent-linked students: Sam (grade 11, Woodwinds, Marching Band) and
# Maya (grade 12, Woodwinds, Marching Band). Therefore the parent sees
# both all-student posts, the ensemble post, and the grade 12 post, but
# not the Brass post or the expired archive post.
check("parent sees exactly the 4 matching live announcements", set(titles(parent_rows)) == {
    "Welcome to Marching Season",
    "Game Day: Friday vs. East High",
    "Senior Section: Regional Competition Reminder",
    "State Qualifier Travel Form Due",
}, str(titles(parent_rows)))
check("parent does not see Brass post", "Brass: Extra Sectional Thursday" not in titles(parent_rows))
check("parent does not see expired archive", "Last Season Recap (archive)" not in titles(parent_rows))

student_rows = get_all(student, "/api/announcements/")
check("student (Sam) sees exactly the 3 matching live announcements", set(titles(student_rows)) == {
    "Welcome to Marching Season",
    "Game Day: Friday vs. East High",
    "State Qualifier Travel Form Due",
}, str(titles(student_rows)))

# Parent read-only
code, _ = call("POST", "/api/announcements/", parent, {"school": 1, "title": "Nope", "body": "x"})
check("parent cannot post (403)", code == 403, str(code))
code, _ = call("DELETE", f"/api/announcements/{staff[0]['id']}/", parent)
check("parent cannot delete (403)", code == 403, str(code))

# Director round-trip: post, validate audience rules, then clean up.
code, post = call("POST", "/api/announcements/", director, {"school": staff[0]["school"], "title": "Smoke Test Post", "body": "Testing", "audience_type": "section", "audience_target": "Brass"})
check("director posts section announcement (201)", code == 201, f"{code} {post}")
if code == 201 and "id" in post:
    check("author stamped from caller", post.get("author") is not None)
    check("audience_label is 'By section: Brass'", post.get("audience_label") == "By section: Brass", str(post.get("audience_label")))
    code, _ = call("DELETE", f"/api/announcements/{post['id']}/", director)
    # 204 is the normal result. 404 is also acceptable here: a retry after a
    # dropped connection can re-send a delete that already succeeded.
    check("director deletes it (204 or 404 if retried)", code in (204, 404), str(code))
else:
    check("author stamped from caller", False)
    check("audience_label is 'By section: Brass'", False)
    check("director deletes it (204 or 404 if retried)", False)

code, _ = call("POST", "/api/announcements/", director, {"school": staff[0]["school"], "title": "Bad grade", "body": "x", "audience_type": "grade", "audience_target": "13"})
check("grade 13 rejected (400)", code == 400, str(code))
code, _ = call("POST", "/api/announcements/", director, {"school": staff[0]["school"], "title": "Bad ensemble", "body": "x", "audience_type": "ensemble", "audience_target": "Marching Band"})
check("ensemble via audience_target rejected (400)", code == 400, str(code))

code, _ = call("GET", "/api/announcements/")
check("unauthenticated -> 401", code == 401, str(code))

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
