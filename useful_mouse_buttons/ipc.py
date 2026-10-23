from __future__ import annotations

import json
import logging
import os
import secrets
import socket
import threading
from pathlib import Path
from typing import Callable

from . import paths

log = logging.getLogger(__name__)

ALLOWED_COMMANDS = frozenset({"show", "quit", "ping"})


class IpcServer:
    def __init__(
        self,
        on_command: Callable[[str], None],
        runtime_file: Path | None = None,
    ) -> None:
        self._on_command = on_command
        self._runtime_file = runtime_file or paths.runtime_path()
        self._socket: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._token = ""
        self._port = 0

    def start(self) -> None:
        if self._thread is not None:
            return
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.bind(("127.0.0.1", 0))
            listener.listen(5)
            listener.settimeout(0.5)
        except OSError:
            listener.close()
            raise
        self._socket = listener
        self._port = int(listener.getsockname()[1])
        self._token = secrets.token_hex(16)
        self._write_runtime_file()
        self._thread = threading.Thread(
            target=self._serve,
            name="SingleInstanceIpc",
            daemon=True,
        )
        self._thread.start()
        log.info("IPC escuchando en el puerto %s", self._port)

    def stop(self) -> None:
        self._stop.set()
        listener = self._socket
        if listener is not None:
            try:
                listener.close()
            except OSError:
                pass
        thread = self._thread
        if thread is not None:
            thread.join(2)
        self._thread = None
        self._socket = None
        self._remove_runtime_file()

    def _serve(self) -> None:
        while not self._stop.is_set():
            listener = self._socket
            if listener is None:
                break
            try:
                connection, _ = listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with connection:
                connection.settimeout(1)
                try:
                    data = connection.recv(1024)
                except OSError:
                    continue
                request = data.decode("utf-8", "replace").strip()
                token, separator, command = request.partition(" ")
                response = "error"
                if (
                    separator
                    and secrets.compare_digest(token, self._token)
                    and command in ALLOWED_COMMANDS
                ):
                    if command != "ping":
                        try:
                            self._on_command(command)
                        except Exception:
                            log.exception("Error procesando el comando IPC")
                        else:
                            response = "ok"
                    else:
                        response = "ok"
                try:
                    connection.sendall(f"{response}\n".encode("ascii"))
                except OSError:
                    continue

    def _write_runtime_file(self) -> None:
        self._runtime_file.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {
                "port": self._port,
                "token": self._token,
                "pid": os.getpid(),
            }
        )
        temporary = self._runtime_file.with_name(
            f"{self._runtime_file.name}.tmp"
        )
        temporary.write_text(payload + "\n", encoding="utf-8")
        temporary.replace(self._runtime_file)

    def _remove_runtime_file(self) -> None:
        try:
            data = json.loads(
                self._runtime_file.read_text(encoding="utf-8")
            )
        except (OSError, json.JSONDecodeError):
            return
        if data.get("token") != self._token:
            return
        try:
            self._runtime_file.unlink()
        except OSError:
            pass


def send_command(
    command: str,
    runtime_file: Path | None = None,
    timeout: float = 1.0,
) -> bool:
    if command not in ALLOWED_COMMANDS:
        return False
    target = runtime_file or paths.runtime_path()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        port = int(data["port"])
        token = str(data["token"])
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return False
    try:
        with socket.create_connection(
            ("127.0.0.1", port),
            timeout=timeout,
        ) as connection:
            connection.settimeout(timeout)
            connection.sendall(f"{token} {command}\n".encode("ascii"))
            response = connection.recv(64).decode("ascii", "replace").strip()
            return response == "ok"
    except OSError:
        return False
