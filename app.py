"""Launcher for the web app; the code is in the jobalert package.

    py app.py [--port 8765] [--no-browser]   ==  py -m jobalert ui [...]
"""

import sys

from jobalert.cli import main

if __name__ == "__main__":
    main(["ui", *sys.argv[1:]])
