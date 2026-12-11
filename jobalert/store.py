"""The SQLite store (jobs.db): schema, saving new jobs once, merging duplicates, archiving."""

import contextlib
import datetime as dt
import json
import logging
import sqlite3

from jobalert import paths
from jobalert.dedupe import dedup_index, dup_key, keep_first
from jobalert.matching import experience_ok, global_title_skipped

log = logging.getLogger(__name__)


def db_connect():
    con = sqlite3.connect(paths.DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY, source TEXT, title TEXT, company TEXT,
            location TEXT, url TEXT, posted TEXT, deadline TEXT, salary TEXT,
            experience TEXT, first_seen TEXT, last_seen TEXT
        )""")
    # Columns managed from the web UI (app.py); added to older databases on demand.
    cols = {r["name"] for r in con.execute("PRAGMA table_info(jobs)")}
    if "status" not in cols:
        con.execute("ALTER TABLE jobs ADD COLUMN status TEXT NOT NULL DEFAULT 'new'")
    if "notes" not in cols:
        con.execute("ALTER TABLE jobs ADD COLUMN notes TEXT NOT NULL DEFAULT ''")
    if "archived_at" not in cols:  # set = moved to the Archive; status and notes are kept
        con.execute("ALTER TABLE jobs ADD COLUMN archived_at TEXT NOT NULL DEFAULT ''")
    # Board ("bd" = Bangladesh, "global" = remote anywhere), work arrangement, who may apply, and fit.
    for col, decl in (("region", "TEXT NOT NULL DEFAULT 'bd'"), ("work_mode", "TEXT NOT NULL DEFAULT ''"),
                      ("eligibility", "TEXT NOT NULL DEFAULT ''"), ("open_to_bd", "INTEGER NOT NULL DEFAULT 1"),
                      ("fit", "INTEGER NOT NULL DEFAULT 0"), ("fit_terms", "TEXT NOT NULL DEFAULT ''"),
                      ("applied_at", "TEXT NOT NULL DEFAULT ''"),  # when you marked it applied
                      ("applied_via", "TEXT NOT NULL DEFAULT ''"),  # how: "" or "easy_apply" (LinkedIn Easy Apply)
                      ("saved_at", "TEXT NOT NULL DEFAULT ''")):  # when you saved it for later
        if col not in cols:
            con.execute(f"ALTER TABLE jobs ADD COLUMN {col} {decl}")
    # Jobs deleted for good: remembered (by id and by dup_key) so a posting that's still online
    # doesn't come back as new, from the same source or another one.
    con.execute("CREATE TABLE IF NOT EXISTS removed_jobs (id TEXT PRIMARY KEY, removed_at TEXT)")
    if "dup_key" not in {r["name"] for r in con.execute("PRAGMA table_info(removed_jobs)")}:
        con.execute("ALTER TABLE removed_jobs ADD COLUMN dup_key TEXT NOT NULL DEFAULT ''")
    con.execute("""
        CREATE TABLE IF NOT EXISTS company_status (
            name TEXT PRIMARY KEY, checked TEXT, found INTEGER, matched INTEGER, error TEXT
        )""")
    con.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
    return con


@contextlib.contextmanager
def connection():
    """db_connect() for a with-block: the connection is closed at the end."""
    con = db_connect()
    try:
        yield con
    finally:
        con.close()


def meta_get(con, key, default=None):
    row = con.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return json.loads(row["value"]) if row else default


def meta_set(con, key, value):
    con.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, json.dumps(value)))
    con.commit()


def merge_duplicates(con, reposters=()):
    """Delete stored jobs that duplicate another one (e.g. saved before a duplicate rule caught them),
    keeping any you've touched (status, notes, saved, applied). Copies go in keep_first order.
    Returns how many were deleted."""
    match = dedup_index(reposters)
    rows = sorted(map(dict, con.execute("SELECT * FROM jobs ORDER BY first_seen")), key=keep_first(reposters))
    now = dt.datetime.now().isoformat(timespec="seconds")
    gone = [r["id"] for r in rows if match(r) and r["status"] == "new"
            and not (r["notes"] or r["saved_at"] or r["applied_at"])]
    # remembered by id only: the original keeps the dup_key and absorbs this copy if it shows up again
    con.executemany("INSERT OR REPLACE INTO removed_jobs (id, removed_at, dup_key) VALUES (?,?,'')",
                    [(i, now) for i in gone])
    con.executemany("DELETE FROM jobs WHERE id=?", [(i,) for i in gone])
    con.commit()
    return len(gone)


def save_jobs(con, jobs, reposters=()):
    """Insert/refresh jobs and return the ones never seen before. A job already tracked under another
    id (same company and title from another source, reposted, or a reposter's copy) is a duplicate:
    it only refreshes the tracked one's last_seen."""
    now = dt.datetime.now().isoformat(timespec="seconds")
    new = []
    order = keep_first(reposters)
    match = dedup_index(reposters)
    for r in sorted(map(dict, con.execute("SELECT * FROM jobs ORDER BY first_seen")), key=order):
        match(r)
    removed_ids, removed_keys = set(), set()
    for r in con.execute("SELECT id, dup_key FROM removed_jobs"):
        removed_ids.add(r["id"])
        if r["dup_key"]:
            removed_keys.add(r["dup_key"])
    for j in sorted(jobs, key=order):
        key = dup_key(j["title"], j["company"]) or j["id"]
        if j["id"] in removed_ids or key in removed_keys:
            continue
        j = {"region": "bd", "work_mode": "", "eligibility": "", "open_to_bd": 1, "fit": None, "fit_terms": None, **j}
        exists = con.execute("SELECT 1 FROM jobs WHERE id=?", (j["id"],)).fetchone()
        tracked = None if exists else match(j)
        if tracked:  # same job under another id
            con.execute("UPDATE jobs SET last_seen=? WHERE id=?", (now, tracked))
            continue
        if exists:  # refresh the labels and fit too, so jobs saved before they existed get them
            con.execute("UPDATE jobs SET last_seen=:now, work_mode=COALESCE(NULLIF(:work_mode,''), work_mode),"
                        " eligibility=COALESCE(NULLIF(:eligibility,''), eligibility),"
                        " open_to_bd=CASE WHEN :eligibility='' THEN open_to_bd ELSE :open_to_bd END,"
                        " experience=COALESCE(NULLIF(:experience,''), experience),"
                        " fit=COALESCE(:fit, fit), fit_terms=COALESCE(:fit_terms, fit_terms) WHERE id=:id",
                        {**j, "now": now})
        else:
            con.execute(
                "INSERT INTO jobs (id, source, title, company, location, url, posted, deadline, salary, experience,"
                " first_seen, last_seen, region, work_mode, eligibility, open_to_bd, fit, fit_terms) VALUES (:id,"
                ":source,:title,:company,:location,:url,:posted,:deadline,:salary,:experience,:first_seen,"
                ":first_seen,:region,:work_mode,:eligibility,:open_to_bd,COALESCE(:fit,0),COALESCE(:fit_terms,''))",
                {**j, "first_seen": now})
            new.append(j)
    con.commit()
    return new


def archive_over_experience(cfg, con):
    """Archive tracked jobs you haven't touched (new, no notes) that ask for more than
    filters.max_years, judged by their stored experience field (see note_years_asked), or that are
    Global jobs with a title global.skip_title drops. Returns how many."""
    now = dt.datetime.now().isoformat(timespec="seconds")
    rows = con.execute("SELECT id, title, experience, region FROM jobs WHERE archived_at='' AND status='new'"
                       " AND notes='' AND saved_at='' AND applied_at=''").fetchall()
    ids = [r["id"] for r in rows if not experience_ok(cfg, dict(r)) or global_title_skipped(cfg, dict(r))]
    con.executemany("UPDATE jobs SET archived_at=? WHERE id=?", [(now, i) for i in ids])
    con.commit()
    return len(ids)


def archive_unlisted_himalayas(cfg, con):
    """Archive tracked Himalayas jobs you haven't touched (new, no notes) that its searches haven't
    returned for himalayas.archive_after_days: Himalayas takes postings down early, and their page
    then redirects to himalayas.app/jobs. Only after a search that worked. Returns how many."""
    days = ((cfg.get("global") or {}).get("himalayas") or {}).get("archive_after_days", 7)
    ran = meta_get(con, "global", {})
    if not days or "found" not in ran.get("sources", {}).get("himalayas", {}):
        return 0
    cutoff = (dt.datetime.fromisoformat(ran["checked"]) - dt.timedelta(days=days)).isoformat(timespec="seconds")
    now = dt.datetime.now().isoformat(timespec="seconds")
    cur = con.execute("UPDATE jobs SET archived_at=? WHERE source='Himalayas' AND archived_at='' AND status='new'"
                      " AND notes='' AND saved_at='' AND applied_at='' AND last_seen<?", (now, cutoff))
    con.commit()
    return cur.rowcount
