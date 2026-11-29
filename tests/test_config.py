import json
import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import patch

from rewire_core.domain.settings import AimSettings, Settings, UnsupportedSettingsVersion
from rewire_core.infrastructure.persistence.json_settings import JsonSettingsRepository


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "config.json"
        self.repository = JsonSettingsRepository(self.path)

    def write(self, raw):
        self.path.write_text(json.dumps(raw), encoding="utf-8")

    def test_existing_xbox_config_preserves_settings_and_disables_optional_devices(self):
        self.write({
            "version": 2, "console": "xbox", "aim": {"sensitivity": 11},
            "layouts": {"foot": {"W": ["LS_UP"]}}
        })
        cfg = self.repository.load()
        self.assertEqual(cfg.console, "xbox")
        self.assertEqual(cfg.aim.sensitivity, 11)
        self.assertEqual(cfg.layouts["foot"]["W"], ("LS_UP",))
        self.assertFalse(cfg.physical_controller)
        self.assertFalse(cfg.hide_physical_controller)

    def test_optional_controller_settings_are_explicit(self):
        self.write({"version": 2, "console": "ps",
                    "physical_controller": True, "hide_physical_controller": True})
        cfg = self.repository.load()
        self.assertTrue(cfg.physical_controller)
        self.assertTrue(cfg.hide_physical_controller)

    def test_missing_file_requires_console_picker_without_writing(self):
        cfg = self.repository.load()
        self.assertIsNone(cfg.console)
        self.assertFalse(self.path.exists())

    def test_invalid_fields_recover_without_discarding_valid_settings(self):
        self.write({"version": 2, "console": "xbox", "toggle_key": [],
                    "aim": {"sensitivity": "11", "curve": "nan", "anti_deadzone": -1,
                            "window_ms": "inf", "invert_y": "false"},
                    "layouts": {"foot": {"W": ["LS_UP", {}, "unknown", "LS_UP"],
                                          "A": "LS_LEFT", "F10": ["CROSS"]}, "drive": None},
                    "physical_controller": "false", "window": [0, 0, -1, 100]})
        cfg = self.repository.load()
        self.assertEqual(cfg.console, "xbox")
        self.assertEqual(cfg.toggle_key, "F10")
        self.assertEqual(cfg.aim, AimSettings(sensitivity=11))
        self.assertEqual(cfg.layouts["foot"]["W"], ("LS_UP",))
        self.assertEqual(cfg.layouts["foot"]["A"], ("LS_LEFT",))
        self.assertNotIn("F10", cfg.layouts["foot"])
        self.assertIn("W", cfg.layouts["drive"])
        self.assertFalse(cfg.physical_controller)
        self.assertIsNone(cfg.window)

    def test_snapshots_are_deeply_immutable_and_updates_are_isolated(self):
        original = Settings(console="xbox")
        modified = original.with_aim("sensitivity", 11).with_layout("foot", {"W": ("LS_DOWN",)})
        self.assertEqual(original.aim.sensitivity, 1)
        self.assertEqual(original.layouts["foot"]["W"], ("LS_UP",))
        self.assertEqual(modified.layouts["foot"]["W"], ("LS_DOWN",))
        with self.assertRaises(FrozenInstanceError):
            modified.aim.sensitivity = 3
        with self.assertRaises(TypeError):
            modified.layouts["foot"]["W"] = ("LS_UP",)

    def test_round_trip_preserves_known_settings(self):
        cfg = Settings().with_console("xbox").with_aim("sensitivity", 11)
        self.repository.save(cfg)
        self.assertEqual(self.repository.load(), cfg)
        self.assertEqual(json.loads(self.path.read_text())["aim"]["ramp_ms"], 0)

    def test_corrupt_file_is_backed_up_without_overwriting_existing_backup(self):
        self.path.write_text("{ invalid", encoding="utf-8")
        self.assertIsNone(self.repository.load().console)
        self.assertIsNone(self.repository.load().console)
        backups = list(self.path.parent.glob("config.json.*.broken"))
        self.assertEqual(len(backups), 2)
        self.assertEqual(self.path.read_text(), "{ invalid")
        self.assertTrue(all(p.read_text() == "{ invalid" for p in backups))

    def test_future_version_is_rejected_without_mutation(self):
        self.write({"version": 99, "console": "xbox"})
        before = self.path.read_bytes()
        with self.assertRaises(UnsupportedSettingsVersion):
            self.repository.load()
        self.assertEqual(self.path.read_bytes(), before)

    def test_failed_replace_does_not_damage_existing_file(self):
        self.repository.save(Settings(console="xbox"))
        before = self.path.read_bytes()
        with patch("rewire_core.infrastructure.persistence.json_settings.os.replace", side_effect=OSError):
            with self.assertRaises(OSError):
                self.repository.save(Settings(console="ps"))
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])

    def test_custom_toggle_is_not_also_mapped(self):
        self.write({"version": 2, "console": "xbox", "toggle_key": "V",
                    "layouts": {"foot": {"V": ["L3", "R3"], "W": ["LS_UP"]}}})
        cfg = self.repository.load()
        self.assertNotIn("V", cfg.layouts["foot"])
        self.assertNotIn("V", cfg.layouts["drive"])

    def test_unbound_ability_and_empty_layout_survive_restart(self):
        cfg = Settings(console="xbox").with_layout("foot", {}).with_layout("drive", {"W": ("R2",)})
        self.repository.save(cfg)
        loaded = self.repository.load()
        self.assertEqual(loaded, cfg)
        self.assertNotIn("V", loaded.layouts["drive"])
        self.assertEqual(dict(loaded.layouts["foot"]), {})

    def test_default_layout_and_unselected_console_round_trip(self):
        cfg = Settings()
        self.repository.save(cfg)
        self.assertEqual(self.repository.load(), cfg)
        self.assertEqual(cfg.layouts["foot"]["V"], ("L3", "R3"))
