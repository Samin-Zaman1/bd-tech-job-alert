"""Command line.

    py -m jobalert                 # open the app (the same as: ui)
    py -m jobalert check           # check once and alert about new jobs (what the scheduled task runs)
    py -m jobalert check --all     # same, and check company pages and logged-in sources even if not due yet
    py -m jobalert check --dry-run # search and print what matches; saves nothing, sends no alerts
    py -m jobalert list            # print the jobs being tracked, newest first
    py -m jobalert test            # send a test notification through every enabled channel
    py -m jobalert ui              # open the app (--port 8765, --no-browser)
    py -m jobalert login linkedin  # sign in for the logged-in sources (or: login jobgether)
    py -m jobalert schedule install | status | pause | resume | remove   # the background checks

The installed app takes the same commands: "BD Tech Job Alert.exe" check.
"""

import argparse
import json
import logging
import os
import shutil
import sys
import tempfile
from pathlib import Path

from jobalert import paths


def setup_logging():
    """Log to jobalert.log, and to the console when there is one (not under pythonw)."""
    handlers = [logging.FileHandler(paths.LOG_PATH, encoding="utf-8")]
    if sys.stderr:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=handlers)
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    else:  # running windowless under pythonw (Task Scheduler)
        sys.stdout = open(os.devnull, "w")


def list_jobs():
    from jobalert import store
    con = store.db_connect()
    try:
        for r in con.execute("SELECT * FROM jobs WHERE archived_at='' ORDER BY first_seen DESC, posted DESC"):
            print(f"{r['first_seen'][:16]}  {r['title']} — {r['company']} [{r['source']}]\n"
                  f"                  {r['url']}")
    finally:
        con.close()


def send_test(cfg):
    from jobalert.notify import notify
    notify(cfg, [{"title": "Software Engineer (test alert)", "company": "Example Ltd", "source": "Test",
                  "location": "Dhaka", "salary": "", "url": "https://bdjobs.com"}],
           "Job alert — test notification")
    print("Test notification sent.")


def dry_run(cfg, force):
    """A check against a throwaway copy of the job database, with alerts off: what it would find
    and which jobs would be new, with nothing saved."""
    from jobalert.check import run_check
    with tempfile.TemporaryDirectory() as tmp:
        if paths.DB_PATH.exists():
            shutil.copyfile(paths.DB_PATH, Path(tmp) / "jobs.db")
        paths.DB_PATH, paths.REPORT_PATH = Path(tmp) / "jobs.db", Path(tmp) / "jobs.html"
        run_check({**cfg, "notify": {"desktop": False}}, force=force)
    print("Dry run: nothing was saved and no alerts were sent.")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="jobalert", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command")
    check = sub.add_parser("check", help="check every source once")
    check.add_argument("--all", action="store_true",
                       help="also check company pages and logged-in sources that aren't due yet")
    check.add_argument("--dry-run", action="store_true",
                       help="search and print what matches, without saving or sending alerts")
    sub.add_parser("list", help="list tracked jobs")
    sub.add_parser("test", help="send a test notification")
    ui = sub.add_parser("ui", help="open the app (the default)")
    ui.add_argument("--port", type=int, default=8765)
    ui.add_argument("--no-browser", action="store_true")
    login = sub.add_parser("login", help="sign in for a logged-in source, in its own Chrome window")
    login.add_argument("site", choices=["linkedin", "jobgether"])
    sched = sub.add_parser("schedule", help="the background checks (a Windows scheduled task)")
    sched.add_argument("action", choices=["install", "status", "pause", "resume", "remove"])
    sched.add_argument("--every", type=int, default=720, metavar="MINUTES", help="default 720: twice a day")
    sched.add_argument("--first", default="09:00", metavar="HH:MM", help="time of the first check, default 09:00")
    args = ap.parse_args(argv)

    if args.command in (None, "ui"):
        from jobalert import server
        return server.serve(getattr(args, "port", 8765), open_browser=not getattr(args, "no_browser", False))
    if args.command == "schedule":
        from jobalert import schedule
        if args.action == "install":
            info = schedule.install(args.every, args.first)
        else:
            info = getattr(schedule, args.action)()
        return print(json.dumps(info, indent=1) if info else "No scheduled checks.")
    if args.command == "login":
        if args.site == "linkedin":
            from jobalert.sources.linkedin_browser import login as sign_in
        else:
            from jobalert.sources.jobgether import login as sign_in
        ok = sign_in()
        print("Logged in." if ok else "Login not completed (window closed or timed out).")
        sys.exit(0 if ok else 1)
    setup_logging()
    from jobalert.config import load_config
    cfg = load_config()
    if args.command == "list":
        list_jobs()
    elif args.command == "test":
        send_test(cfg)
    elif not cfg.get("search_keywords"):
        sys.exit("No search set up yet: open the app and fill in your profile.")
    elif getattr(args, "dry_run", False):
        dry_run(cfg, force=args.all)
    else:
        from jobalert.check import run_check
        run_check(cfg, force=getattr(args, "all", False))


if __name__ == "__main__":
    main()
