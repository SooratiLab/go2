#!/usr/bin/env python3
"""Download and verify pinned JetPack archives without extracting them."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path, PurePath
from urllib.parse import urlparse

import check_jetpack_readiness as readiness


ALLOWED_DOWNLOAD_HOSTS = {"developer.download.nvidia.com", "developer.nvidia.com"}


class CacheError(RuntimeError):
    """Raised when an archive cannot be cached without weakening a safety gate."""


def validate_checkout(source: Path, manifest: dict[str, object]) -> None:
    source_policy = manifest["source"]
    checks = {
        "repository": readiness.run_git(source, "remote", "get-url", "origin"),
        "branch": readiness.run_git(source, "rev-parse", "--abbrev-ref", "HEAD"),
        "commit": readiness.run_git(source, "rev-parse", "HEAD"),
        "tree": readiness.run_git(source, "rev-parse", "HEAD^{tree}"),
    }
    for name, actual in checks.items():
        expected = source_policy[name]
        if actual != expected:
            raise CacheError(f"source {name} mismatch: expected {expected!r}, found {actual!r}")
    status = readiness.run_git(source, "status", "--porcelain", "--untracked-files=all")
    if status:
        raise CacheError(f"source checkout is not clean:\n{status}")

    failed_files = [
        result.detail
        for result in readiness.check_files(source, manifest["files"])
        if not result.passed
    ]
    if failed_files:
        raise CacheError(f"source file validation failed: {'; '.join(failed_files)}")


def archive_path(cache_dir: Path, filename: str) -> Path:
    # Archive names are project data, but restricting them to one path component
    # prevents a bad manifest from overwriting anything outside the ignored cache.
    if not filename or PurePath(filename).name != filename or filename in {".", ".."}:
        raise CacheError(f"unsafe archive filename: {filename!r}")
    return cache_dir / filename


def verify_archive(path: Path, download: dict[str, object]) -> bool:
    if not path.is_file() or path.stat().st_size != download["size_bytes"]:
        return False
    return readiness.digest_file(path, str(download["digest_algorithm"])) == download["digest"]


def download_archive(cache_dir: Path, name: str, download: dict[str, object]) -> None:
    destination = archive_path(cache_dir, str(download["filename"]))
    if destination.exists():
        if verify_archive(destination, download):
            print(f"[PASS] {name}: already cached and verified")
            return
        raise CacheError(f"existing archive does not match the manifest: {destination}")

    url = str(download["url"])
    parsed_url = urlparse(url)
    if parsed_url.scheme != "https" or parsed_url.hostname not in ALLOWED_DOWNLOAD_HOSTS:
        raise CacheError(f"unapproved archive URL: {url}")

    partial = destination.with_name(f"{destination.name}.partial")
    print(f"[FETCH] {name}: {url}")
    process = subprocess.run(
        ["wget", "--continue", "--output-document", str(partial), url],
        check=False,
    )
    if process.returncode != 0:
        raise CacheError(f"download failed; resumable partial kept at {partial}")
    if not verify_archive(partial, download):
        raise CacheError(f"downloaded archive failed size or digest verification: {partial}")
    os.replace(partial, destination)
    print(f"[PASS] {name}: cached and verified at {destination}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Cache pinned NVIDIA archives without extracting or executing them."
    )
    parser.add_argument("--release", required=True, help="explicit supported JetPack release")
    parser.add_argument(
        "--source",
        type=Path,
        default=readiness.PROJECT_ROOT.parent / "unitree-jetpack",
        help="unitree-jetpack checkout (default: sibling checkout)",
    )
    return parser.parse_args()


def main() -> int:
    arguments = parse_args()
    source = arguments.source.resolve()
    try:
        if os.geteuid() == 0:
            raise CacheError("run as a regular user so cached files are not owned by root")
        if shutil.which("wget") is None:
            raise CacheError("missing host command: wget")
        manifest = readiness.load_manifest(arguments.release)
        validate_checkout(source, manifest)
        cache_dir = source / "downloads" / arguments.release
        cache_dir.mkdir(parents=True, exist_ok=True)

        required_bytes = sum(
            int(item["size_bytes"])
            for item in manifest["downloads"].values()
            if not verify_archive(archive_path(cache_dir, str(item["filename"])), item)
        )
        free_bytes = shutil.disk_usage(cache_dir).free
        if free_bytes < required_bytes:
            raise CacheError(
                f"insufficient free space: need {required_bytes} bytes, have {free_bytes}"
            )
        for name, download in sorted(manifest["downloads"].items()):
            download_archive(cache_dir, name, download)
    except (OSError, CacheError, readiness.ReadinessError) as error:
        print(f"Archive cache error: {error}", file=sys.stderr)
        return 1

    print("Archives are ready. Nothing was extracted or executed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
