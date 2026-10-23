from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import paths
from .hotkeys import normalize_keys

log = logging.getLogger(__name__)

BUTTONS = ("x1", "x2", "middle")
BUTTON_LABELS = {
    "x1": "Botón lateral 1 (X1)",
    "x2": "Botón lateral 2 (X2)",
    "middle": "Botón central (rueda)",
}
BUTTON_SHORT_LABELS = {
    "x1": "X1",
    "x2": "X2",
    "middle": "Central",
}
BUTTON_ORDER = {button: index for index, button in enumerate(BUTTONS)}
CONFIG_VERSION = 1


@dataclass(frozen=True)
class Mapping:
    button: str
    keys: tuple[str, ...]
    enabled: bool = True

    def to_dict(self) -> dict:
        return {
            "button": self.button,
            "keys": list(self.keys),
            "enabled": self.enabled,
        }

    @classmethod
    def from_dict(cls, data: object) -> "Mapping | None":
        if not isinstance(data, dict):
            return None
        button = data.get("button")
        if button not in BUTTONS:
            return None
        keys = normalize_keys(data.get("keys", ()))
        if keys is None:
            return None
        enabled = data.get("enabled", True)
        if not isinstance(enabled, bool):
            enabled = True
        return cls(button=button, keys=keys, enabled=enabled)


@dataclass
class Config:
    mappings: list[Mapping] = field(default_factory=list)
    suppress_original: bool = True
    version: int = CONFIG_VERSION

    def mapping_for(self, button: str) -> Mapping | None:
        for mapping in self.mappings:
            if mapping.button == button:
                return mapping
        return None

    def set_mapping(self, mapping: Mapping) -> None:
        for index, current in enumerate(self.mappings):
            if current.button == mapping.button:
                self.mappings[index] = mapping
                return
        self.mappings.append(mapping)

    def remove_mapping(self, button: str) -> bool:
        for index, current in enumerate(self.mappings):
            if current.button == button:
                del self.mappings[index]
                return True
        return False

    def sorted_mappings(self) -> list[Mapping]:
        return sorted(
            self.mappings,
            key=lambda mapping: BUTTON_ORDER.get(mapping.button, 99),
        )

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "suppress_original": self.suppress_original,
            "mappings": [mapping.to_dict() for mapping in self.sorted_mappings()],
        }

    @classmethod
    def from_dict(cls, data: object) -> "Config":
        if not isinstance(data, dict):
            return cls()
        suppress = data.get("suppress_original", True)
        if not isinstance(suppress, bool):
            suppress = True
        mappings: list[Mapping] = []
        seen: set[str] = set()
        raw_mappings = data.get("mappings", [])
        if isinstance(raw_mappings, list):
            for raw in raw_mappings:
                mapping = Mapping.from_dict(raw)
                if mapping is None or mapping.button in seen:
                    continue
                seen.add(mapping.button)
                mappings.append(mapping)
        return cls(mappings=mappings, suppress_original=suppress)


def load_config(path: Path | None = None) -> Config:
    target = path or paths.config_path()
    if not target.exists():
        return Config()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        log.warning("No se pudo leer la configuración: %s", exc)
        _backup_corrupt_file(target)
        return Config()
    return Config.from_dict(data)


def save_config(config: Config, path: Path | None = None) -> None:
    target = path or paths.config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f"{target.name}.tmp")
    payload = json.dumps(config.to_dict(), ensure_ascii=False, indent=2)
    temporary.write_text(payload + "\n", encoding="utf-8")
    temporary.replace(target)


def _backup_corrupt_file(path: Path) -> None:
    if not path.exists():
        return
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = path.with_name(f"{path.stem}.corrupt-{stamp}{path.suffix}")
    try:
        path.replace(backup)
    except OSError as exc:
        log.warning("No se pudo respaldar la configuración dañada: %s", exc)
