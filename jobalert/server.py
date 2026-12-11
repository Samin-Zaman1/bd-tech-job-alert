"""The local web app: http://127.0.0.1:8765, reachable only from this computer.

    py -m jobalert ui [--port 8765] [--no-browser]

Opening it again while it runs just opens another browser tab. It stops by itself once no tab has
been open for IDLE_MINUTES (the page checks in every minute), unless a check is still running.
"""

import base64
import binascii
import datetime as dt
import importlib.util
import json
import re
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from jobalert import ai, cv, paths, profile, schedule, store
from jobalert.config import load_config, save_config, validate_company
from jobalert.dedupe import dup_key
from jobalert.matching import experience_band, explain_match, is_match
from jobalert.salary import salary_usd
from jobalert.sources import discover
from jobalert.sources.companies import fetch_company, global_company_jobs

STATUSES = ("new", "saved", "applied", "dismissed")
MAX_BODY = 12 * 1024 * 1024  # a CV upload (base64) is the largest request
CSRF_HEADER = ("X-Requested-With", "jobalert-ui")
APP_ID = "bd-tech-job-alert"  # how a second launch recognises a running app on the port
IDLE_MINUTES = 10
last_request = time.monotonic()


def _now():
    return dt.datetime.now().isoformat(timespec="seconds")


# --------------------------------------------------------------------------- #
# Background runs (a check, a test notification, a browser login)
# --------------------------------------------------------------------------- #

class Runner:
    """Runs one background command at a time and keeps its output for the page to poll."""

    COMMANDS = {  # arguments to this program (see cli.py)
        "check": ["check", "--all"],
        "test": ["test"],
        "login": ["login", "linkedin"],
        "jobgether_login": ["login", "jobgether"],
    }
    SESSION_KEYS = {"login": "linkedin_posts", "jobgether_login": "jobgether"}

    def __init__(self):
        self.lock = threading.Lock()
        self.state = {"running": False, "kind": None, "output": "", "returncode": None,
                      "started": None, "finished": None}

    def start(self, kind):
        with self.lock:
            if self.state["running"]:
                return False
            self.state = {"running": True, "kind": kind, "output": "", "returncode": None,
                          "started": _now(), "finished": None}
        threading.Thread(target=self._run, args=(kind,), daemon=True).start()
        return True

    def _run(self, kind):
        try:
            proc = subprocess.run([*schedule.program(), *self.COMMANDS[kind]], cwd=paths.CODE_DIR,
                                  capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  creationflags=schedule.NO_WINDOW)
            # The command mirrors its log to stderr; stdout holds the summary lines.
            out, code = proc.stdout.strip() or proc.stderr.strip(), proc.returncode
            if code:
                out = (proc.stdout + "\n" + proc.stderr).strip()
        except Exception as exc:
            out, code = f"Failed to start: {exc}", -1
        key = self.SESSION_KEYS.get(kind)
        if key and code == 0:  # fresh session: clear any "log in again" flag
            with store.connection() as con:
                state = store.meta_get(con, key, {})
                store.meta_set(con, key, {**state, "needs_login": False, "error": ""})
        with self.lock:
            self.state.update(running=False, output=out, returncode=code, finished=_now())

    def snapshot(self):
        with self.lock:
            return dict(self.state)


runner = Runner()


# --------------------------------------------------------------------------- #
# Jobs
# --------------------------------------------------------------------------- #

def list_jobs():
    """Every tracked job, plus salary_usd (the top of the range per year in USD, approximate, for
    sorting by pay) and band / years (the experience asked, for the experience filter and sort)."""
    with store.connection() as con:
        rows = con.execute("SELECT * FROM jobs ORDER BY first_seen DESC, posted DESC").fetchall()
    out = []
    for r in map(dict, rows):
        band, years = experience_band(r)
        out.append({**r, "salary_usd": salary_usd(r["salary"], r["region"]), "band": band, "years": years})
    return out


def update_job(data):
    sets, params = [], []
    if "status" in data:
        if data["status"] not in STATUSES:
            raise ValueError(f"Unknown status {data['status']!r}")
        via = data.get("applied_via", "")
        if via not in ("", "easy_apply"):
            raise ValueError(f"Unknown applied_via {via!r}")
        now = _now()
        sets.append("status=?")
        params.append(data["status"])
        # Keep the first date it was marked applied / saved; clear it when it's moved back out.
        sets.append("applied_at=CASE WHEN ?='applied' THEN COALESCE(NULLIF(applied_at,''), ?) ELSE '' END")
        params += [data["status"], now]
        sets.append("saved_at=CASE WHEN ?='saved' THEN COALESCE(NULLIF(saved_at,''), ?) ELSE '' END")
        params += [data["status"], now]
        sets.append("applied_via=?")
        params.append(via if data["status"] == "applied" else "")
    if "notes" in data:
        sets.append("notes=?")
        params.append(str(data["notes"]))
    if not sets or not data.get("id"):
        raise ValueError("Nothing to update")
    with store.connection() as con:
        con.execute(f"UPDATE jobs SET {', '.join(sets)} WHERE id=?", params + [data["id"]])
        con.commit()
    return {"ok": True}


def _ids(data):
    ids = [str(i) for i in data.get("ids") or [] if i]
    if not ids:
        raise ValueError("No jobs selected")
    return ids


def archive_jobs(data):
    """Move jobs to the Archive (archived: true) or back (false). Status and notes are kept."""
    ids, stamp = _ids(data), (_now() if data.get("archived", True) else "")
    with store.connection() as con:
        con.executemany("UPDATE jobs SET archived_at=? WHERE id=?", [(stamp, i) for i in ids])
        con.commit()
    return {"count": len(ids)}


def delete_jobs(data):
    """Delete archived jobs for good, remembering them (by id and dup_key) so they aren't re-added as new
    from this source or another."""
    ids = _ids(data)
    with store.connection() as con:
        rows = con.execute(f"SELECT id, title, company FROM jobs WHERE archived_at!='' AND id IN "
                           f"({','.join('?' * len(ids))})", ids).fetchall()
        con.executemany("INSERT OR REPLACE INTO removed_jobs (id, removed_at, dup_key) VALUES (?,?,?)",
                        [(r["id"], _now(), dup_key(r["title"], r["company"])) for r in rows])
        con.executemany("DELETE FROM jobs WHERE id=?", [(r["id"],) for r in rows])
        con.commit()
    return {"count": len(rows)}


# --------------------------------------------------------------------------- #
# Settings, companies, sources
# --------------------------------------------------------------------------- #

def put_config(cfg):
    save_config(cfg)
    return {"ok": True}


def company_status():
    with store.connection() as con:
        return {r["name"]: dict(r) for r in con.execute("SELECT * FROM company_status")}


def _meta(key):
    with store.connection() as con:
        return store.meta_get(con, key, {})


def session_source_status(key, folder):
    """Last search and login state of a source that uses your own browser session."""
    installed = importlib.util.find_spec("playwright") is not None
    return {**_meta(key), "installed": installed, "has_session": folder.exists()}


def jobgether_status():
    s = session_source_status("jobgether", paths.JOBGETHER_SESSION)
    s["uses_cookie"] = bool((load_config().get("jobgether") or {}).get("cookie"))
    s["has_session"] = s["has_session"] or s["uses_cookie"]
    return s


def test_company(data):
    """Fetch one company's page now (unsaved settings allowed) without storing anything."""
    c, cfg = data["company"], data["config"]
    validate_company(c)
    try:
        jobs = fetch_company(c)
    except Exception as exc:
        return {"error": str(exc), "jobs": []}
    open_ids = {j["id"] for j in global_company_jobs(cfg, c, jobs)}  # all of them unless board is global
    jobs = [{"title": j["title"], "url": j["url"], "location": j["location"],
             "kept": is_match(cfg, j) and j["id"] in open_ids} for j in jobs]
    return {"error": "", "jobs": sorted(jobs, key=lambda j: not j["kept"])}


def find_company(data):
    """Careers pages for a company name or website, each checked (see sources/discover.py)."""
    return {"found": discover.find(str(data.get("query") or ""))}


def test_filter(data):
    job = {"title": data.get("title", ""), "company": data.get("company", ""), "category": data.get("category")}
    kept, reason = explain_match(data["config"], job)
    return {"kept": kept, "reason": reason}


# --------------------------------------------------------------------------- #
# Your profile: the catalog, reading a CV, building the search
# --------------------------------------------------------------------------- #

def get_catalog():
    """What the profile can be made of, for the setup screen."""
    cat = profile.catalog()
    return {
        "roles": [{k: r[k] for k in ("id", "name", "description")} for r in cat["roles"].values()],
        "skills": [{k: s[k] for k in ("id", "name", "category")} for s in cat["skills"].values()],
        "industries": [{"id": i["id"], "name": i["name"]} for i in cat["industries"].values()],
        "levels": [{"id": k, "max_years": v["max_years"], "label": v.get("label", k.title())}
                   for k, v in cat["common"]["levels"].items()],
        "cities": ["Dhaka", "Chattogram", "Sylhet", "Khulna", "Rajshahi"],
    }


def read_cv(data):
    """A CV sent as {"filename", "data": base64} or {"text"} -> what it shows, plus its text (kept by
    the page only, for AI suggestions)."""
    if data.get("text"):
        text = str(data["text"])
    else:
        try:
            raw = base64.b64decode(data.get("data") or "", validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("The file didn't upload correctly. Try again.")
        try:
            text = cv.read_text(raw, data.get("filename") or "")
        except cv.CVError as exc:
            raise ValueError(str(exc))
    try:
        found = cv.analyze(text)
    except cv.CVError as exc:
        raise ValueError(str(exc))
    return {**found, "text": text}


def _built(data):
    p = {**profile.default_profile(), **(data.get("profile") or {})}
    return profile.build_config(p, load_config())


def preview_profile(data):
    """The search a profile would build, without saving it."""
    cfg = _built(data)
    return {"summary": profile.summary(cfg), "search_keywords": cfg["search_keywords"],
            "post_queries": cfg["linkedin_posts"]["queries"], "fit": cfg["fit"]["terms"],
            "roles": [r["name"] for r in cfg["filters"]["roles"]], "max_years": cfg["filters"]["max_years"],
            "companies": sum(c.get("enabled", True) for c in cfg["companies"]["list"])}


def save_profile(data):
    """Build the search from a profile and save it. Logged-in sources are never switched on here."""
    save_config(_built(data))
    return {"ok": True}


def ai_status():
    return {"installed": ai.available(), "has_key": bool(ai.api_key(load_config()))}


def ai_suggest(data):
    try:
        return ai.suggest(data.get("cv_text") or "", data.get("profile") or {}, load_config())
    except ai.AIError as exc:
        raise ValueError(str(exc))


# --------------------------------------------------------------------------- #
# Scheduled task
# --------------------------------------------------------------------------- #

def schedule_action(data):
    action = data.get("action")
    if action == "install":
        return schedule.install(int(data.get("interval_minutes") or 720))
    if action in ("enable", "disable", "remove"):
        return {"enable": schedule.resume, "disable": schedule.pause, "remove": schedule.remove}[action]()
    raise ValueError(f"Unknown action {action!r}")


def read_log(lines=300):
    if not paths.LOG_PATH.exists():
        return {"log": ""}
    return {"log": "\n".join(paths.LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:])}


# --------------------------------------------------------------------------- #
# HTTP
# --------------------------------------------------------------------------- #

def _run(kind):
    def start(_data):
        return (200 if runner.start(kind) else 409), runner.snapshot()
    return start


GET_ROUTES = {
    "/api/jobs": list_jobs,
    "/api/config": load_config,
    "/api/run": runner.snapshot,
    "/api/schedule": schedule.status,
    "/api/log": read_log,
    "/api/company-status": company_status,
    "/api/linkedin-posts": lambda: session_source_status("linkedin_posts", paths.LINKEDIN_SESSION),
    "/api/jobgether": jobgether_status,
    "/api/global-status": lambda: _meta("global"),
    "/api/catalog": get_catalog,
    "/api/ai": ai_status,
    "/api/ping": lambda: {"app": APP_ID},
}

POST_ROUTES = {
    "/api/job": update_job,
    "/api/jobs/archive": archive_jobs,
    "/api/jobs/delete": delete_jobs,
    "/api/config": put_config,
    "/api/filter-test": test_filter,
    "/api/company-test": test_company,
    "/api/company-find": find_company,
    "/api/schedule": schedule_action,
    "/api/cv": read_cv,
    "/api/profile/preview": preview_profile,
    "/api/profile": save_profile,
    "/api/ai/suggest": ai_suggest,
    "/api/run": _run("check"),
    "/api/test": _run("test"),
    "/api/linkedin-login": _run("login"),
    "/api/jobgether-login": _run("jobgether_login"),
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console quiet
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _local_only(self):
        # Reject requests addressed to another host name (DNS rebinding).
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        return host in ("127.0.0.1", "localhost")

    def _respond(self, fn, *args):
        try:
            result = fn(*args)
            code, body = result if isinstance(result, tuple) else (200, result)
            self._send(code, body)
        except (ValueError, KeyError, re.error) as exc:  # ConfigError is a ValueError
            self._send(400, {"error": str(exc)})
        except Exception as exc:
            self._send(500, {"error": str(exc)})

    def handle_one_request(self):
        global last_request
        last_request = time.monotonic()
        super().handle_one_request()

    def do_GET(self):
        if not self._local_only():
            return self._send(403, {"error": "forbidden"})
        path = self.path.split("?")[0]
        if path == "/":
            return self._send(200, paths.UI_PATH.read_bytes(), "text/html; charset=utf-8")
        if path not in GET_ROUTES:
            return self._send(404, {"error": "not found"})
        self._respond(GET_ROUTES[path])

    def do_POST(self):
        # The custom header forces a CORS preflight, which this server never approves, so other sites
        # can't post here.
        if not self._local_only() or self.headers.get(CSRF_HEADER[0]) != CSRF_HEADER[1]:
            return self._send(403, {"error": "forbidden"})
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            return self._send(413, {"error": "That's too large to upload (12 MB at most)"})
        path = self.path.split("?")[0]
        if path not in POST_ROUTES:
            return self._send(404, {"error": "not found"})
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return self._send(400, {"error": "The request wasn't valid JSON"})
        self._respond(POST_ROUTES[path], data)


class AppServer(ThreadingHTTPServer):
    # On Windows, address reuse lets a second program bind a port that is already taken.
    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True


def _already_running(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=2) as r:
            return json.load(r).get("app") == APP_ID
    except Exception:
        return False


def _stop_when_idle(server):
    while True:
        time.sleep(30)
        idle = time.monotonic() - last_request > IDLE_MINUTES * 60
        if idle and not runner.snapshot()["running"]:
            return server.shutdown()


def serve(port=8765, open_browser=True):
    """Serve the app on the first free port from `port`, or open the copy that is already running."""
    store.db_connect().close()  # create or upgrade the database before the first request
    for p in range(port, port + 10):
        if _already_running(p):
            if open_browser:
                webbrowser.open(f"http://127.0.0.1:{p}/")
            return
        try:
            server = AppServer(("127.0.0.1", p), Handler)
            break
        except OSError:  # taken by another program
            continue
    else:
        raise SystemExit(f"Ports {port}-{port + 9} are all in use")
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Job Alert running at {url}  (Ctrl+C to stop; it stops by itself {IDLE_MINUTES} minutes "
          "after its last browser tab closes)")
    if open_browser:
        webbrowser.open(url)
    threading.Thread(target=_stop_when_idle, args=(server,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
