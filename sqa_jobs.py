"""Launcher kept for existing scheduled tasks and habits; the code is in the jobalert package.

    py sqa_jobs.py [--all]   ==  py -m jobalert check [--all]
    py sqa_jobs.py --list    ==  py -m jobalert list
    py sqa_jobs.py --test    ==  py -m jobalert test
"""

import sys

from jobalert.cli import main

if __name__ == "__main__":
    args = sys.argv[1:]
    if "--list" in args:
        main(["list"])
    elif "--test" in args:
        main(["test"])
    else:
        main(["check", *(["--all"] if "--all" in args else [])])
