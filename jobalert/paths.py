"""Where things live.

The code is in the jobalert package; your own files (settings, the job database, the log, browser
sessions) live in the data folder: the repository folder by default, or the folder named by the
JOBALERT_HOME environment variable. None of the data files are committed (see .gitignore).
"""

import os
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
CODE_DIR = PACKAGE.parent  # the folder to run `py -m jobalert` from
CATALOG_DIR = PACKAGE / "catalog"
UI_PATH = PACKAGE / "web" / "ui.html"

ROOT = Path(os.environ.get("JOBALERT_HOME") or CODE_DIR).resolve()
CONFIG_PATH = ROOT / "config.json"  # your settings and secrets
EXAMPLE_CONFIG_PATH = CODE_DIR / "config.example.json"
DB_PATH = ROOT / "jobs.db"
REPORT_PATH = ROOT / "jobs.html"
LOG_PATH = ROOT / "sqa_jobs.log"  # name kept so existing installs keep one log
LINKEDIN_SESSION = ROOT / "linkedin_session"
JOBGETHER_SESSION = ROOT / "jobgether_session"
