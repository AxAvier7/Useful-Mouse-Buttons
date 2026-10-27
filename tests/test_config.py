import json
import tempfile
import unittest
from pathlib import Path

from useful_mouse_buttons.config import (
    Config,
    Mapping,
    Profile,
    load_config,
    save_config,
)


class ConfigTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "config.json"
            config = Config()
            config.set_mapping(Mapping("x1", ("ctrl", "c")))
            config.suppress_original = False
            config.profiles.append(
                Profile(
                    name="Word",
                    mappings=[Mapping("x2", ("alt", "left"))],
                    suppress_original=True,
                )
            )
            config.active_profile = "Word"
            save_config(config, path)
            loaded = load_config(path)
            self.assertEqual(loaded.profile_names(), ["General", "Word"])
            self.assertEqual(loaded.active_profile, "Word")
            self.assertEqual(
                loaded.mappings,
                [Mapping("x2", ("alt", "left"))],
            )
            self.assertTrue(loaded.suppress_original)
            self.assertEqual(
                loaded.profile_for("General").mappings,
                [Mapping("x1", ("ctrl", "c"))],
            )

    def test_missing_file_returns_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.json"
            config = load_config(path)
            self.assertEqual(config.profile_names(), ["General"])
            self.assertEqual(config.active_profile, "General")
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

    def test_legacy_config_is_migrated(self):
        config = Config.from_dict(
            {
                "version": 1,
                "suppress_original": False,
                "mappings": [{"button": "x1", "keys": ["ctrl", "c"]}],
            }
        )
        self.assertEqual(config.profile_names(), ["General"])
        self.assertEqual(config.active_profile, "General")
        self.assertFalse(config.suppress_original)
        self.assertEqual(config.mappings[0].keys, ("ctrl", "c"))

    def test_profiles_are_isolated(self):
        config = Config()
        config.set_mapping(Mapping("x1", ("ctrl", "c")))
        config.profiles.append(
            Profile("Word", [Mapping("x2", ("ctrl", "v"))], False)
        )
        config.active_profile = "Word"
        self.assertIsNone(config.mapping_for("x1"))
        self.assertEqual(config.mapping_for("x2").keys, ("ctrl", "v"))
        self.assertFalse(config.suppress_original)

    def test_duplicate_profile_names_are_skipped(self):
        config = Config.from_dict(
            {
                "profiles": [
                    {"name": "Word", "mappings": []},
                    {"name": "word", "mappings": []},
                    {"name": "Jugar", "mappings": []},
                ],
                "active_profile": "Word",
            }
        )
        self.assertEqual(config.profile_names(), ["Word", "Jugar"])

    def test_invalid_active_profile_falls_back(self):
        config = Config.from_dict(
            {
                "profiles": [{"name": "Word", "mappings": []}],
                "active_profile": "No existe",
            }
        )
        self.assertEqual(config.active_profile, "Word")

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
            config = Config()
            config.set_mapping(Mapping("x2", ("alt", "right")))
            save_config(config, path)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["version"], 2)
            self.assertEqual(data["active_profile"], "General")
            self.assertEqual(
                data["profiles"],
                [
                    {
                        "name": "General",
                        "suppress_original": True,
                        "mappings": [
                            {
                                "button": "x2",
                                "keys": ["alt", "right"],
                                "enabled": True,
                            }
                        ],
                    }
                ],
            )


if __name__ == "__main__":
    unittest.main()
