import json
import tempfile
import unittest
from pathlib import Path

from useful_mouse_buttons.config import Config, Mapping, load_config, save_config


class ConfigTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "config.json"
            config = Config(
                mappings=[
                    Mapping("x1", ("ctrl", "c")),
                    Mapping("middle", ("alt", "left"), False),
                ],
                suppress_original=False,
            )
            save_config(config, path)
            loaded = load_config(path)
            self.assertEqual(loaded.mappings, config.mappings)
            self.assertFalse(loaded.suppress_original)

    def test_missing_file_returns_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.json"
            config = load_config(path)
            self.assertEqual(config.mappings, [])
            self.assertTrue(config.suppress_original)

    def test_corrupt_file_is_backed_up(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text("{broken", encoding="utf-8")
            config = load_config(path)
            self.assertEqual(config.mappings, [])
            backups = list(Path(directory).glob("config.corrupt-*.json"))
            self.assertEqual(len(backups), 1)

    def test_invalid_entries_are_skipped(self):
        config = Config.from_dict(
            {
                "suppress_original": "yes",
                "mappings": [
                    {"button": "x1", "keys": ["ctrl", "c"]},
                    {"button": "x1", "keys": ["ctrl", "v"]},
                    {"button": "nope", "keys": ["a"]},
                    {"button": "x2", "keys": ["bogus"]},
                    {"button": "middle", "keys": ["alt", "left"], "enabled": False},
                ],
            }
        )
        self.assertTrue(config.suppress_original)
        self.assertEqual(len(config.mappings), 2)
        self.assertEqual(config.mappings[0].keys, ("ctrl", "c"))
        self.assertFalse(config.mappings[1].enabled)

    def test_management(self):
        config = Config()
        config.set_mapping(Mapping("x1", ("ctrl", "c")))
        config.set_mapping(Mapping("x1", ("ctrl", "v")))
        self.assertEqual(len(config.mappings), 1)
        self.assertEqual(config.mapping_for("x1").keys, ("ctrl", "v"))
        self.assertIsNone(config.mapping_for("x2"))
        self.assertTrue(config.remove_mapping("x1"))
        self.assertFalse(config.remove_mapping("x1"))

    def test_saved_json_shape(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            save_config(
                Config(mappings=[Mapping("x2", ("alt", "right"))]),
                path,
            )
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["version"], 1)
            self.assertTrue(data["suppress_original"])
            self.assertEqual(
                data["mappings"],
                [
                    {
                        "button": "x2",
                        "keys": ["alt", "right"],
                        "enabled": True,
                    }
                ],
            )


if __name__ == "__main__":
    unittest.main()
