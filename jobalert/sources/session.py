"""Sources that use your own logged-in browser session (LinkedIn, Jobgether): run at most every
<key>.check_every_hours, and tell you once when the session needs a new login."""

import datetime as dt
import logging

from jobalert.matching import is_match
from jobalert.notify import notify_desktop
from jobalert.store import meta_get, meta_set

log = logging.getLogger(__name__)


def session_source(cfg, con, force, key, name, search, settings, home):
    """Run a source that uses your own logged-in browser session (config/meta key `key`), at most
    every <key>.check_every_hours. search() returns job records or raises LoginRequired."""
    opts = cfg.get(key) or {}
    prev = meta_get(con, key, {})
    due_before = dt.datetime.now() - dt.timedelta(hours=opts.get("check_every_hours", 6))
    if not force and prev.get("checked") and dt.datetime.fromisoformat(prev["checked"]) > due_before:
        return []
    state = {"checked": dt.datetime.now().isoformat(timespec="seconds"), "found": 0, "error": "", "needs_login": False}
    jobs = []
    try:
        jobs = search()
        state["found"] = len(jobs)
    except ImportError:
        state["error"] = "Playwright isn't installed (py -m pip install playwright)"
    except Exception as exc:
        state["error"] = str(exc)[:300]
        state["needs_login"] = type(exc).__name__ == "LoginRequired"
    if state["error"]:
        log.warning("%s: %s", name, state["error"])
    meta_set(con, key, state)
    if state["needs_login"] and not prev.get("needs_login") and cfg["notify"].get("desktop"):
        try:  # tell you once, not every run
            notify_desktop(f"Job alert: {name.split()[0]} needs you to log in again",
                           f"Open the app → Settings → {settings} → Log in.", home)
        except Exception:
            log.exception("Desktop notification failed")
    return jobs


def fetch_linkedin_posts(cfg, con, force=False):
    """Hiring posts via your logged-in LinkedIn session."""
    def search():
        from jobalert.sources import linkedin_browser
        return linkedin_browser.search_posts(cfg, is_match, log.info)
    return session_source(cfg, con, force, "linkedin_posts", "LinkedIn posts", search,
                           "LinkedIn hiring posts", "https://www.linkedin.com/")


def fetch_linkedin_jobs(cfg, con, force=False):
    """LinkedIn's job search, via your logged-in LinkedIn session: every result, not just the first ~10."""
    def search():
        from jobalert.sources import linkedin_browser
        return linkedin_browser.search_jobs(cfg, is_match, log.info)
    return session_source(cfg, con, force, "linkedin_jobs", "LinkedIn jobs", search,
                           "LinkedIn job search (logged in)", "https://www.linkedin.com/jobs/")


def fetch_jobgether(cfg, con, force=False):
    """Your Jobgether matches, via your logged-in Jobgether session."""
    def search():
        from jobalert.sources import jobgether
        return jobgether.search_matches(cfg, is_match, log.info)
    return session_source(cfg, con, force, "jobgether", "Jobgether matches", search,
                           "Global remote jobs → Jobgether", "https://jobgether.com/talent/matches")
