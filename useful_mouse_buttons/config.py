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
CONFIG_VERSION = 2
DEFAULT_PROFILE_NAME = "General"
MAX_PROFILE_NAME_LENGTH = 40


def normalize_profile_name(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    name = " ".join(value.split())
    if not name or len(name) > MAX_PROFILE_NAME_LENGTH:
        return None
    return name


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
class Profile:
    name: str
    mappings: list[Mapping] = field(default_factory=list)
    suppress_original: bool = True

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

    def clone(self) -> "Profile":
        return Profile(
            name=self.name,
            mappings=list(self.mappings),
            suppress_original=self.suppress_original,
        )

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "suppress_original": self.suppress_original,
            "mappings": [
                mapping.to_dict() for mapping in self.sorted_mappings()
            ],
        }

    @classmethod
    def from_dict(
        cls,
        data: object,
        fallback_name: str | None = None,
    ) -> "Profile | None":
        if not isinstance(data, dict):
            return None
        name = normalize_profile_name(data.get("name"))
        if name is None:
            name = normalize_profile_name(fallback_name)
        if name is None:
            return None
        suppress = _parse_suppress(data.get("suppress_original", True))
        return cls(
            name=name,
            mappings=_parse_mappings(data.get("mappings")),
            suppress_original=suppress,
        )


@dataclass
class Config:
    profiles: list[Profile] = field(
        default_factory=lambda: [Profile(DEFAULT_PROFILE_NAME)]
    )
    active_profile: str = DEFAULT_PROFILE_NAME
    version: int = CONFIG_VERSION

    def __post_init__(self) -> None:
        unique: list[Profile] = []
        seen: set[str] = set()
        for profile in self.profiles:
            name = normalize_profile_name(profile.name)
            if name is None:
                continue
            profile.name = name
            key = name.casefold()
            if key in seen:
                continue
            seen.add(key)
            unique.append(profile)
        if not unique:
            unique = [Profile(DEFAULT_PROFILE_NAME)]
        self.profiles = unique
        active = self.profile_for(self.active_profile)
        self.active_profile = (
            active.name if active is not None else self.profiles[0].name
        )

    @property
    def active(self) -> Profile:
        profile = self.profile_for(self.active_profile)
        if profile is None:
            profile = self.profiles[0]
            self.active_profile = profile.name
        return profile

    @property
    def mappings(self) -> list[Mapping]:
        return self.active.mappings

    @property
    def suppress_original(self) -> bool:
        return self.active.suppress_original

    @suppress_original.setter
    def suppress_original(self, value: bool) -> None:
        self.active.suppress_original = bool(value)

    def profile_names(self) -> list[str]:
        return [profile.name for profile in self.profiles]

    def profile_for(self, name: object) -> Profile | None:
        if not isinstance(name, str):
            return None
        key = name.casefold()
        for profile in self.profiles:
            if profile.name.casefold() == key:
                return profile
        return None

    def mapping_for(self, button: str) -> Mapping | None:
        return self.active.mapping_for(button)

    def set_mapping(self, mapping: Mapping) -> None:
        self.active.set_mapping(mapping)

    def remove_mapping(self, button: str) -> bool:
        return self.active.remove_mapping(button)

    def sorted_mappings(self) -> list[Mapping]:
        return self.active.sorted_mappings()

    def clone(self) -> "Config":
        return Config(
            profiles=[profile.clone() for profile in self.profiles],
            active_profile=self.active_profile,
            version=self.version,
        )

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "active_profile": self.active_profile,
            "profiles": [profile.to_dict() for profile in self.profiles],
        }

    @classmethod
    def from_dict(cls, data: object) -> "Config":
        if not isinstance(data, dict):
            return cls()
        profiles: list[Profile] = []
        seen: set[str] = set()
        raw_profiles = data.get("profiles")
        if isinstance(raw_profiles, list):
            for index, raw in enumerate(raw_profiles):
                profile = Profile.from_dict(
                    raw,
                    fallback_name=f"Perfil {index + 1}",
                )
                if profile is None:
                    continue
                key = profile.name.casefold()
                if key in seen:
                    continue
                seen.add(key)
                profiles.append(profile)
        if not profiles:
            profiles = [
                Profile(
                    name=DEFAULT_PROFILE_NAME,
                    mappings=_parse_mappings(data.get("mappings")),
                    suppress_original=_parse_suppress(
                        data.get("suppress_original", True)
                    ),
                )
            ]
        active = data.get("active_profile", profiles[0].name)
        if not isinstance(active, str):
            active = profiles[0].name
        return cls(profiles=profiles, active_profile=active)


def _parse_suppress(value: object) -> bool:
    return value if isinstance(value, bool) else True


def _parse_mappings(value: object) -> list[Mapping]:
    mappings: list[Mapping] = []
    seen: set[str] = set()
    if not isinstance(value, list):
        return mappings
    for raw in value:
        mapping = Mapping.from_dict(raw)
        if mapping is None or mapping.button in seen:
            continue
        seen.add(mapping.button)
        mappings.append(mapping)
    return mappings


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
