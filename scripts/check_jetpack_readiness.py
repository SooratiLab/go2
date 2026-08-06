#!/usr/bin/env python3
"""Verify an offline JetPack source checkout without executing its contents."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RELEASE_ROOT = PROJECT_ROOT / "jetpack" / "releases"
RECOVERY_USB_PIDS = {"7023", "7035", "7323"}
ENV_ASSIGNMENT = re.compile(
    r"^([A-Z][A-Z0-9_]*)=(?:\"([^\"]*)\"|'([^']*)'|([A-Za-z0-9_./:+-]*))"
    r"(?:\s*(?:#.*)?)?$"
)


class ReadinessError(ValueError):
    """Raised when release data cannot be validated safely."""


@dataclass(frozen=True)
class Result:
    passed: bool
    label: str
    detail: str


def load_manifest(release: str) -> dict[str, Any]:
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", release):
        raise ReadinessError(f"invalid release name: {release!r}")
    path = RELEASE_ROOT / f"{release}.json"
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ReadinessError(f"unsupported release: {release}") from error
    except json.JSONDecodeError as error:
        raise ReadinessError(f"invalid release manifest {path}: {error}") from error

    required = {
        "schema_version",
        "release",
        "source",
        "policy",
        "host",
        "downloads",
        "files",
    }
    missing = sorted(required - manifest.keys())
    if missing:
        raise ReadinessError(f"manifest is missing: {', '.join(missing)}")
    if manifest["schema_version"] != 1:
        raise ReadinessError(f"unsupported manifest schema: {manifest['schema_version']!r}")
    if manifest["release"].get("jetpack") != release:
        raise ReadinessError("manifest filename and JetPack version disagree")
    return manifest


def run_git(source: Path, *arguments: str) -> str:
    process = subprocess.run(
        ["git", "-C", str(source), *arguments],
        check=False,
        capture_output=True,
        text=True,
    )
    if process.returncode != 0:
        detail = process.stderr.strip() or process.stdout.strip() or "unknown git error"
        raise ReadinessError(f"git {' '.join(arguments)} failed: {detail}")
    return process.stdout.strip()


def parse_os_release(path: Path = Path("/etc/os-release")) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        if not raw_line or raw_line.startswith("#") or "=" not in raw_line:
            continue
        key, value = raw_line.split("=", 1)
        values[key] = value.strip().strip('"')
    return values


def parse_environment(path: Path) -> dict[str, str]:
    """Read literal version.env assignments without sourcing untrusted shell."""
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        match = ENV_ASSIGNMENT.match(raw_line.strip())
        if match:
            values[match.group(1)] = next(
                value for value in match.groups()[1:] if value is not None
            )
    return values


def resolve_source_file(source: Path, relative_name: str) -> Path:
    relative = PurePosixPath(relative_name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ReadinessError(f"unsafe manifest path: {relative_name!r}")
    candidate = (source / Path(*relative.parts)).resolve()
    try:
        candidate.relative_to(source.resolve())
    except ValueError as error:
        raise ReadinessError(f"manifest path leaves source checkout: {relative_name!r}") from error
    return candidate


def digest_file(path: Path, algorithm: str) -> str:
    try:
        digest = hashlib.new(algorithm)
    except ValueError as error:
        raise ReadinessError(f"unsupported digest algorithm: {algorithm}") from error
    with path.open("rb") as source_file:
        for chunk in iter(lambda: source_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_file(path: Path) -> str:
    return digest_file(path, "sha256")


def check_files(source: Path, expected_files: dict[str, str]) -> list[Result]:
    results: list[Result] = []
    for relative_name, expected_hash in sorted(expected_files.items()):
        path = resolve_source_file(source, relative_name)
        if not path.is_file():
            results.append(Result(False, "source file", f"missing {relative_name}"))
            continue
        actual_hash = sha256_file(path)
        results.append(
            Result(
                actual_hash == expected_hash,
                "source file",
                relative_name if actual_hash == expected_hash else f"hash mismatch: {relative_name}",
            )
        )
    return results


def check_recovery_usb() -> Result:
    process = subprocess.run(["lsusb"], check=False, capture_output=True, text=True)
    if process.returncode != 0:
        return Result(False, "recovery USB", "could not inspect USB devices")
    devices = []
    for line in process.stdout.splitlines():
        match = re.search(r"\b0955:([0-9a-fA-F]{4})\b", line)
        if match and match.group(1).lower() in RECOVERY_USB_PIDS:
            devices.append(match.group(0))
    if devices:
        return Result(False, "recovery USB", f"disconnect recovery device(s): {', '.join(devices)}")
    return Result(True, "recovery USB", "no APX or recovery-initrd device connected")


def collect_results(source: Path, dog: str, manifest: dict[str, Any]) -> list[Result]:
    policy = manifest["policy"]
    source_policy = manifest["source"]
    host_policy = manifest["host"]
    results = [
        Result(dog in policy["allowed_dogs"], "target dog", dog),
        Result(not policy["allow_super_mode"], "power mode", "standard; Super mode prohibited"),
        Result(
            policy["allow_bsp_init"],
            "BSP initialization gate",
            "enabled only after archive verification"
            if policy["allow_bsp_init"]
            else "disabled by release policy",
        ),
        Result(os.geteuid() != 0, "privilege", "regular user required"),
        Result(source.is_dir(), "source checkout", str(source)),
    ]
    if not source.is_dir():
        return results

    architecture = platform.machine()
    results.append(Result(architecture == host_policy["architecture"], "host architecture", architecture))
    os_release = parse_os_release()
    distribution = os_release.get("ID", "unknown")
    version = os_release.get("VERSION_ID", "unknown")
    results.extend(
        [
            Result(distribution == host_policy["distribution"], "host distribution", distribution),
            Result(version in host_policy["supported_versions"], "host version", version),
        ]
    )

    for command in host_policy["required_commands"]:
        path = shutil.which(command)
        results.append(Result(path is not None, "host command", f"{command}: {path or 'missing'}"))

    for name, download in sorted(manifest["downloads"].items()):
        algorithm = download.get("digest_algorithm")
        digest = download.get("digest")
        digest_lengths = {"sha1": 40, "sha256": 64}
        digest_is_valid = (
            algorithm in digest_lengths
            and isinstance(digest, str)
            and bool(re.fullmatch(rf"[0-9a-f]{{{digest_lengths[algorithm]}}}", digest))
        )
        results.append(
            Result(
                digest_is_valid,
                "archive digest",
                f"{name}: {algorithm or 'unknown'}:{digest or 'not pinned'}",
            )
        )
        archive = resolve_source_file(
            source,
            f"downloads/{manifest['release']['jetpack']}/{download['filename']}",
        )
        if not archive.is_file():
            results.append(Result(False, "archive cache", f"missing {archive}"))
        elif digest_is_valid:
            actual_size = archive.stat().st_size
            if actual_size != download["size_bytes"]:
                results.append(
                    Result(
                        False,
                        "archive cache",
                        f"size mismatch: {archive} ({actual_size} bytes)",
                    )
                )
            else:
                actual_digest = digest_file(archive, algorithm)
                results.append(
                    Result(
                        actual_digest == digest,
                        "archive cache",
                        str(archive)
                        if actual_digest == digest
                        else f"digest mismatch: {archive}",
                    )
                )

    free_gib = shutil.disk_usage(source).free / (1024**3)
    minimum_gib = policy["minimum_free_gib"]
    results.append(
        Result(
            free_gib >= minimum_gib,
            "free space",
            f"{free_gib:.1f} GiB available; {minimum_gib} GiB required",
        )
    )

    try:
        head = run_git(source, "rev-parse", "HEAD")
        tree = run_git(source, "rev-parse", "HEAD^{tree}")
        branch = run_git(source, "rev-parse", "--abbrev-ref", "HEAD")
        origin = run_git(source, "remote", "get-url", "origin")
        status = run_git(source, "status", "--porcelain", "--untracked-files=all")
    except ReadinessError as error:
        results.append(Result(False, "Git checkout", str(error)))
    else:
        results.extend(
            [
                Result(origin == source_policy["repository"], "source repository", origin),
                Result(branch == source_policy["branch"], "source branch", branch),
                Result(head == source_policy["commit"], "source commit", head),
                Result(tree == source_policy["tree"], "source tree", tree),
                Result(not status, "source cleanliness", "clean" if not status else status),
            ]
        )

    version_path = source / "VERSION"
    project_version = version_path.read_text(encoding="utf-8").strip() if version_path.is_file() else "missing"
    results.append(
        Result(project_version == source_policy["project_version"], "source version", project_version)
    )

    results.extend(check_files(source, manifest["files"]))
    environment_path = source / "versions" / manifest["release"]["jetpack"] / "version.env"
    if environment_path.is_file():
        environment = parse_environment(environment_path)
        for key, expected in manifest.get("expected_environment", {}).items():
            actual = environment.get(key)
            results.append(
                Result(actual == expected, "release setting", f"{key}={actual!r}")
            )
    else:
        results.append(Result(False, "release settings", f"missing {environment_path}"))

    if policy["offline_check_requires_no_recovery_device"] and shutil.which("lsusb"):
        results.append(check_recovery_usb())
    return results


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check a pinned JetPack source and build host without contacting a dog."
    )
    parser.add_argument("--dog", required=True, help="single inventory dog name")
    parser.add_argument("--release", required=True, help="explicit supported JetPack release")
    parser.add_argument(
        "--source",
        type=Path,
        default=PROJECT_ROOT.parent / "unitree-jetpack",
        help="unitree-jetpack checkout (default: sibling checkout)",
    )
    return parser.parse_args()


def main() -> int:
    arguments = parse_args()
    try:
        manifest = load_manifest(arguments.release)
        results = collect_results(arguments.source.resolve(), arguments.dog, manifest)
    except (OSError, ReadinessError) as error:
        print(f"Readiness error: {error}", file=sys.stderr)
        return 2

    for result in results:
        marker = "PASS" if result.passed else "FAIL"
        print(f"[{marker}] {result.label}: {result.detail}")
    failures = sum(not result.passed for result in results)
    print("\nOffline check only: no upstream code, Jetson command or flash tool was run.")
    if failures:
        print(f"NOT READY: {failures} check(s) failed.", file=sys.stderr)
        return 1
    print("READY FOR OFFLINE BSP PREPARATION ONLY. This does not authorise a backup or flash.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
