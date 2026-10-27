from __future__ import annotations

import ctypes
import logging
import queue
import threading
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable

log = logging.getLogger(__name__)

WH_MOUSE_LL = 14
WM_MBUTTONDOWN = 0x0207
WM_MBUTTONUP = 0x0208
WM_XBUTTONDOWN = 0x020B
WM_XBUTTONUP = 0x020C
WM_QUIT = 0x0012
XBUTTON1 = 0x0001
XBUTTON2 = 0x0002
LRESULT = ctypes.c_ssize_t


class POINT(ctypes.Structure):
    _fields_ = [
        ("x", wintypes.LONG),
        ("y", wintypes.LONG),
    ]


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("pt", POINT),
        ("mouseData", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


HOOKPROC = ctypes.WINFUNCTYPE(
    LRESULT,
    ctypes.c_int,
    wintypes.WPARAM,
    wintypes.LPARAM,
)

_user32 = None
_kernel32 = None


def _api():
    global _user32, _kernel32
    if _user32 is None:
        _user32 = ctypes.WinDLL("user32", use_last_error=True)
        _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        _user32.SetWindowsHookExW.argtypes = (
            ctypes.c_int,
            HOOKPROC,
            wintypes.HINSTANCE,
            wintypes.DWORD,
        )
        _user32.SetWindowsHookExW.restype = wintypes.HHOOK
        _user32.CallNextHookEx.argtypes = (
            wintypes.HHOOK,
            ctypes.c_int,
            wintypes.WPARAM,
            wintypes.LPARAM,
        )
        _user32.CallNextHookEx.restype = LRESULT
        _user32.UnhookWindowsHookEx.argtypes = (wintypes.HHOOK,)
        _user32.UnhookWindowsHookEx.restype = wintypes.BOOL
        _user32.GetMessageW.argtypes = (
            ctypes.POINTER(wintypes.MSG),
            wintypes.HWND,
            wintypes.UINT,
            wintypes.UINT,
        )
        _user32.GetMessageW.restype = wintypes.BOOL
        _user32.PeekMessageW.argtypes = (
            ctypes.POINTER(wintypes.MSG),
            wintypes.HWND,
            wintypes.UINT,
            wintypes.UINT,
            wintypes.UINT,
        )
        _user32.PeekMessageW.restype = wintypes.BOOL
        _user32.TranslateMessage.argtypes = (ctypes.POINTER(wintypes.MSG),)
        _user32.TranslateMessage.restype = wintypes.BOOL
        _user32.DispatchMessageW.argtypes = (ctypes.POINTER(wintypes.MSG),)
        _user32.DispatchMessageW.restype = LRESULT
        _user32.PostThreadMessageW.argtypes = (
            wintypes.DWORD,
            wintypes.UINT,
            wintypes.WPARAM,
            wintypes.LPARAM,
        )
        _user32.PostThreadMessageW.restype = wintypes.BOOL
        _kernel32.GetCurrentThreadId.argtypes = ()
        _kernel32.GetCurrentThreadId.restype = wintypes.DWORD
        _kernel32.GetModuleHandleW.argtypes = (wintypes.LPCWSTR,)
        _kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    return _user32, _kernel32


@dataclass(frozen=True)
class Binding:
    keys: tuple[str, ...]
    suppress: bool


def extract_button(message: int, mouse_data: int) -> str | None:
    if message in (WM_MBUTTONDOWN, WM_MBUTTONUP):
        return "middle"
    if message in (WM_XBUTTONDOWN, WM_XBUTTONUP):
        button = (mouse_data >> 16) & 0xFFFF
        if button == XBUTTON1:
            return "x1"
        if button == XBUTTON2:
            return "x2"
    return None


class MouseHook:
    def __init__(
        self,
        resolve: Callable[[str], Binding | None],
        trigger: Callable[[tuple[str, ...]], None],
    ) -> None:
        self._resolve = resolve
        self._trigger = trigger
        self._thread: threading.Thread | None = None
        self._worker: threading.Thread | None = None
        self._trigger_queue: queue.Queue[tuple[str, ...] | None] = (
            queue.Queue()
        )
        self._thread_id: int | None = None
        self._hook = None
        self._proc = None
        self._ready = threading.Event()
        self._error: BaseException | None = None
        self._suppressed: set[str] = set()
        self._capture: Callable[[str], None] | None = None
        self._lock = threading.Lock()

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def start(self) -> None:
        if self.running:
            return
        self._ready.clear()
        self._error = None
        self._suppressed.clear()
        self._capture = None
        self._trigger_queue = queue.Queue()
        self._worker = threading.Thread(
            target=self._trigger_worker,
            name="MouseButtonTrigger",
            daemon=True,
        )
        self._worker.start()
        self._thread = threading.Thread(
            target=self._run,
            name="MouseButtonHook",
            daemon=True,
        )
        self._thread.start()
        if not self._ready.wait(5):
            self._stop_worker()
            raise RuntimeError("El escucha de botones no respondió")
        if self._error is not None:
            self._stop_worker()
            raise RuntimeError(str(self._error))

    def stop(self) -> None:
        thread = self._thread
        with self._lock:
            self._capture = None
        if thread is not None:
            if self._thread_id:
                user32, _ = _api()
                user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
            thread.join(3)
            if thread.is_alive():
                log.warning("El hilo del gancho de mouse no terminó a tiempo")
        self._thread = None
        self._thread_id = None
        self._stop_worker()

    def capture_next(self, callback: Callable[[str], None]) -> bool:
        """Registra el próximo botón pulsado y lo entrega a ``callback``.

        Devuelve ``False`` si el escucha global no está en marcha, en cuyo
        caso no se puede detectar ningún botón.
        """
        if not self.running:
            return False
        with self._lock:
            self._capture = callback
            self._suppressed.clear()
        return True

    def cancel_capture(self) -> None:
        with self._lock:
            self._capture = None

    def _trigger_worker(self) -> None:
        while True:
            keys = self._trigger_queue.get()
            if keys is None:
                return
            try:
                self._trigger(keys)
            except Exception:
                log.exception("No se pudo ejecutar la asignación")

    def _stop_worker(self) -> None:
        worker = self._worker
        if worker is None:
            return
        self._trigger_queue.put(None)
        worker.join(2)
        if worker.is_alive():
            log.warning("El hilo de ejecución de teclas no terminó a tiempo")
        self._worker = None

    def _run(self) -> None:
        user32 = None
        try:
            user32, kernel32 = _api()
            self._thread_id = kernel32.GetCurrentThreadId()
            self._proc = HOOKPROC(self._callback)
            self._hook = user32.SetWindowsHookExW(
                WH_MOUSE_LL,
                self._proc,
                kernel32.GetModuleHandleW(None),
                0,
            )
            if not self._hook:
                raise ctypes.WinError(ctypes.get_last_error())
            message = wintypes.MSG()
            user32.PeekMessageW(
                ctypes.byref(message),
                None,
                0x0400,
                0x0400,
                0,
            )
            self._ready.set()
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
            if self._hook:
                user32.UnhookWindowsHookEx(self._hook)
                self._hook = None

    def _callback(self, n_code, w_param, l_param):
        user32, _ = _api()
        if n_code < 0:
            return user32.CallNextHookEx(0, n_code, w_param, l_param)
        try:
            message = int(w_param)
            if message in (
                WM_MBUTTONDOWN,
                WM_MBUTTONUP,
                WM_XBUTTONDOWN,
                WM_XBUTTONUP,
            ):
                info = ctypes.cast(
                    ctypes.c_void_p(l_param),
                    ctypes.POINTER(MSLLHOOKSTRUCT),
                ).contents
                button = extract_button(message, int(info.mouseData))
                if button is not None:
                    capture = None
                    if message in (WM_MBUTTONDOWN, WM_XBUTTONDOWN):
                        with self._lock:
                            if self._capture is not None:
                                capture = self._capture
                                self._capture = None
                                self._suppressed.clear()
                    if capture is not None:
                        try:
                            capture(button)
                        except Exception:
                            log.exception(
                                "Error notificando el botón detectado"
                            )
                        return 1
                    with self._lock:
                        if self._capture is not None:
                            return 1
                    if message in (WM_MBUTTONDOWN, WM_XBUTTONDOWN):
                        binding = self._resolve(button)
                        if binding is not None:
                            if binding.suppress:
                                with self._lock:
                                    self._suppressed.add(button)
                            self._trigger_queue.put(binding.keys)
                            if binding.suppress:
                                return 1
                    else:
                        with self._lock:
                            if button in self._suppressed:
                                self._suppressed.discard(button)
                                return 1
        except Exception:
            log.exception("Error procesando un evento del mouse")
        return user32.CallNextHookEx(0, n_code, w_param, l_param)
