import os
import unittest

from useful_mouse_buttons.autostart import build_command


class AutostartCommandTests(unittest.TestCase):
    def test_source_command_uses_pythonw_when_present(self):
        command = build_command(
            executable=r"C:\Program Files\Python\pythonw.exe",
            script=r"C:\App Folder\app.py",
            frozen=False,
        )
        self.assertEqual(
            command,
            '"C:\\Program Files\\Python\\pythonw.exe" '
            '"C:\\App Folder\\app.py" --background',
        )

    def test_frozen_command(self):
        command = build_command(
            executable=r"C:\App\UsefulMouseButtons.exe",
            frozen=True,
        )
        self.assertEqual(
            command,
            'C:\\App\\UsefulMouseButtons.exe --background',
        )

    @unittest.skipUnless(os.name == "nt", "Requiere Windows")
    def test_default_source_command_contains_background(self):
        command = build_command(frozen=False)
        self.assertIn("app.py", command)
        self.assertTrue(command.endswith("--background"))


if __name__ == "__main__":
    unittest.main()
