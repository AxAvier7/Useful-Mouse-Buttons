import ctypes
import unittest

from useful_mouse_buttons.mouse_hook import (
    MSLLHOOKSTRUCT,
    WM_MBUTTONDOWN,
    WM_MBUTTONUP,
    WM_XBUTTONDOWN,
    WM_XBUTTONUP,
    extract_button,
)


class MouseHookTests(unittest.TestCase):
    def test_xbuttons(self):
        self.assertEqual(extract_button(WM_XBUTTONDOWN, 0x00010000), "x1")
        self.assertEqual(extract_button(WM_XBUTTONDOWN, 0x00020000), "x2")
        self.assertEqual(extract_button(WM_XBUTTONUP, 0x00010000), "x1")
        self.assertEqual(extract_button(WM_XBUTTONUP, 0x00020000), "x2")

    def test_middle(self):
        self.assertEqual(extract_button(WM_MBUTTONDOWN, 0), "middle")
        self.assertEqual(extract_button(WM_MBUTTONUP, 0), "middle")

    def test_other_messages(self):
        self.assertIsNone(extract_button(0x0200, 0))
        self.assertIsNone(extract_button(WM_XBUTTONDOWN, 0))

    def test_structure_alignment(self):
        self.assertEqual(ctypes.sizeof(MSLLHOOKSTRUCT), 32)


if __name__ == "__main__":
    unittest.main()
