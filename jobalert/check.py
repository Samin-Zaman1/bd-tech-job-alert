"""One check: every enabled source, filtered, saved stage by stage, then alerts."""

import logging

from jobalert import paths
from jobalert.matching import experience_ok, fit_score, global_title_skipped, is_match, note_years_asked
from jobalert.notify import job_line, notify, write_report
from jobalert.sources import bangladesh, linkedin
from jobalert.sources.companies import fetch_companies
from jobalert.sources.remote import fetch_global
from jobalert.sources.session import fetch_jobgether, fetch_linkedin_jobs, fetch_linkedin_posts
from jobalert.store import archive_over_experience, archive_unlisted_himalayas, db_connect, merge_duplicates, save_jobs

log = logging.getLogger(__name__)

# Bangladesh boards, in order. The slower sources (company pages, logged-in sessions, remote boards)
# follow in run_check, each saved as soon as it finishes.
SOURCES = {"bdjobs": bangladesh.fetch_bdjobs, "linkedin": linkedin.fetch_linkedin,
           "skilljobs": bangladesh.fetch_skilljobs, "nextjobz": bangladesh.fetch_nextjobz}


def run_check(cfg, force=False):
    """Check every enabled source once: filter, save stage by stage, archive what no longer fits, alert."""
    con = db_connect()
    try:
        _run_check(cfg, con, force)
    finally:
        con.close()


def _run_check(cfg, con, force):
    first_run = con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 0

    reposters = (cfg.get("dedupe") or {}).get("reposters", [])
    found, new = [], []

    def store(jobs):
        """Filter and save one stage's jobs straight away, so a check that is stopped part-way (the
        scheduled task's time limit, a crash) keeps what the earlier stages found."""
        senior = [j for j in jobs if global_title_skipped(cfg, j)]
        if senior:
            log.info("skipped %d global remote jobs with a senior title", len(senior))
        jobs = [j for j in jobs if not global_title_skipped(cfg, j)]
        over = [j for j in jobs if not experience_ok(cfg, j)]
        if over:
            log.info("skipped %d jobs asking for more than %s years", len(over), cfg["filters"]["max_years"])
        jobs = [note_years_asked(j) for j in jobs if experience_ok(cfg, j)]
        for j in jobs:
            j["fit"], j["fit_terms"] = fit_score(cfg, j)
        found.extend(jobs)
        new.extend(save_jobs(con, jobs, reposters))

    for name, fetch in SOURCES.items():
        if not cfg["sources"].get(name):
            continue
        try:
            jobs = [j for j in fetch(cfg) if is_match(cfg, j)]
            log.info("%s: %d matching jobs", name, len(jobs))
            store(jobs)
        except Exception:
            log.exception("Source %s failed", name)
    if cfg["sources"].get("companies"):
        store(fetch_companies(cfg, con, force))
    if cfg["sources"].get("linkedin_posts"):
        store(fetch_linkedin_posts(cfg, con, force))
    if cfg["sources"].get("linkedin_jobs"):
        store(fetch_linkedin_jobs(cfg, con, force))
    if cfg["sources"].get("jobgether"):
        store(fetch_jobgether(cfg, con, force))
    first_global = False
    if cfg["sources"].get("global"):
        global_jobs, first_global = fetch_global(cfg, con, force)
        store(global_jobs)

    merged = merge_duplicates(con, reposters)
    if merged:
        log.info("removed %d duplicate jobs", merged)
    archived = archive_over_experience(cfg, con)
    if archived:
        log.info("archived %d tracked jobs asking for more than %s years", archived, cfg["filters"]["max_years"])
    unlisted = archive_unlisted_himalayas(cfg, con)
    if unlisted:
        log.info("archived %d Himalayas jobs no longer listed", unlisted)
    write_report(con, {j["id"] for j in new})
    log.info("%d new jobs", len(new))

    # The first global search fills the board quietly with one summary alert.
    bd_new = [j for j in new if j.get("region", "bd") != "global"]
    gl_new = [j for j in new if j.get("region") == "global"]
    if first_global:
        if gl_new:
            notify(cfg, gl_new[:3], f"Global remote board ready: {len(gl_new)} SQA jobs open to Bangladesh")
        gl_new = []
    alert = bd_new + gl_new
    if alert:
        if first_run:
            notify(cfg, alert, f"SQA job alert is running — tracking {len(alert)} current jobs")
        else:
            parts = [f"{len(bd_new)} Bangladesh" if bd_new else "", f"{len(gl_new)} global remote" if gl_new else ""]
            notify(cfg, alert, f"{len(alert)} new SQA job{'s' if len(alert) > 1 else ''} "
                               f"({', '.join(p for p in parts if p)})")
    for j in new:
        print(f"[NEW] {job_line(j)}\n      {j['url']}")
    print(f"{len(found)} matching jobs found, {len(new)} new. Report: {paths.REPORT_PATH}")
