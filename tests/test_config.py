import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rewire_core import config


class ConfigTests(unittest.TestCase):
    def test_existing_xbox_config_preserves_settings_and_disables_optional_devices(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            path.write_text(json.dumps({
                "version": 2, "console": "xbox", "aim": {"sensitivity": 11},
                "layouts": {"foot": {"W": ["LS_UP"]}}
            }), encoding="utf-8")
            with patch.object(config, "CFG_PATH", str(path)):
                cfg = config.load_cfg()
            self.assertEqual(cfg["console"], "xbox")
            self.assertEqual(cfg["aim"]["sensitivity"], 11)
            self.assertEqual(cfg["layouts"]["foot"]["W"], ["LS_UP"])
            self.assertFalse(cfg["physical_controller"])
            self.assertFalse(cfg["hide_physical_controller"])

    def test_optional_controller_settings_are_explicit(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            path.write_text(json.dumps({
                "version": 2, "console": "ps",
                "physical_controller": True, "hide_physical_controller": True
            }), encoding="utf-8")
            with patch.object(config, "CFG_PATH", str(path)):
                cfg = config.load_cfg()
            self.assertTrue(cfg["physical_controller"])
            self.assertTrue(cfg["hide_physical_controller"])
