import ctypes
import queue
import unittest

from useful_mouse_buttons.mouse_hook import (
    MSLLHOOKSTRUCT,
    POINT,
    WM_MBUTTONDOWN,
    WM_MBUTTONUP,
    WM_XBUTTONDOWN,
    WM_XBUTTONUP,
    Binding,
    MouseHook,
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


class MouseHookCaptureTests(unittest.TestCase):
    def setUp(self):
        self.received: list[str] = []
        self.hook = MouseHook(
            lambda button: Binding(("ctrl", "c"), True),
            lambda keys: None,
        )

    def _event(self, message: int, mouse_data: int) -> int:
        info = MSLLHOOKSTRUCT(POINT(0, 0), mouse_data, 0, 0, 0)
        return self.hook._callback(0, message, ctypes.addressof(info))

    def test_capture_requires_running_hook(self):
        self.assertFalse(self.hook.capture_next(self.received.append))
        self.hook.cancel_capture()

    def test_cancel_capture_is_safe(self):
        self.hook.cancel_capture()
        self.hook.cancel_capture()

    def test_capture_consumes_next_button(self):
        self.hook._capture = self.received.append
        self.assertEqual(self._event(WM_XBUTTONDOWN, 0x00010000), 1)
        self.assertEqual(self.received, ["x1"])
        self.assertIsNone(self.hook._capture)
        with self.assertRaises(queue.Empty):
            self.hook._trigger_queue.get_nowait()

    def test_captured_button_does_not_keep_triggering(self):
        self.hook._capture = self.received.append
        self._event(WM_XBUTTONDOWN, 0x00010000)
        self.assertEqual(self._event(WM_MBUTTONDOWN, 0), 1)
        self.assertEqual(self.received, ["x1"])
        self.assertEqual(
            self.hook._trigger_queue.get_nowait(),
            ("ctrl", "c"),
        )


if __name__ == "__main__":
    unittest.main()
