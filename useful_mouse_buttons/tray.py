from __future__ import annotations

import ctypes
import logging
import threading
from ctypes import wintypes
from pathlib import Path
from typing import Callable

log = logging.getLogger(__name__)

WM_NULL = 0x0000
WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_RBUTTONUP = 0x0205
WM_LBUTTONDBLCLK = 0x0203
WM_APP = 0x8000
NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x00000010
LR_DEFAULTSIZE = 0x00000040
LR_SHARED = 0x00008000
IDI_APPLICATION = 32512
MF_STRING = 0x00000000
MF_SEPARATOR = 0x00000800
MF_CHECKED = 0x00000008
MF_POPUP = 0x00000010
TPM_RIGHTBUTTON = 0x0002
TPM_RETURNCMD = 0x0100
TPM_NONOTIFY = 0x0080
MENU_SHOW = 1001
MENU_QUIT = 1002
MENU_PROFILE_BASE = 2000
ICON_ID = 1
CALLBACK_MESSAGE = WM_APP + 1
LRESULT = ctypes.c_ssize_t


class POINT(ctypes.Structure):
    _fields_ = [
        ("x", wintypes.LONG),
        ("y", wintypes.LONG),
    ]


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", GUID),
        ("hBalloonIcon", wintypes.HICON),
    ]


WNDPROC = ctypes.WINFUNCTYPE(
    LRESULT,
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


_user32 = None
_kernel32 = None
_shell32 = None


def _api():
    global _user32, _kernel32, _shell32
    if _user32 is None:
        _user32 = ctypes.WinDLL("user32", use_last_error=True)
        _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        _shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        _user32.RegisterClassW.argtypes = (ctypes.POINTER(WNDCLASSW),)
        _user32.RegisterClassW.restype = wintypes.WORD
        _user32.UnregisterClassW.argtypes = (
            wintypes.LPCWSTR,
            wintypes.HINSTANCE,
        )
        _user32.UnregisterClassW.restype = wintypes.BOOL
        _user32.CreateWindowExW.argtypes = (
            wintypes.DWORD,
            wintypes.LPCWSTR,
            wintypes.LPCWSTR,
            wintypes.DWORD,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.HWND,
            wintypes.HMENU,
            wintypes.HINSTANCE,
            wintypes.LPVOID,
        )
        _user32.CreateWindowExW.restype = wintypes.HWND
        _user32.DefWindowProcW.argtypes = (
            wintypes.HWND,
            wintypes.UINT,
            wintypes.WPARAM,
            wintypes.LPARAM,
        )
        _user32.DefWindowProcW.restype = LRESULT
        _user32.DestroyWindow.argtypes = (wintypes.HWND,)
        _user32.DestroyWindow.restype = wintypes.BOOL
        _user32.RegisterWindowMessageW.argtypes = (wintypes.LPCWSTR,)
        _user32.RegisterWindowMessageW.restype = wintypes.UINT
        _user32.LoadImageW.argtypes = (
            wintypes.HINSTANCE,
            wintypes.LPCWSTR,
            wintypes.UINT,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.UINT,
        )
        _user32.LoadImageW.restype = wintypes.HANDLE
        _user32.LoadIconW.argtypes = (
            wintypes.HINSTANCE,
            ctypes.c_void_p,
        )
        _user32.LoadIconW.restype = wintypes.HICON
        _shell32.Shell_NotifyIconW.argtypes = (
            wintypes.DWORD,
            ctypes.POINTER(NOTIFYICONDATAW),
        )
        _shell32.Shell_NotifyIconW.restype = wintypes.BOOL
        _user32.CreatePopupMenu.argtypes = ()
        _user32.CreatePopupMenu.restype = wintypes.HMENU
        _user32.AppendMenuW.argtypes = (
            wintypes.HMENU,
            wintypes.UINT,
            ctypes.c_size_t,
            wintypes.LPCWSTR,
        )
        _user32.AppendMenuW.restype = wintypes.BOOL
        _user32.TrackPopupMenu.argtypes = (
            wintypes.HMENU,
            wintypes.UINT,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.HWND,
            ctypes.c_void_p,
        )
        _user32.TrackPopupMenu.restype = wintypes.UINT
        _user32.DestroyMenu.argtypes = (wintypes.HMENU,)
        _user32.DestroyMenu.restype = wintypes.BOOL
        _user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
        _user32.SetForegroundWindow.restype = wintypes.BOOL
        _user32.GetCursorPos.argtypes = (ctypes.POINTER(POINT),)
        _user32.GetCursorPos.restype = wintypes.BOOL
        _user32.PostMessageW.argtypes = (
            wintypes.HWND,
            wintypes.UINT,
            wintypes.WPARAM,
            wintypes.LPARAM,
        )
        _user32.PostMessageW.restype = wintypes.BOOL
        _user32.GetMessageW.argtypes = (
            ctypes.POINTER(wintypes.MSG),
            wintypes.HWND,
            wintypes.UINT,
            wintypes.UINT,
        )
        _user32.GetMessageW.restype = wintypes.BOOL
        _user32.TranslateMessage.argtypes = (ctypes.POINTER(wintypes.MSG),)
        _user32.TranslateMessage.restype = wintypes.BOOL
        _user32.DispatchMessageW.argtypes = (ctypes.POINTER(wintypes.MSG),)
        _user32.DispatchMessageW.restype = LRESULT
        _user32.PostQuitMessage.argtypes = (ctypes.c_int,)
        _kernel32.GetModuleHandleW.argtypes = (wintypes.LPCWSTR,)
        _kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    return _user32, _kernel32, _shell32


class TrayIcon:
    def __init__(
        self,
        on_show: Callable[[], None],
        on_quit: Callable[[], None],
        icon_file: Path | None = None,
        profiles: Callable[[], tuple[list[str], str]] | None = None,
        on_profile: Callable[[str], None] | None = None,
    ) -> None:
        self._on_show = on_show
        self._on_quit = on_quit
        self._icon_file = icon_file
        self._profiles = profiles
        self._on_profile = on_profile
        self._thread: threading.Thread | None = None
        self._ready = threading.Event()
        self._error: BaseException | None = None
        self._hwnd = None
        self._hicon = None
        self._class_name = f"UsefulMouseButtonsTray_{id(self)}"
        self._taskbar_created = 0
        self._icon_added = False

    def start(self) -> None:
        if self._thread is not None:
            return
        self._ready.clear()
        self._error = None
        self._thread = threading.Thread(
            target=self._run,
            name="TrayIcon",
            daemon=True,
        )
        self._thread.start()
        if not self._ready.wait(5):
            raise RuntimeError("El icono de la bandeja no respondió")
        if self._error is not None:
            raise RuntimeError(str(self._error))

    def stop(self) -> None:
        thread = self._thread
        if thread is None:
            return
        user32, _, _ = _api()
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_CLOSE, 0, 0)
        thread.join(3)
        if thread.is_alive():
            log.warning("El hilo de la bandeja no terminó a tiempo")
        self._thread = None

    def _run(self) -> None:
        user32 = None
        instance = None
        atom = 0
        try:
            user32, kernel32, _ = _api()
            instance = kernel32.GetModuleHandleW(None)
            self._hicon = self._load_icon()
            self._wndproc = WNDPROC(self._on_message)
            window_class = WNDCLASSW()
            window_class.style = 0
            window_class.lpfnWndProc = self._wndproc
            window_class.cbClsExtra = 0
            window_class.cbWndExtra = 0
            window_class.hInstance = instance
            window_class.hIcon = self._hicon
            window_class.hCursor = None
            window_class.hbrBackground = None
            window_class.lpszMenuName = None
            window_class.lpszClassName = self._class_name
            atom = user32.RegisterClassW(ctypes.byref(window_class))
            if not atom:
                raise ctypes.WinError(ctypes.get_last_error())
            self._hwnd = user32.CreateWindowExW(
                0,
                self._class_name,
                "UsefulMouseButtons",
                0,
                0,
                0,
                0,
                0,
                None,
                None,
                instance,
                None,
            )
            if not self._hwnd:
                raise ctypes.WinError(ctypes.get_last_error())
            self._taskbar_created = user32.RegisterWindowMessageW(
                "TaskbarCreated"
            )
            self._add_icon()
            self._ready.set()
            message = wintypes.MSG()
            while True:
                result = user32.GetMessageW(
                    ctypes.byref(message),
                    None,
                    0,
                    0,
                )
                if result in (0, -1):
                    break
                user32.TranslateMessage(ctypes.byref(message))
                user32.DispatchMessageW(ctypes.byref(message))
        except BaseException as exc:
            self._error = exc
            self._ready.set()
        finally:
            if user32 is not None:
                if self._hwnd:
                    self._remove_icon()
                    user32.DestroyWindow(self._hwnd)
                    self._hwnd = None
                if atom and instance:
                    user32.UnregisterClassW(self._class_name, instance)

    def _on_message(self, hwnd, message, w_param, l_param):
        user32, _, _ = _api()
        if message == CALLBACK_MESSAGE:
            event = int(l_param) & 0xFFFF
            if event == WM_RBUTTONUP:
                self._show_menu()
            elif event == WM_LBUTTONDBLCLK:
                self._invoke(self._on_show)
            return 0
        if self._taskbar_created and message == self._taskbar_created:
            try:
                self._add_icon()
            except Exception:
                log.exception("No se pudo restaurar el icono de la bandeja")
            return 0
        if message == WM_CLOSE:
            user32.DestroyWindow(hwnd)
            return 0
        if message == WM_DESTROY:
            self._remove_icon()
            self._hwnd = None
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, message, w_param, l_param)

    def _show_menu(self) -> None:
        user32, _, _ = _api()
        if not self._hwnd:
            return
        user32.SetForegroundWindow(self._hwnd)
        point = POINT()
        user32.GetCursorPos(ctypes.byref(point))
        menu = user32.CreatePopupMenu()
        if not menu:
            return
        command = 0
        profile_commands: dict[int, str] = {}
        try:
            user32.AppendMenuW(menu, MF_STRING, MENU_SHOW, "Abrir configuración")
            self._append_profile_menu(menu, profile_commands)
            user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            user32.AppendMenuW(menu, MF_STRING, MENU_QUIT, "Salir")
            command = user32.TrackPopupMenu(
                menu,
                TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_NONOTIFY,
                point.x,
                point.y,
                0,
                self._hwnd,
                None,
            )
        finally:
            user32.DestroyMenu(menu)
            user32.PostMessageW(self._hwnd, WM_NULL, 0, 0)
        if command == MENU_SHOW:
            self._invoke(self._on_show)
        elif command == MENU_QUIT:
            self._invoke(self._on_quit)
        elif command in profile_commands and self._on_profile is not None:
            name = profile_commands[command]
            self._invoke(lambda: self._on_profile(name))

    def _append_profile_menu(
        self,
        menu,
        profile_commands: dict[int, str],
    ):
        user32, _, _ = _api()
        if self._profiles is None:
            return None
        try:
            names, active = self._profiles()
        except Exception:
            log.exception("No se pudieron obtener los perfiles")
            return None
        if not names:
            return None
        submenu = user32.CreatePopupMenu()
        if not submenu:
            return None
        attached = False
        try:
            for index, name in enumerate(names):
                command_id = MENU_PROFILE_BASE + index
                flags = MF_STRING
                if name == active:
                    flags |= MF_CHECKED
                user32.AppendMenuW(
                    submenu,
                    flags,
                    command_id,
                    name.replace("&", "&&"),
                )
                profile_commands[command_id] = name
            user32.AppendMenuW(
                menu,
                MF_POPUP | MF_STRING,
                submenu,
                "Perfil",
            )
            attached = True
            return submenu
        finally:
            if not attached:
                user32.DestroyMenu(submenu)

    def _invoke(self, action: Callable[[], None]) -> None:
        try:
            action()
        except Exception:
            log.exception("Error ejecutando una acción de la bandeja")

    def _add_icon(self) -> None:
        _, _, shell32 = _api()
        data = NOTIFYICONDATAW()
        data.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        data.hWnd = self._hwnd
        data.uID = ICON_ID
        data.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        data.uCallbackMessage = CALLBACK_MESSAGE
        data.hIcon = self._hicon
        data.szTip = "Botones Extra del Mouse - activo"
        if not shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(data)):
            if not shell32.Shell_NotifyIconW(
                NIM_MODIFY,
                ctypes.byref(data),
            ):
                raise ctypes.WinError(ctypes.get_last_error())
        self._icon_added = True

    def _remove_icon(self) -> None:
        if not self._icon_added:
            return
        _, _, shell32 = _api()
        data = NOTIFYICONDATAW()
        data.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        data.hWnd = self._hwnd
        data.uID = ICON_ID
        shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(data))
        self._icon_added = False

    def _load_icon(self):
        user32, _, _ = _api()
        if self._icon_file is not None and self._icon_file.exists():
            handle = user32.LoadImageW(
                None,
                str(self._icon_file),
                IMAGE_ICON,
                0,
                0,
                LR_LOADFROMFILE | LR_DEFAULTSIZE | LR_SHARED,
            )
            if handle:
                return handle
        return user32.LoadIconW(
            None,
            ctypes.c_void_p(IDI_APPLICATION),
        )
