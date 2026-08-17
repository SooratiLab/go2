#!/usr/bin/env python3

"""Ensure the controller lock includes every declared direct dependency."""

from __future__ import annotations

import re
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PIN_PATTERN = re.compile(r"^([A-Za-z0-9_.-]+)==([^=\s]+)$")
UV_IMAGE_PATTERN = re.compile(
    r"^COPY\s+--from=ghcr\.io/astral-sh/uv:[^@\s]+"
    r"@sha256:[0-9a-f]{64}\s+\\$",
    re.MULTILINE,
)


def read_pins(path: Path) -> dict[str, str]:
    pins: dict[str, str] = {}
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = PIN_PATTERN.fullmatch(line)
        if match is None:
            raise ValueError(f"{path.name}:{line_number}: expected package==version")
        name, version = match.groups()
        normalised_name = re.sub(r"[-_.]+", "-", name).lower()
        if normalised_name in pins:
            raise ValueError(f"{path.name}: duplicate package {name}")
        pins[normalised_name] = version
    return pins


def main() -> int:
    direct_path = PROJECT_ROOT / "requirements-controller.txt"
    lock_path = PROJECT_ROOT / "requirements-controller.lock"
    dockerfile_path = PROJECT_ROOT / "docker" / "controller.Dockerfile"

    direct = read_pins(direct_path)
    locked = read_pins(lock_path)
    mismatches = {
        name: (version, locked.get(name))
        for name, version in direct.items()
        if locked.get(name) != version
    }
    if mismatches:
        details = ", ".join(
            f"{name}: declared {expected}, locked {actual}"
            for name, (expected, actual) in sorted(mismatches.items())
        )
        raise ValueError(f"controller lock mismatch: {details}")

    dockerfile = dockerfile_path.read_text(encoding="utf-8")
    if not re.search(r"^FROM\s+\S+@sha256:[0-9a-f]{64}$", dockerfile, re.MULTILINE):
        raise ValueError("controller base image must be pinned by SHA-256 digest")
    if "requirements-controller.lock" not in dockerfile:
        raise ValueError("controller Dockerfile does not install the lock file")
    if UV_IMAGE_PATTERN.search(dockerfile) is None:
        raise ValueError("controller uv image must be pinned by SHA-256 digest")
    if "uv pip install" not in dockerfile or "--system" not in dockerfile:
        raise ValueError("controller Dockerfile must install the lock with system uv")
    if "python3 -m pip install" in dockerfile:
        raise ValueError("controller Dockerfile still installs dependencies with pip")

    print(
        f"Controller lock is consistent: {len(direct)} direct, "
        f"{len(locked)} total dependencies"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ValueError as error:
        print(f"Controller lock error: {error}", file=sys.stderr)
        raise SystemExit(1) from error
