"""The app as a program: how it runs itself (from source or installed), where it keeps your data,
and its command line. Nothing here touches the real scheduled task or your data folder."""

import os
import unittest
from pathlib import Path
from unittest import mock

from jobalert import cli, paths, schedule


class Program(unittest.TestCase):
    def test_from_source(self):
        with mock.patch.object(paths, "INSTALLED", False):
            cmd = schedule.program()
        self.assertEqual(cmd[1:], ["-m", "jobalert"])

    def test_installed_app_runs_itself(self):
        with mock.patch.object(paths, "INSTALLED", True), \
             mock.patch.object(schedule.sys, "executable", r"C:\Apps\BD Tech Job Alert.exe"):
            self.assertEqual(schedule.program(windowless=True), [r"C:\Apps\BD Tech Job Alert.exe"])

    def test_schedule_checks_input(self):
        with self.assertRaises(ValueError):
            schedule.install(every_minutes=1)
        with self.assertRaises(ValueError):
            schedule.install(first_run="nine")


class DataFolder(unittest.TestCase):
    def folder(self, installed, env):
        with mock.patch.object(paths, "INSTALLED", installed), mock.patch.dict(os.environ, env, clear=False):
            if "JOBALERT_HOME" not in env:
                os.environ.pop("JOBALERT_HOME", None)
            return paths._data_folder()

    def test_installed_app_uses_local_app_data(self):
        self.assertEqual(self.folder(True, {"LOCALAPPDATA": r"C:\Users\x\AppData\Local"}),
                         Path(r"C:\Users\x\AppData\Local") / "BD Tech Job Alert")

    def test_source_uses_the_repository(self):
        self.assertEqual(self.folder(False, {}), paths.CODE_DIR)

    def test_jobalert_home_wins(self):
        self.assertEqual(self.folder(True, {"JOBALERT_HOME": r"D:\jobs"}), Path(r"D:\jobs"))


class CommandLine(unittest.TestCase):
    def test_no_command_opens_the_app(self):
        with mock.patch("jobalert.server.serve") as serve:
            cli.main([])
        serve.assert_called_once_with(8765, open_browser=True)

    def test_check_needs_a_search(self):
        with mock.patch.object(cli, "setup_logging"), \
             mock.patch("jobalert.config.load_config", return_value={"notify": {}}):
            with self.assertRaises(SystemExit) as stop:
                cli.main(["check"])
        self.assertIn("profile", str(stop.exception.code))


if __name__ == "__main__":
    unittest.main()
