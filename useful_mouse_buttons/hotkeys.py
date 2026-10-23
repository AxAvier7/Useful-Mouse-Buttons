from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from typing import Iterable

MODIFIERS = ("ctrl", "alt", "shift", "win")

MODIFIER_ALIASES = {
    "ctrl": "ctrl",
    "control": "ctrl",
    "control_l": "ctrl",
    "control_r": "ctrl",
    "alt": "alt",
    "option": "alt",
    "alt_l": "alt",
    "alt_r": "alt",
    "shift": "shift",
    "shift_l": "shift",
    "shift_r": "shift",
    "win": "win",
    "windows": "win",
    "super": "win",
    "super_l": "win",
    "super_r": "win",
    "cmd": "win",
    "meta": "win",
    "meta_l": "win",
    "meta_r": "win",
}

MODIFIER_LABELS = {
    "ctrl": "Ctrl",
    "alt": "Alt",
    "shift": "Shift",
    "win": "Win",
}

MODIFIER_VKS = {
    "ctrl": 0xA2,
    "alt": 0xA4,
    "shift": 0xA0,
    "win": 0x5B,
}

SPECIAL_KEYS = {
    "enter": 0x0D,
    "tab": 0x09,
    "esc": 0x1B,
    "space": 0x20,
    "backspace": 0x08,
    "delete": 0x2E,
    "insert": 0x2D,
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
    "home": 0x24,
    "end": 0x23,
    "pageup": 0x21,
    "pagedown": 0x22,
    "printscreen": 0x2C,
    "pause": 0x13,
    "capslock": 0x14,
    "numlock": 0x90,
    "scrolllock": 0x91,
    "menu": 0x5D,
}
for _number in range(1, 25):
    SPECIAL_KEYS[f"f{_number}"] = 0x6F + _number

SPECIAL_ALIASES = {name: name for name in SPECIAL_KEYS}
SPECIAL_ALIASES.update(
    {
        "return": "enter",
        "kp_enter": "enter",
        "iso_left_tab": "tab",
        "escape": "esc",
        "spacebar": "space",
        "back": "backspace",
        "del": "delete",
        "ins": "insert",
        "arrowleft": "left",
        "arrowright": "right",
        "arrowup": "up",
        "arrowdown": "down",
        "pgup": "pageup",
        "pgdn": "pagedown",
        "prior": "pageup",
        "next": "pagedown",
        "print": "printscreen",
        "prtsc": "printscreen",
        "prtscr": "printscreen",
        "caps_lock": "capslock",
        "num_lock": "numlock",
        "scroll_lock": "scrolllock",
        "scroll": "scrolllock",
        "apps": "menu",
    }
)

EXTENDED_KEYS = frozenset(
    {
        "delete",
        "insert",
        "left",
        "up",
        "right",
        "down",
        "home",
        "end",
        "pageup",
        "pagedown",
        "printscreen",
        "pause",
        "numlock",
        "menu",
    }
)

KEY_LABELS = {
    "enter": "Enter",
    "tab": "Tab",
    "esc": "Esc",
    "space": "Espacio",
    "backspace": "Retroceso",
    "delete": "Supr",
    "insert": "Insert",
    "left": "Izquierda",
    "up": "Arriba",
    "right": "Derecha",
    "down": "Abajo",
    "home": "Inicio",
    "end": "Fin",
    "pageup": "RePág",
    "pagedown": "AvPág",
    "printscreen": "Impr Pant",
    "pause": "Pausa",
    "capslock": "Bloq Mayús",
    "numlock": "Bloq Num",
    "scrolllock": "Bloq Despl",
    "menu": "Menú",
}

PUNCTUATION_KEYSYMS = {
    "slash": "/",
    "backslash": "\\",
    "period": ".",
    "comma": ",",
    "semicolon": ";",
    "apostrophe": "'",
    "bracketleft": "[",
    "bracketright": "]",
    "minus": "-",
    "equal": "=",
    "grave": "`",
    "exclam": "!",
    "at": "@",
    "numbersign": "#",
    "dollar": "$",
    "percent": "%",
    "asciicircum": "^",
    "ampersand": "&",
    "asterisk": "*",
    "parenleft": "(",
    "parenright": ")",
    "underscore": "_",
    "plus": "+",
    "braceleft": "{",
    "braceright": "}",
    "bar": "|",
    "colon": ":",
    "quotedbl": '"',
    "less": "<",
    "greater": ">",
    "question": "?",
    "asciitilde": "~",
}

MODIFIER_KEYSYMS = {
    "Control_L": "ctrl",
    "Control_R": "ctrl",
    "Alt_L": "alt",
    "Alt_R": "alt",
    "Shift_L": "shift",
    "Shift_R": "shift",
    "Super_L": "win",
    "Super_R": "win",
    "Win_L": "win",
    "Win_R": "win",
    "Meta_L": "win",
    "Meta_R": "win",
}

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
INPUT_KEYBOARD = 1
ULONG_PTR = ctypes.c_size_t


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("ki", KEYBDINPUT),
        ("mi", MOUSEINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _anonymous_ = ("data",)
    _fields_ = [
        ("type", wintypes.DWORD),
        ("data", INPUT_UNION),
    ]


@dataclass(frozen=True)
class KeyEvent:
    vk: int
    scan: int
    flags: int


@dataclass(frozen=True)
class KeySpec:
    vk: int
    scan: int
    extended: bool
    required_modifiers: tuple[str, ...] = ()


_user32 = None


def _get_user32():
    global _user32
    if _user32 is None:
        _user32 = ctypes.WinDLL("user32", use_last_error=True)
        _user32.SendInput.argtypes = (
            wintypes.UINT,
            ctypes.POINTER(INPUT),
            ctypes.c_int,
        )
        _user32.SendInput.restype = wintypes.UINT
        _user32.VkKeyScanW.argtypes = (wintypes.WCHAR,)
        _user32.VkKeyScanW.restype = ctypes.c_short
        _user32.MapVirtualKeyW.argtypes = (wintypes.UINT, wintypes.UINT)
        _user32.MapVirtualKeyW.restype = wintypes.UINT
    return _user32


def modifier_from_keysym(keysym: str) -> str | None:
    return MODIFIER_KEYSYMS.get(keysym)


def normalize_token(token: str) -> str | None:
    if not isinstance(token, str) or not token:
        return None
    lowered = token.lower()
    if lowered in MODIFIER_ALIASES:
        return MODIFIER_ALIASES[lowered]
    if lowered in SPECIAL_ALIASES:
        return SPECIAL_ALIASES[lowered]
    if len(token) == 1 and token.isprintable():
        if token == " ":
            return "space"
        return token.lower() if token.isalpha() else token
    return None


def normalize_keys(keys: Iterable[str]) -> tuple[str, ...] | None:
    if isinstance(keys, str):
        return None
    normalized: list[str] = []
    for token in keys:
        item = normalize_token(token)
        if item is None:
            return None
        if item not in normalized:
            normalized.append(item)
    modifiers = [item for item in MODIFIERS if item in normalized]
    regular = [item for item in normalized if item not in MODIFIERS]
    if len(regular) != 1:
        return None
    return tuple(modifiers + regular)


def capture_to_keys(modifiers: Iterable[str], key: str) -> tuple[str, ...] | None:
    key_token = normalize_token(key)
    if key_token is None or key_token in MODIFIERS:
        return None
    selected: list[str] = []
    for modifier in modifiers:
        item = normalize_token(modifier)
        if item in MODIFIERS and item not in selected:
            selected.append(item)
    return normalize_keys(tuple(selected + [key_token]))


def format_hotkey(keys: Iterable[str]) -> str:
    normalized = normalize_keys(keys)
    if normalized is None:
        return ""
    return " + ".join(key_label(token) for token in normalized)


def format_modifiers(modifiers: Iterable[str]) -> str:
    selected = [modifier for modifier in MODIFIERS if modifier in set(modifiers)]
    return " + ".join(MODIFIER_LABELS[modifier] for modifier in selected)


def key_label(token: str) -> str:
    if token in MODIFIER_LABELS:
        return MODIFIER_LABELS[token]
    if token in KEY_LABELS:
        return KEY_LABELS[token]
    if len(token) == 1 and token.isalpha():
        return token.upper()
    if token.startswith("f") and token[1:].isdigit():
        return token.upper()
    return token


def keysym_to_token(keysym: str, char: str | None = None) -> str | None:
    if char:
        if char == " ":
            return "space"
        if len(char) == 1 and char.isprintable():
            token = normalize_token(char)
            if token is not None:
                return token
    lowered = keysym.lower()
    if lowered in PUNCTUATION_KEYSYMS:
        return PUNCTUATION_KEYSYMS[lowered]
    if lowered in SPECIAL_ALIASES:
        return SPECIAL_ALIASES[lowered]
    if len(keysym) == 2 and keysym[0] == "F" and keysym[1:].isdigit():
        number = int(keysym[1:])
        if 1 <= number <= 24:
            return f"f{number}"
    if len(keysym) == 1:
        return normalize_token(keysym)
    return None


def key_spec(token: str) -> KeySpec:
    normalized = normalize_token(token)
    if normalized is None or normalized in MODIFIERS:
        raise ValueError(f"Tecla no válida: {token}")
    if normalized in SPECIAL_KEYS:
        vk = SPECIAL_KEYS[normalized]
        extended = normalized in EXTENDED_KEYS
        scan = _get_user32().MapVirtualKeyW(vk, 0)
        return KeySpec(vk=vk, scan=scan, extended=extended)
    if len(normalized) != 1:
        raise ValueError(f"Tecla no válida: {token}")
    result = _get_user32().VkKeyScanW(normalized)
    if result == -1:
        raise ValueError(f"La tecla no está disponible en el teclado actual: {token}")
    vk = result & 0xFF
    required: list[str] = []
    if result & 0x100:
        required.append("shift")
    if result & 0x200:
        required.append("ctrl")
    if result & 0x400:
        required.append("alt")
    scan = _get_user32().MapVirtualKeyW(vk, 0)
    return KeySpec(
        vk=vk,
        scan=scan,
        extended=False,
        required_modifiers=tuple(required),
    )


def build_input_events(keys: Iterable[str]) -> list[KeyEvent]:
    normalized = normalize_keys(keys)
    if normalized is None:
        raise ValueError("Combinación de teclas no válida")
    main_key = normalized[-1]
    spec = key_spec(main_key)
    modifiers = set(normalized[:-1])
    modifiers.update(spec.required_modifiers)
    ordered_modifiers = [modifier for modifier in MODIFIERS if modifier in modifiers]
    events: list[KeyEvent] = []
    for modifier in ordered_modifiers:
        events.append(_modifier_event(modifier, key_up=False))
    key_flags = KEYEVENTF_EXTENDEDKEY if spec.extended else 0
    events.append(KeyEvent(spec.vk, spec.scan, key_flags))
    events.append(KeyEvent(spec.vk, spec.scan, key_flags | KEYEVENTF_KEYUP))
    for modifier in reversed(ordered_modifiers):
        events.append(_modifier_event(modifier, key_up=True))
    return events


def _modifier_event(modifier: str, key_up: bool) -> KeyEvent:
    vk = MODIFIER_VKS[modifier]
    scan = _get_user32().MapVirtualKeyW(vk, 0)
    flags = KEYEVENTF_EXTENDEDKEY if modifier == "win" else 0
    if key_up:
        flags |= KEYEVENTF_KEYUP
    return KeyEvent(vk, scan, flags)


def send_hotkey(keys: Iterable[str]) -> None:
    events = build_input_events(keys)
    inputs = (INPUT * len(events))()
    for index, event in enumerate(events):
        inputs[index].type = INPUT_KEYBOARD
        inputs[index].ki.wVk = event.vk
        inputs[index].ki.wScan = event.scan
        inputs[index].ki.dwFlags = event.flags
        inputs[index].ki.time = 0
        inputs[index].ki.dwExtraInfo = 0
    sent = _get_user32().SendInput(len(events), inputs, ctypes.sizeof(INPUT))
    if sent != len(events):
        error = ctypes.get_last_error()
        raise OSError(error, "No se pudieron enviar las teclas")
