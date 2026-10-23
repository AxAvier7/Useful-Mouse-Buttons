import tempfile
import unittest
from pathlib import Path

from useful_mouse_buttons.config import Mapping
from useful_mouse_buttons.service import AppService


class ServiceTests(unittest.TestCase):
    def test_persistence_and_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            service = AppService(path)
            service.set_mapping(Mapping("x1", ("ctrl", "c")))
            service.set_mapping(Mapping("x2", ("alt", "left"), False))
            service.set_suppress_original(False)

            reloaded = AppService(path)
            snapshot = reloaded.snapshot()
            self.assertEqual(len(snapshot.mappings), 2)
            self.assertFalse(snapshot.suppress_original)
            self.assertEqual(snapshot.mapping_for("x1").keys, ("ctrl", "c"))
            self.assertFalse(snapshot.mapping_for("x2").enabled)
            self.assertEqual(reloaded.active_count(), 1)

            reloaded.replace_mapping(
                "x1",
                Mapping("middle", ("ctrl", "v")),
            )
            self.assertIsNone(reloaded.snapshot().mapping_for("x1"))
            self.assertEqual(
                reloaded.snapshot().mapping_for("middle").keys,
                ("ctrl", "v"),
            )

            self.assertTrue(reloaded.set_mapping_enabled("x2", True))
            self.assertTrue(reloaded.snapshot().mapping_for("x2").enabled)
            self.assertTrue(reloaded.remove_mapping("middle"))
            self.assertFalse(reloaded.remove_mapping("middle"))

    def test_invalid_key_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            service = AppService(Path(directory) / "config.json")
            with self.assertRaises(ValueError):
                service.set_mapping(Mapping("x1", ("not_a_key",)))

    def test_resolve_respects_enabled_and_suppression(self):
        with tempfile.TemporaryDirectory() as directory:
            service = AppService(Path(directory) / "config.json")
            service.set_mapping(Mapping("x1", ("ctrl", "c")))
            self.assertIsNone(service._resolve("x2"))
            binding = service._resolve("x1")
            self.assertEqual(binding.keys, ("ctrl", "c"))
            self.assertTrue(binding.suppress)
            service.set_mapping_enabled("x1", False)
            self.assertIsNone(service._resolve("x1"))


if __name__ == "__main__":
    unittest.main()
