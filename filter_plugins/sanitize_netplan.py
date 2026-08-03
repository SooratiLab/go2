"""Ansible filter for rendering Netplan configuration without credentials."""

from __future__ import annotations

import re
from typing import Any

import yaml


REDACTED_VALUE = "REDACTED"
OMITTED_DOCUMENT = (
    "# Content omitted: the file could not be parsed safely for secret redaction.\n"
)
SENSITIVE_KEY_PARTS = {
    "credential",
    "credentials",
    "password",
    "passphrase",
    "psk",
    "secret",
    "token",
}
SENSITIVE_KEY_NAMES = {"key", "private", "shared"}
SENSITIVE_KEY_SUFFIXES = ("private_key", "preshared_key", "pre_shared_key")


def _is_sensitive_key(key: object) -> bool:
    normalised = re.sub(r"[^a-z0-9]+", "_", str(key).lower()).strip("_")
    parts = set(normalised.split("_"))
    return (
        normalised in SENSITIVE_KEY_NAMES
        or bool(parts & SENSITIVE_KEY_PARTS)
        or normalised.endswith(SENSITIVE_KEY_SUFFIXES)
    )


def _redact(value: Any, active_containers: set[int]) -> Any:
    if isinstance(value, dict):
        container_id = id(value)
        if container_id in active_containers:
            raise ValueError("recursive YAML aliases are not supported")
        active_containers.add(container_id)
        try:
            return {
                key: REDACTED_VALUE
                if _is_sensitive_key(key)
                else _redact(item, active_containers)
                for key, item in value.items()
            }
        finally:
            active_containers.remove(container_id)

    if isinstance(value, list):
        container_id = id(value)
        if container_id in active_containers:
            raise ValueError("recursive YAML aliases are not supported")
        active_containers.add(container_id)
        try:
            return [_redact(item, active_containers) for item in value]
        finally:
            active_containers.remove(container_id)

    return value


def sanitize_netplan_yaml(content: object) -> str:
    """Return useful Netplan YAML while replacing credential-like values.

    Invalid, empty, multi-document, or recursive YAML is omitted rather than
    copied verbatim into an audit artifact.
    """

    if not isinstance(content, str) or not content.strip():
        return OMITTED_DOCUMENT

    try:
        document = yaml.safe_load(content)
        if not isinstance(document, dict):
            return OMITTED_DOCUMENT
        sanitised = _redact(document, set())
        return yaml.safe_dump(sanitised, sort_keys=False, default_flow_style=False)
    except (TypeError, ValueError, yaml.YAMLError):
        return OMITTED_DOCUMENT


class FilterModule:
    """Expose the Netplan sanitiser to Ansible templates."""

    def filters(self) -> dict[str, object]:
        return {"sanitize_netplan_yaml": sanitize_netplan_yaml}
