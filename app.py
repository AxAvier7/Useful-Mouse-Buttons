from __future__ import annotations

import argparse
import ctypes
import logging
import logging.handlers
import queue
import signal
import sys
import time
import tkinter as tk
from ctypes import wintypes
from tkinter import messagebox

from useful_mouse_buttons import ipc, paths
from useful_mouse_buttons.gui import AppWindow
from useful_mouse_buttons.service import AppService
from useful_mouse_buttons.tray import TrayIcon

log = logging.getLogger(__name__)

MUTEX_NAME = "Local\\UsefulMouseButtons_SingleInstance"
ERROR_ALREADY_EXISTS = 183
MB_OK = 0x00000000
MB_ICONWARNING = 0x00000030
MB_ICONERROR = 0x00000010

_kernel32 = None


def configure_logging() -> None:
    root_logger = logging.getLogger()
    if root_logger.handlers:
        return
    root_logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    try:
        file_handler = logging.handlers.RotatingFileHandler(
            paths.log_path(),
            maxBytes=512_000,
            backupCount=2,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    except OSError:
        pass
    if sys.stderr is not None:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        root_logger.addHandler(stream_handler)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="UsefulMouseButtons",
        description=(
            "Asigna los botones extra del mouse a teclas o combinaciones."
        ),
    )
    parser.add_argument(
        "--background",
        action="store_true",
        help="Inicia la aplicación sin mostrar la ventana.",
    )
    parser.add_argument(
        "--quit",
        action="store_true",
        help="Detiene la instancia que está en segundo plano.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    args = parse_args(argv)
    if args.quit:
        return quit_running_instance()
    try:
        return run_app(args)
    except Exception as exc:
        log.exception("Error fatal")
        show_message(
            f"No se pudo iniciar la aplicación:\n\n{exc}",
            "Botones Extra del Mouse",
            MB_ICONERROR,
        )
        return 1


def quit_running_instance() -> int:
    for _ in range(12):
        if ipc.send_command("quit", timeout=0.4):
            if sys.stdout is not None:
                print("Aplicación detenida.")
            return 0
        time.sleep(0.1)
    if sys.stdout is not None:
        print("No hay ninguna instancia en ejecución.")
    return 1


def run_app(args: argparse.Namespace) -> int:
    enable_dpi_awareness()
    mutex = acquire_mutex()
    if mutex is None:
        command = "ping" if args.background else "show"
        delivered = False
        for _ in range(25):
            if ipc.send_command(command, timeout=0.4):
                delivered = True
                break
            time.sleep(0.1)
        if not delivered and not args.background:
            show_message(
                (
                    "Ya hay una instancia de la aplicación en ejecución, "
                    "pero no respondió.\n\n"
                    "Cierra el proceso desde el Administrador de tareas e "
                    "inténtalo de nuevo."
                ),
                "Botones Extra del Mouse",
                MB_ICONWARNING,
            )
        return 0 if delivered else 1

    service = AppService()
    hook_error: str | None = None
    actions: queue.Queue[tuple[str, str | None]] = queue.Queue()
    tray: TrayIcon | None = None
    ipc_server: ipc.IpcServer | None = None
    root: tk.Tk | None = None
    shutting_down = False

    def shutdown() -> None:
        nonlocal shutting_down
        if shutting_down:
            return
        shutting_down = True
        log.info("Cerrando la aplicación")
        try:
            service.stop()
        except Exception:
            log.exception("Error deteniendo el escucha global")
        if tray is not None:
            try:
                tray.stop()
            except Exception:
                log.exception("Error cerrando el icono de la bandeja")
        if ipc_server is not None:
            try:
                ipc_server.stop()
            except Exception:
                log.exception("Error cerrando la comunicación local")
        if root is not None:
            try:
                root.destroy()
            except tk.TclError:
                pass

    try:
        root = tk.Tk()
        root.withdraw()
        try:
            service.start()
        except Exception as exc:
            hook_error = str(exc)
            log.exception("No se pudo iniciar el escucha global")

        window = AppWindow(
            root,
            service,
            on_quit=lambda: actions.put(("quit", None)),
            tray_available=False,
            hook_error=hook_error,
        )

        try:
            tray = TrayIcon(
                on_show=lambda: actions.put(("show", None)),
                on_quit=lambda: actions.put(("quit", None)),
                icon_file=paths.icon_path(),
                profiles=service.profile_summary,
                on_profile=lambda name: actions.put(("profile", name)),
            )
            tray.start()
            window.set_tray_available(True)
        except Exception:
            log.exception("No se pudo crear el icono de la bandeja")
            tray = None

        try:
            ipc_server = ipc.IpcServer(
                lambda command: actions.put((command, None)),
                paths.runtime_path(),
            )
            ipc_server.start()
        except Exception:
            log.exception("No se pudo iniciar la comunicación local")
            ipc_server = None

        def process_actions() -> None:
            if shutting_down:
                return
            try:
                while True:
                    command, value = actions.get_nowait()
                    if command == "show":
                        window.show()
                    elif command == "quit":
                        shutdown()
                        return
                    elif command == "profile" and value is not None:
                        try:
                            if service.set_active_profile(value):
                                window.profile_changed(value)
                        except Exception:
                            log.exception("No se pudo cambiar de perfil")
            except queue.Empty:
                pass
            root.after(100, process_actions)

        def handle_signal(_signum, _frame) -> None:
            actions.put(("quit", None))

        try:
            signal.signal(signal.SIGINT, handle_signal)
            signal.signal(signal.SIGTERM, handle_signal)
        except (AttributeError, ValueError):
            pass

        if args.background:
            root.after(100, process_actions)
        else:
            window.show()
            root.after(100, process_actions)
            if hook_error:
                root.after(
                    350,
                    lambda: messagebox.showerror(
                        "Escucha global",
                        (
                            "No se pudo iniciar el escucha global de botones."
                            f"\n\n{hook_error}\n\nLa configuración se puede "
                            "editar, pero las asignaciones no funcionarán."
                        ),
                        parent=root,
                    ),
                )
        root.mainloop()
        return 0
    finally:
        shutdown()
        close_handle(mutex)


def acquire_mutex():
    global _kernel32
    if _kernel32 is None:
        _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        _kernel32.CreateMutexW.argtypes = (
            wintypes.LPVOID,
            wintypes.BOOL,
            wintypes.LPCWSTR,
        )
        _kernel32.CreateMutexW.restype = wintypes.HANDLE
        _kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        _kernel32.CloseHandle.restype = wintypes.BOOL
    ctypes.set_last_error(0)
    handle = _kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        _kernel32.CloseHandle(handle)
        return None
    return handle


def close_handle(handle) -> None:
    if _kernel32 is None or not handle:
        return
    _kernel32.CloseHandle(handle)


def enable_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def show_message(text: str, title: str, flags: int) -> None:
    try:
        ctypes.windll.user32.MessageBoxW(None, text, title, flags | MB_OK)
    except Exception:
        pass


if __name__ == "__main__":
    raise SystemExit(main())
