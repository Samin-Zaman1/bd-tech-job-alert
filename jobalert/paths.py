"""Where things live.

The code is in the jobalert package. Your own files (settings, the job database, the log, browser
sessions) live in the data folder:
- the folder named by the JOBALERT_HOME environment variable, if set;
- for the installed app, %LOCALAPPDATA%/BD Tech Job Alert (kept when the app is uninstalled);
- otherwise, run from the source code, the repository folder (the data files are in .gitignore).
"""

import os
import sys
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
CODE_DIR = PACKAGE.parent  # the folder to run `py -m jobalert` from
CATALOG_DIR = PACKAGE / "catalog"
UI_PATH = PACKAGE / "web" / "ui.html"

INSTALLED = getattr(sys, "frozen", False)  # the installed app, built with PyInstaller


def _data_folder():
    if os.environ.get("JOBALERT_HOME"):
        return Path(os.environ["JOBALERT_HOME"])
    if INSTALLED:
        return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "BD Tech Job Alert"
    return CODE_DIR


ROOT = _data_folder().resolve()
ROOT.mkdir(parents=True, exist_ok=True)
CONFIG_PATH = ROOT / "config.json"  # your settings and secrets
EXAMPLE_CONFIG_PATH = CODE_DIR / "config.example.json"
DB_PATH = ROOT / "jobs.db"
REPORT_PATH = ROOT / "jobs.html"
LOG_PATH = ROOT / "jobalert.log"
LINKEDIN_SESSION = ROOT / "linkedin_session"
JOBGETHER_SESSION = ROOT / "jobgether_session"
