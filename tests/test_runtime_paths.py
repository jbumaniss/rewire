import unittest
from pathlib import Path

from rewire_core.config import data_directory, restart_command


class RuntimePathTests(unittest.TestCase):
    def test_source_keeps_repository_settings(self):
        self.assertEqual(data_directory(source_root="example"), Path("example"))

    def test_packaged_settings_are_outside_the_bundle(self):
        self.assertEqual(data_directory(frozen=True, local_appdata="local"), Path("local") / "Rewire")

    def test_restart_commands_use_the_right_entry_point(self):
        self.assertEqual(restart_command(frozen=True, executable="Rewire.exe"), ["Rewire.exe"])
        self.assertEqual(restart_command(executable="python.exe", entry_point="rewire.pyw"),
                         ["python.exe", "rewire.pyw"])
