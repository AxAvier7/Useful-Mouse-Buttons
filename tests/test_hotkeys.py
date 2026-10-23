import os
import unittest

from useful_mouse_buttons.hotkeys import (
    KEYEVENTF_EXTENDEDKEY,
    KEYEVENTF_KEYUP,
    build_input_events,
    capture_to_keys,
    format_hotkey,
    key_spec,
    keysym_to_token,
    normalize_keys,
)


class HotkeyNormalizationTests(unittest.TestCase):
    def test_ctrl_c(self):
        self.assertEqual(normalize_keys(["Control", "C"]), ("ctrl", "c"))

    def test_modifier_order(self):
        self.assertEqual(
            normalize_keys(["shift", "ctrl", "Alt", "c"]),
            ("ctrl", "alt", "shift", "c"),
        )

    def test_aliases(self):
        self.assertEqual(normalize_keys(["return"]), ("enter",))
        self.assertEqual(normalize_keys(["escape"]), ("esc",))
        self.assertEqual(normalize_keys(["pgdn"]), ("pagedown",))

    def test_only_modifier_is_invalid(self):
        self.assertIsNone(normalize_keys(["ctrl", "shift"]))

    def test_multiple_keys_are_invalid(self):
        self.assertIsNone(normalize_keys(["ctrl", "c", "v"]))

    def test_unknown_key_is_invalid(self):
        self.assertIsNone(normalize_keys(["not_a_key"]))

    def test_space(self):
        self.assertEqual(normalize_keys([" "]), ("space",))

    def test_format(self):
        self.assertEqual(format_hotkey(["ctrl", "c"]), "Ctrl + C")
        self.assertEqual(
            format_hotkey(["shift", "ctrl", "alt", "f5"]),
            "Ctrl + Alt + Shift + F5",
        )

    def test_capture(self):
        self.assertEqual(
            capture_to_keys({"ctrl", "shift"}, "C"),
            ("ctrl", "shift", "c"),
        )
        self.assertEqual(
            capture_to_keys({"ctrl"}, "!"),
            ("ctrl", "!"),
        )

    def test_keysym_conversion(self):
        self.assertEqual(keysym_to_token("Return"), "enter")
        self.assertEqual(keysym_to_token("BackSpace"), "backspace")
        self.assertEqual(keysym_to_token("exclam", "!"), "!")
        self.assertEqual(keysym_to_token("F12"), "f12")
        self.assertEqual(keysym_to_token("space", " "), "space")
        self.assertIsNone(keysym_to_token("Control_L"))


@unittest.skipUnless(os.name == "nt", "Requiere Windows")
class HotkeyInjectionTests(unittest.TestCase):
    def test_ctrl_c_sequence(self):
        events = build_input_events(["ctrl", "c"])
        self.assertEqual(len(events), 4)
        self.assertEqual(events[0].vk, 0xA2)
        self.assertEqual(events[0].flags, 0)
        self.assertEqual(events[1].vk, 0x43)
        self.assertEqual(events[2].vk, 0x43)
        self.assertEqual(events[2].flags, KEYEVENTF_KEYUP)
        self.assertEqual(events[3].vk, 0xA2)
        self.assertEqual(events[3].flags, KEYEVENTF_KEYUP)

    def test_symbol_adds_shift(self):
        events = build_input_events(["!"])
        self.assertEqual(len(events), 4)
        self.assertEqual(events[0].vk, 0xA0)
        self.assertEqual(events[1].vk, 0x31)
        self.assertEqual(events[2].vk, 0x31)
        self.assertEqual(events[3].vk, 0xA0)

    def test_special_keys(self):
        spec = key_spec("f24")
        self.assertEqual(spec.vk, 0x87)
        spec = key_spec("left")
        self.assertTrue(spec.extended)
        self.assertEqual(
            build_input_events(["left"])[0].flags,
            KEYEVENTF_EXTENDEDKEY,
        )

    def test_named_key(self):
        spec = key_spec("enter")
        self.assertEqual(spec.vk, 0x0D)
        self.assertEqual(spec.required_modifiers, ())

    def test_invalid_key(self):
        with self.assertRaises(ValueError):
            key_spec("not_a_key")


if __name__ == "__main__":
    unittest.main()
