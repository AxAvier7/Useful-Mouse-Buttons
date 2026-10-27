from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Callable

from . import paths
from .config import (
    BUTTONS,
    Config,
    Mapping,
    Profile,
    load_config,
    normalize_profile_name,
    save_config,
)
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
            return self._config.clone()

    def profiles(self) -> list[str]:
        with self._lock:
            return self._config.profile_names()

    def active_profile(self) -> str:
        with self._lock:
            return self._config.active_profile

    def profile_summary(self) -> tuple[list[str], str]:
        with self._lock:
            return (
                self._config.profile_names(),
                self._config.active_profile,
            )

    def active_count(self) -> int:
        with self._lock:
            return sum(
                1
                for mapping in self._config.active.mappings
                if mapping.enabled
            )

    def start(self) -> None:
        self._hook.start()
        log.info("Escucha global de botones iniciada")

    def stop(self) -> None:
        self._hook.stop()
        log.info("Escucha global de botones detenida")

    def capture_next_button(
        self,
        callback: Callable[[str], None],
    ) -> bool:
        """Detecta el próximo botón del mouse que se pulse.

        El ``callback`` se ejecuta en el hilo del gancho, así que solo debe
        encolar el resultado; nunca debe tocar la interfaz directamente.
        """
        return self._hook.capture_next(callback)

    def cancel_button_capture(self) -> None:
        self._hook.cancel_capture()

    def set_active_profile(self, name: str) -> bool:
        with self._lock:
            updated = self._config.clone()
            profile = updated.profile_for(name)
            if profile is None:
                raise ValueError("Perfil no encontrado")
            if updated.active_profile == profile.name:
                return False
            updated.active_profile = profile.name
            self._commit(updated)
            return True

    def create_profile(
        self,
        name: str,
        source: str | None = None,
        activate: bool = True,
    ) -> str:
        clean = normalize_profile_name(name)
        if clean is None:
            raise ValueError(
                "El nombre del perfil no es válido o supera los 40 caracteres"
            )
        with self._lock:
            updated = self._config.clone()
            if updated.profile_for(clean) is not None:
                raise ValueError("Ya existe un perfil con ese nombre")
            if source is None:
                profile = Profile(clean)
            else:
                source_profile = updated.profile_for(source)
                if source_profile is None:
                    raise ValueError("Perfil de origen no encontrado")
                profile = source_profile.clone()
                profile.name = clean
            updated.profiles.append(profile)
            if activate:
                updated.active_profile = profile.name
            self._commit(updated)
            return profile.name

    def duplicate_profile(self, source: str, name: str) -> str:
        return self.create_profile(name, source=source, activate=True)

    def rename_profile(self, old_name: str, new_name: str) -> str:
        clean = normalize_profile_name(new_name)
        if clean is None:
            raise ValueError(
                "El nombre del perfil no es válido o supera los 40 caracteres"
            )
        with self._lock:
            updated = self._config.clone()
            profile = updated.profile_for(old_name)
            if profile is None:
                raise ValueError("Perfil no encontrado")
            existing = updated.profile_for(clean)
            if existing is not None and existing is not profile:
                raise ValueError("Ya existe un perfil con ese nombre")
            previous = profile.name
            profile.name = clean
            if updated.active_profile.casefold() == previous.casefold():
                updated.active_profile = clean
            self._commit(updated)
            return clean

    def delete_profile(self, name: str) -> bool:
        with self._lock:
            updated = self._config.clone()
            profile = updated.profile_for(name)
            if profile is None:
                return False
            if len(updated.profiles) <= 1:
                raise ValueError("Debe existir al menos un perfil")
            was_active = (
                updated.active_profile.casefold() == profile.name.casefold()
            )
            updated.profiles = [
                current
                for current in updated.profiles
                if current is not profile
            ]
            if was_active:
                updated.active_profile = updated.profiles[0].name
            self._commit(updated)
            return True

    def set_mapping(
        self,
        mapping: Mapping,
        profile_name: str | None = None,
    ) -> None:
        clean = self._clean_mapping(mapping)
        with self._lock:
            updated = self._config.clone()
            self._target_profile(updated, profile_name).set_mapping(clean)
            self._commit(updated)

    def replace_mapping(
        self,
        old_button: str | None,
        mapping: Mapping,
        profile_name: str | None = None,
    ) -> None:
        clean = self._clean_mapping(mapping)
        with self._lock:
            updated = self._config.clone()
            profile = self._target_profile(updated, profile_name)
            if old_button and old_button != clean.button:
                profile.remove_mapping(old_button)
            profile.set_mapping(clean)
            self._commit(updated)

    def remove_mapping(
        self,
        button: str,
        profile_name: str | None = None,
    ) -> bool:
        with self._lock:
            updated = self._config.clone()
            profile = self._target_profile(updated, profile_name)
            if not profile.remove_mapping(button):
                return False
            self._commit(updated)
            return True

    def set_mapping_enabled(
        self,
        button: str,
        enabled: bool,
        profile_name: str | None = None,
    ) -> bool:
        with self._lock:
            updated = self._config.clone()
            profile = self._target_profile(updated, profile_name)
            current = profile.mapping_for(button)
            if current is None:
                return False
            profile.set_mapping(
                Mapping(
                    button=current.button,
                    keys=current.keys,
                    enabled=enabled,
                )
            )
            self._commit(updated)
            return True

    def set_suppress_original(
        self,
        suppress: bool,
        profile_name: str | None = None,
    ) -> None:
        with self._lock:
            updated = self._config.clone()
            self._target_profile(
                updated,
                profile_name,
            ).suppress_original = bool(suppress)
            self._commit(updated)

    def _clean_mapping(self, mapping: Mapping) -> Mapping:
        if mapping.button not in BUTTONS:
            raise ValueError(f"Botón no válido: {mapping.button}")
        keys = normalize_keys(mapping.keys)
        if keys is None:
            raise ValueError("Combinación de teclas no válida")
        return Mapping(
            button=mapping.button,
            keys=keys,
            enabled=mapping.enabled,
        )

    def _target_profile(
        self,
        config: Config,
        profile_name: str | None,
    ) -> Profile:
        if profile_name is None:
            return config.active
        profile = config.profile_for(profile_name)
        if profile is None:
            raise ValueError("Perfil no encontrado")
        return profile

    def _commit(self, config: Config) -> None:
        save_config(config, self._config_file)
        self._config = config

    def _resolve(self, button: str) -> Binding | None:
        with self._lock:
            mapping = self._config.active.mapping_for(button)
            if mapping is None or not mapping.enabled:
                return None
            return Binding(
                keys=mapping.keys,
                suppress=self._config.active.suppress_original,
            )

    def _trigger(self, keys: tuple[str, ...]) -> None:
        send_hotkey(keys)
