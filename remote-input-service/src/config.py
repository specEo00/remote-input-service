from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class RemoteProfile:
    name: str
    vendor_id: int | None
    product_id: int | None
    name_regex: tuple[re.Pattern[str], ...]
    mappings: dict[str, str]

    def matches(self, device_name: str, vendor_id: int, product_id: int) -> bool:
        has_matcher = False
        if self.vendor_id is not None:
            has_matcher = True
            if self.vendor_id != vendor_id:
                return False
        if self.product_id is not None:
            has_matcher = True
            if self.product_id != product_id:
                return False
        if self.name_regex:
            has_matcher = True
            if not any(pattern.search(device_name) for pattern in self.name_regex):
                return False
        return has_matcher


def _parse_id(value: Any, field: str, profile_name: str) -> int | None:
    if value is None:
        return None
    try:
        return int(value, 0) if isinstance(value, str) else int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid {field} in remote profile {profile_name!r}: {value!r}") from exc


def load_profiles(config_path: str | Path) -> list[RemoteProfile]:
    path = Path(config_path)
    try:
        with path.open(encoding="utf-8") as config_file:
            data = yaml.safe_load(config_file)
    except OSError as exc:
        raise RuntimeError(f"Unable to read remote config {path}: {exc}") from exc
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML in remote config {path}: {exc}") from exc

    if not isinstance(data, dict) or not isinstance(data.get("remotes"), list):
        raise ValueError(f"{path} must contain a 'remotes' list")

    profiles: list[RemoteProfile] = []
    for index, item in enumerate(data["remotes"]):
        if not isinstance(item, dict):
            raise ValueError(f"Remote profile at index {index} must be a mapping")
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Remote profile at index {index} needs a non-empty name")

        match = item.get("match", {})
        mappings = item.get("mappings")
        if not isinstance(match, dict):
            raise ValueError(f"Profile {name!r} has an invalid 'match' section")
        if not isinstance(mappings, dict) or not mappings:
            raise ValueError(f"Profile {name!r} needs a non-empty 'mappings' section")

        patterns_value = match.get("name_regex", [])
        if isinstance(patterns_value, str):
            patterns_value = [patterns_value]
        if not isinstance(patterns_value, list) or not all(
            isinstance(pattern, str) for pattern in patterns_value
        ):
            raise ValueError(f"Profile {name!r} has invalid name_regex values")
        try:
            patterns = tuple(re.compile(pattern, re.IGNORECASE) for pattern in patterns_value)
        except re.error as exc:
            raise ValueError(f"Profile {name!r} has an invalid name regex: {exc}") from exc

        vendor_id = _parse_id(match.get("vendor_id"), "vendor_id", name)
        product_id = _parse_id(match.get("product_id"), "product_id", name)
        if vendor_id is None and product_id is None and not patterns:
            raise ValueError(f"Profile {name!r} needs at least one device matcher")
        if not all(
            isinstance(key, str) and isinstance(event, str) and event.strip()
            for key, event in mappings.items()
        ):
            raise ValueError(f"Profile {name!r} mappings must map key names to event names")

        profiles.append(
            RemoteProfile(
                name=name,
                vendor_id=vendor_id,
                product_id=product_id,
                name_regex=patterns,
                mappings={key: event.strip() for key, event in mappings.items()},
            )
        )

    if not profiles:
        raise ValueError(f"{path} must define at least one remote profile")
    return profiles
