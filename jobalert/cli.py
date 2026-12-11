"""Command line.

    py -m jobalert                 # check once, notify about new jobs (what the scheduled task runs)
    py -m jobalert check --all     # same, and check company pages and logged-in sources even if not due yet
    py -m jobalert list            # print the jobs being tracked, newest first
    py -m jobalert test            # send a test notification through every enabled channel
    py -m jobalert ui              # open the web app (--port 8765, --no-browser)
"""

import argparse
import logging
import os
import sys

from jobalert import paths


def setup_logging():
    """Log to sqa_jobs.log, and to the console when there is one (not under pythonw)."""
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
    notify(cfg, [{"title": "Test QA Engineer", "company": "Example Ltd", "source": "Test",
                  "location": "Dhaka", "salary": "", "url": "https://bdjobs.com"}],
           "Job alert — test notification")
    print("Test notification sent.")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="jobalert", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command")
    check = sub.add_parser("check", help="check every source once (the default)")
    check.add_argument("--all", action="store_true",
                       help="also check company pages and logged-in sources that aren't due yet")
    sub.add_parser("list", help="list tracked jobs")
    sub.add_parser("test", help="send a test notification")
    ui = sub.add_parser("ui", help="open the web app")
    ui.add_argument("--port", type=int, default=8765)
    ui.add_argument("--no-browser", action="store_true")
    args = ap.parse_args(argv)

    if args.command == "ui":
        from jobalert import server
        return server.serve(args.port, open_browser=not args.no_browser)
    setup_logging()
    from jobalert.config import load_config
    cfg = load_config()
    if args.command == "list":
        list_jobs()
    elif args.command == "test":
        send_test(cfg)
    else:
        from jobalert.check import run_check
        run_check(cfg, force=getattr(args, "all", False))


if __name__ == "__main__":
    main()
