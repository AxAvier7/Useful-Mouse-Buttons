import json
import tempfile
import unittest
from pathlib import Path

from useful_mouse_buttons.ipc import IpcServer, send_command


class IpcTests(unittest.TestCase):
    def test_commands(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory) / "runtime.json"
            commands = []
            server = IpcServer(commands.append, runtime)
            server.start()
            try:
                self.assertTrue(send_command("ping", runtime))
                self.assertEqual(commands, [])
                self.assertTrue(send_command("show", runtime))
                self.assertEqual(commands, ["show"])
                self.assertTrue(send_command("quit", runtime))
                self.assertEqual(commands, ["show", "quit"])
                self.assertFalse(send_command("unknown", runtime))
            finally:
                server.stop()
            self.assertFalse(runtime.exists())

    def test_invalid_token(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory) / "runtime.json"
            commands = []
            server = IpcServer(commands.append, runtime)
            server.start()
            try:
                data = json.loads(runtime.read_text(encoding="utf-8"))
                data["token"] = "0" * 32
                runtime.write_text(json.dumps(data), encoding="utf-8")
                self.assertFalse(send_command("show", runtime))
                self.assertEqual(commands, [])
            finally:
                server.stop()

    def test_missing_runtime_file(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory) / "runtime.json"
            self.assertFalse(send_command("show", runtime))


if __name__ == "__main__":
    unittest.main()
