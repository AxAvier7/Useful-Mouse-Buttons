from __future__ import annotations

import logging
import threading
from pathlib import Path

from . import paths
from .config import BUTTONS, Config, Mapping, load_config, save_config
from .hotkeys import normalize_keys, send_hotkey
from .mouse_hook import Binding, MouseHook

log = logging.getLogger(__name__)


class AppService:
    def __init__(self, config_file: Path | None = None) -> None:
        self._config_file = config_file or paths.config_path()
        self._lock = threading.RLock()
        self._config = load_config(self._config_file)
        self._hook = MouseHook(self._resolve, self._trigger)

    @property
    def config_file(self) -> Path:
        return self._config_file

    @property
    def hook_running(self) -> bool:
        return self._hook.running

    def snapshot(self) -> Config:
        with self._lock:
            return Config(
                mappings=list(self._config.mappings),
                suppress_original=self._config.suppress_original,
                version=self._config.version,
            )

    def active_count(self) -> int:
        with self._lock:
            return sum(
                1
                for mapping in self._config.mappings
                if mapping.enabled
            )

    def start(self) -> None:
        self._hook.start()
        log.info("Escucha global de botones iniciada")

    def stop(self) -> None:
        self._hook.stop()
        log.info("Escucha global de botones detenida")

    def set_mapping(self, mapping: Mapping) -> None:
        if mapping.button not in BUTTONS:
            raise ValueError(f"Botón no válido: {mapping.button}")
        keys = normalize_keys(mapping.keys)
        if keys is None:
            raise ValueError("Combinación de teclas no válida")
        clean = Mapping(
            button=mapping.button,
            keys=keys,
            enabled=mapping.enabled,
        )
        with self._lock:
            updated = Config(
                mappings=list(self._config.mappings),
                suppress_original=self._config.suppress_original,
                version=self._config.version,
            )
            updated.set_mapping(clean)
            save_config(updated, self._config_file)
            self._config = updated

    def replace_mapping(self, old_button: str | None, mapping: Mapping) -> None:
        if mapping.button not in BUTTONS:
            raise ValueError(f"Botón no válido: {mapping.button}")
        keys = normalize_keys(mapping.keys)
        if keys is None:
            raise ValueError("Combinación de teclas no válida")
        clean = Mapping(
            button=mapping.button,
            keys=keys,
            enabled=mapping.enabled,
        )
        with self._lock:
            updated = Config(
                mappings=list(self._config.mappings),
                suppress_original=self._config.suppress_original,
                version=self._config.version,
            )
            if old_button and old_button != clean.button:
                updated.remove_mapping(old_button)
            updated.set_mapping(clean)
            save_config(updated, self._config_file)
            self._config = updated

    def remove_mapping(self, button: str) -> bool:
        with self._lock:
            updated = Config(
                mappings=list(self._config.mappings),
                suppress_original=self._config.suppress_original,
                version=self._config.version,
            )
            removed = updated.remove_mapping(button)
            if not removed:
                return False
            save_config(updated, self._config_file)
            self._config = updated
            return True

    def set_mapping_enabled(self, button: str, enabled: bool) -> bool:
        with self._lock:
            current = self._config.mapping_for(button)
            if current is None:
                return False
            updated = Config(
                mappings=list(self._config.mappings),
                suppress_original=self._config.suppress_original,
                version=self._config.version,
            )
            updated.set_mapping(
                Mapping(
                    button=current.button,
                    keys=current.keys,
                    enabled=enabled,
                )
            )
            save_config(updated, self._config_file)
            self._config = updated
            return True

    def set_suppress_original(self, suppress: bool) -> None:
        with self._lock:
            updated = Config(
                mappings=list(self._config.mappings),
                suppress_original=suppress,
                version=self._config.version,
            )
            save_config(updated, self._config_file)
            self._config = updated

    def _resolve(self, button: str) -> Binding | None:
        with self._lock:
            mapping = self._config.mapping_for(button)
            if mapping is None or not mapping.enabled:
                return None
            return Binding(
                keys=mapping.keys,
                suppress=self._config.suppress_original,
            )

    def _trigger(self, keys: tuple[str, ...]) -> None:
        send_hotkey(keys)
